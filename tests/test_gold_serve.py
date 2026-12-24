import http.client
import json
import os
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import soundfile as sf
from typer.testing import CliRunner

from tuner.adapters.base import Transcription
from tuner.bench.cache import ResultCache, audio_sha256, cache_key
from tuner.cli import app
from tuner.gold import correct
from tuner.gold.correct import (
    GoldStore,
    LostEntitiesError,
    StaleTextError,
    atomic_write,
    check_entities,
    load_hypotheses,
    occurrences,
)
from tuner.gold.schema import AudioQuality, Entity, GoldUtterance, LanguageMix
from tuner.gold.serve import GoldServer, make_server, parse_range
from tuner.jsonl import read_jsonl
from tuner.normalize import normalize

HINGLISH = "मुझे 2.5 lakh का loan चाहिए"
LINES = [
    {"id": "c1", "audio_path": "../audio/c1.wav", "reference_text": "मुझे loan चाहिये"},
    {
        "id": "c2",
        "audio_path": "../audio/c2.wav",
        "reference_text": HINGLISH,
        "tags": {"entities": [{"type": "amount", "text": "2.5 lakh", "value": "250000"}]},
    },
    {"id": "c3", "audio_path": "../audio/c3.wav"},
]


@pytest.fixture
def gold(tmp_path: Path) -> Path:
    """A made-up three-clip set; c3 has no text and its audio is missing."""
    (tmp_path / "audio").mkdir()
    (tmp_path / "gold").mkdir()
    for i, name in enumerate(("c1", "c2"), start=1):
        sf.write(tmp_path / "audio" / f"{name}.wav", np.full(1600, i / 10), 16000)
    path = tmp_path / "gold" / "gold.jsonl"
    text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in LINES)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def by_id(path: Path) -> dict[str, GoldUtterance]:
    return {u.id: u for u in read_jsonl(path, GoldUtterance)}


# --- store ---


def test_load_takes_the_file_or_its_folder(gold: Path) -> None:
    for path in (gold, gold.parent):
        assert [u.id for u in GoldStore(path).load()] == ["c1", "c2", "c3"]


def test_load_errors(gold: Path, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="gold init"):
        GoldStore(tmp_path / "audio")
    gold.write_bytes(gold.read_bytes() * 2)
    with pytest.raises(ValueError, match="more than once"):
        GoldStore(gold).load()


def test_save_marks_corrected_and_keeps_original_text(gold: Path) -> None:
    GoldStore(gold).save("c1", "मुझे loan चाहिए", base_text="मुझे loan चाहिये")
    saved = by_id(gold)["c1"]
    assert saved.reference_text == "मुझे loan चाहिए"
    assert saved.original_text == "मुझे loan चाहिये"
    assert saved.status == "corrected"
    assert saved.corrected_at is not None
    assert saved.corrected_at.utcoffset() == timedelta(0)
    assert abs(datetime.now(UTC) - saved.corrected_at) < timedelta(minutes=1)


def test_second_save_keeps_the_first_original(gold: Path) -> None:
    store = GoldStore(gold)
    store.save("c3", "पहला", base_text="")
    store.save("c3", "दूसरा", base_text="पहला")
    assert by_id(gold)["c3"].reference_text == "दूसरा"
    assert by_id(gold)["c3"].original_text == ""


def test_save_leaves_other_lines_byte_for_byte(gold: Path) -> None:
    before = gold.read_bytes().split(b"\n")
    GoldStore(gold).save("c1", "नया text", base_text="मुझे loan चाहिये")
    after = gold.read_bytes().split(b"\n")
    assert after[1:] == before[1:]
    assert "नया text".encode() in after[0]


def test_drafts_do_not_gain_history_fields() -> None:
    dumped = GoldUtterance.model_validate(LINES[0]).model_dump_json()
    assert "original_text" not in dumped
    assert "corrected_at" not in dumped


def test_text_is_stored_as_typed_and_normalizes_the_same(gold: Path) -> None:
    # The nukta letter in both encodings, a joiner, and mixed script must all survive.
    typed = "ज़रूरी ज\u093cरूरी क्\u200dष EMI 2.5 lakh"
    GoldStore(gold).save("c3", f"  {typed}\r\n", base_text="")
    stored = by_id(gold)["c3"].reference_text
    assert stored == typed
    assert normalize(stored) == normalize(typed)


@pytest.mark.parametrize("text", ["", " \n "])
def test_empty_text_is_refused(gold: Path, text: str) -> None:
    before = gold.read_bytes()
    with pytest.raises(ValueError, match="empty"):
        GoldStore(gold).save("c1", text, base_text="मुझे loan चाहिये")
    assert gold.read_bytes() == before


def test_stale_and_unknown_clips_are_refused(gold: Path) -> None:
    before = gold.read_bytes()
    with pytest.raises(StaleTextError):
        GoldStore(gold).save("c1", "x", base_text="older text")
    with pytest.raises(KeyError):
        GoldStore(gold).save("nope", "x", base_text="")
    assert gold.read_bytes() == before


def test_losing_a_tagged_entity_needs_consent(gold: Path) -> None:
    store = GoldStore(gold)
    new = "मुझे dhai lakh का loan चाहिए"
    with pytest.raises(LostEntitiesError) as e:
        store.save("c2", new, base_text=HINGLISH)
    assert e.value.entities == ["2.5 lakh"]
    assert by_id(gold)["c2"].status == "draft"
    store.save("c2", new, base_text=HINGLISH, drop_entities=True)
    assert by_id(gold)["c2"].tags.entities == []


# --- entity tags ---

AMOUNT = Entity(type="amount", text="2.5 lakh", value="250000")


@pytest.mark.parametrize(
    ("span", "text", "count"),
    [
        ("2.5 lakh", HINGLISH, 1),
        ("रवि", "रवि, रवि और रविवार", 2),  # not inside a longer word
        ("राम", "रामा", 0),  # a vowel sign is part of the word
        ("क", "क्\u200dष", 0),
        ("40000", "pin 400001", 0),
        ("400001", "pin 400001।", 1),
        ("₹2,50,000", "कुल ₹2,50,000 दिए", 1),
        ("Ravi", "ravi", 0),
        ("Ravi Kumar", "naam Ravi Kumar hai", 1),
        ("", "x", 0),
    ],
)
def test_occurrences_are_whole_words_in_both_scripts(span: str, text: str, count: int) -> None:
    assert occurrences(span, text) == count


def test_check_entities_tidies_and_reports_lost_ones() -> None:
    entities = [Entity(type="name", text="रवि", value=" "), Entity(type="pin", text="40000")]
    with pytest.raises(LostEntitiesError) as e:
        check_entities(entities, "रवि का pin 400001")
    assert e.value.entities == ["40000"]
    assert check_entities(entities, "रवि का pin 400001", drop_lost=True) == [
        Entity(type="name", text="रवि")
    ]


def test_a_span_cannot_have_more_tags_than_it_is_said() -> None:
    twice = [Entity(type="name", text="Ravi")] * 2
    assert check_entities(twice, "Ravi, haan Ravi") == twice
    with pytest.raises(ValueError, match='"Ravi" has 2 tags but is in the text 1x'):
        check_entities(twice, "Ravi bol raha hoon")


def test_add_change_and_remove_tags_round_trip(gold: Path) -> None:
    store = GoldStore(gold)

    def save(before: list[Entity], after: list[Entity]) -> list[Entity]:
        store.save("c2", HINGLISH, base_text=HINGLISH, entities=after, base_entities=before)
        return by_id(gold)["c2"].tags.entities

    loan = Entity(type="name", text="loan")
    added = save([AMOUNT], [AMOUNT, loan])
    assert added == [AMOUNT, loan]
    changed = save(added, [AMOUNT, Entity(type="id", text="loan")])
    assert [e.type.value for e in changed] == ["amount", "id"]
    moved = save(changed, [Entity(type="amount", text="2.5 lakh का", value="250000")])
    assert [e.text for e in moved] == ["2.5 lakh का"]
    assert save(moved, []) == []
    assert '"entities":[]' in gold.read_text("utf-8").splitlines()[1]


def test_new_tag_can_use_the_new_text(gold: Path) -> None:
    name = Entity(type="name", text="रवि कुमार")
    GoldStore(gold).save("c3", "मैं रवि कुमार", base_text="", entities=[name], base_entities=[])
    assert by_id(gold)["c3"].tags.entities == [name]


def test_tags_changed_elsewhere_are_not_overwritten(gold: Path) -> None:
    before = gold.read_bytes()
    with pytest.raises(StaleTextError):
        GoldStore(gold).save("c2", HINGLISH, base_text=HINGLISH, entities=[], base_entities=[])
    assert gold.read_bytes() == before


def test_saving_text_alone_keeps_the_tags(gold: Path) -> None:
    GoldStore(gold).save("c2", HINGLISH + " जी", base_text=HINGLISH)
    assert by_id(gold)["c2"].tags.entities == [AMOUNT]


# --- language and audio quality ---


def test_save_sets_language_and_audio_quality(gold: Path) -> None:
    GoldStore(gold).save(
        "c2",
        HINGLISH,
        base_text=HINGLISH,
        language_mix=LanguageMix.hi_en,
        base_language_mix=LanguageMix.unknown,
        audio_quality=AudioQuality.poor,
        base_audio_quality=AudioQuality.unknown,
    )
    tags = by_id(gold)["c2"].tags
    assert (tags.language_mix, tags.audio_quality) == ("hi-en", "poor")
    assert tags.entities == [AMOUNT]
    GoldStore(gold).save("c2", HINGLISH, base_text=HINGLISH)  # not given: kept
    assert by_id(gold)["c2"].tags == tags


@pytest.mark.parametrize(
    "base",
    [{"base_language_mix": LanguageMix.en}, {"base_audio_quality": AudioQuality.good}],
)
def test_dropdowns_changed_elsewhere_are_not_overwritten(gold: Path, base: dict[str, Any]) -> None:
    before = gold.read_bytes()
    with pytest.raises(StaleTextError):
        GoldStore(gold).save("c1", "x", base_text="मुझे loan चाहिये", **base)
    assert gold.read_bytes() == before


def test_server_offers_and_saves_the_dropdowns(server: GoldServer, gold: Path) -> None:
    data = json.loads(request(server, "GET", "/api/clips")[2])
    assert data["language_mixes"] == ["hi", "en", "hi-en", "other", "unknown"]
    assert data["audio_qualities"] == ["good", "fair", "poor", "unknown"]
    page = request(server, "GET", "/")[2]
    assert b'<select id="language"' in page
    assert b'<select id="quality"' in page

    edit = {
        "id": "c1",
        "text": "मुझे loan चाहिये",
        "base_text": "मुझे loan चाहिये",
        "language_mix": "hi-en",
        "base_language_mix": "unknown",
        "audio_quality": "fair",
        "base_audio_quality": "unknown",
    }
    status, _, body = request(server, "POST", "/api/save", edit)
    assert status == 200
    assert json.loads(body)["clip"]["tags"]["language_mix"] == "hi-en"
    assert by_id(gold)["c1"].tags.audio_quality == "fair"

    after = gold.read_bytes()
    for bad in ({"language_mix": "hinglish"}, {"audio_quality": "great"}):
        assert request(server, "POST", "/api/save", edit | bad)[0] == 400
    assert request(server, "POST", "/api/save", edit)[0] == 409  # started from old values
    assert gold.read_bytes() == after


# --- atomic write ---


def test_failed_rename_leaves_the_old_file_and_no_temp(
    gold: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = gold.read_bytes()

    def fail(src: Path, dst: Path) -> None:
        assert Path(src).parent == gold.parent.resolve()  # same folder, so rename is atomic
        assert "नया" in Path(src).read_text("utf-8")  # complete before the swap
        raise OSError("disk trouble")

    monkeypatch.setattr(correct.os, "replace", fail)
    with pytest.raises(OSError, match="disk trouble"):
        GoldStore(gold).save("c1", "नया", base_text="मुझे loan चाहिये")
    assert gold.read_bytes() == before
    assert [p.name for p in gold.parent.iterdir()] == ["gold.jsonl"]


def test_rename_is_retried_while_the_file_is_held(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    real = os.replace

    def held_once(src: Path, dst: Path) -> None:
        calls.append(src)
        if len(calls) == 1:
            raise PermissionError("held")
        real(src, dst)

    monkeypatch.setattr(correct.os, "replace", held_once)
    atomic_write(tmp_path / "f", b"new")
    assert (tmp_path / "f").read_bytes() == b"new"
    assert len(calls) == 2


# --- hypotheses ---


@pytest.fixture
def run_dir(tmp_path: Path) -> Path:
    run = tmp_path / "run"
    run.mkdir()
    meta = {"condition": "telephony", "systems": [{"name": "fake", "version": "v1"}]}
    (run / "run.json").write_text(json.dumps(meta), "utf-8")
    worst = {"fake": [{"id": "c1", "hypothesis": "worst c1"}, {"id": "zz", "hypothesis": "no"}]}
    (run / "worst.json").write_text(json.dumps(worst), "utf-8")
    return run


def test_hypotheses_come_from_worst_json_and_the_cache(
    gold: Path, run_dir: Path, tmp_path: Path
) -> None:
    store = GoldStore(gold)
    clips = store.load()
    cache_path = tmp_path / "cache.sqlite"
    assert load_hypotheses(run_dir, "fake", clips, store.audio_path, cache_path) == {
        "c1": "worst c1"
    }
    assert not cache_path.exists()

    cache = ResultCache(cache_path)
    for clip, version in ((clips[0], "old"), (clips[1], "v1")):
        key = cache_key(audio_sha256(store.audio_path(clip)), "telephony")
        cache.put(
            "fake",
            key,
            version,
            Transcription(text=f"cached {clip.id}", latency_s=1.0, cost_usd=None),
        )
    assert load_hypotheses(run_dir, "fake", clips, store.audio_path, cache_path) == {
        "c1": "worst c1",  # the cached one is from another version
        "c2": "cached c2",
    }


def test_unknown_system_lists_the_choices(gold: Path, run_dir: Path, tmp_path: Path) -> None:
    store = GoldStore(gold)
    with pytest.raises(ValueError, match="choose from fake"):
        load_hypotheses(run_dir, "other", store.load(), store.audio_path, tmp_path / "none")


# --- server ---


@pytest.fixture
def server(gold: Path) -> Iterator[GoldServer]:
    srv = make_server(GoldStore(gold), 0, system="fake", hypotheses={"c1": "मुझे लोन"})
    thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.02})
    thread.start()
    yield srv
    srv.shutdown()
    thread.join()
    srv.server_close()


def request(
    server: GoldServer, method: str, path: str, body: Any = None, **headers: str
) -> tuple[int, dict[str, str], bytes]:
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    try:
        if body is not None:
            headers.setdefault("Content-Type", "application/json")
        conn.request(method, path, None if body is None else json.dumps(body), headers)
        response = conn.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        conn.close()


def test_server_saves_an_edit_to_the_file(server: GoldServer, gold: Path) -> None:
    assert server.server_address[0] == "127.0.0.1"
    status, _, page = request(server, "GET", "/")
    assert status == 200
    assert b"<textarea" in page

    status, _, body = request(server, "GET", "/api/clips")
    data = json.loads(body)
    assert status == 200
    assert data["system"] == "fake"
    assert [c["hypothesis"] for c in data["clips"]] == ["मुझे लोन", None, None]

    edit = {"id": "c1", "text": "मुझे loan चाहिए", "base_text": "मुझे loan चाहिये"}
    status, _, body = request(server, "POST", "/api/save", edit)
    assert status == 200
    assert json.loads(body)["clip"]["status"] == "corrected"
    saved = by_id(gold)
    assert saved["c1"].reference_text == "मुझे loan चाहिए"
    assert saved["c1"].original_text == "मुझे loan चाहिये"
    assert saved["c1"].corrected_at is not None
    assert saved["c2"].status == "draft"


def test_server_saves_a_tag_to_the_file(server: GoldServer, gold: Path) -> None:
    data = json.loads(request(server, "GET", "/api/clips")[2])
    assert data["entity_types"] == ["amount", "phone", "pin", "date", "name", "id"]
    assert data["digit_types"] == ["amount", "phone", "pin"]
    old = data["clips"][1]["tags"]["entities"]
    edit = {
        "id": "c2",
        "text": HINGLISH + ", रवि",
        "base_text": HINGLISH,
        "entities": [*old, {"type": "name", "text": "रवि", "value": None}],
        "base_entities": old,
    }
    status, _, body = request(server, "POST", "/api/save", edit)
    assert status == 200
    assert len(json.loads(body)["clip"]["tags"]["entities"]) == 2
    assert by_id(gold)["c2"].tags.entities == [AMOUNT, Entity(type="name", text="रवि")]

    after = gold.read_bytes()
    bad_type = edit | {"entities": [{"type": "email", "text": "रवि"}]}
    assert request(server, "POST", "/api/save", bad_type)[0] == 400
    assert request(server, "POST", "/api/save", edit)[0] == 409  # started from old text
    assert gold.read_bytes() == after


def test_audio_is_served_with_ranges(server: GoldServer, gold: Path) -> None:
    wav = (gold.parent / "../audio/c1.wav").read_bytes()
    status, headers, body = request(server, "GET", "/audio?id=c1")
    assert (status, headers["Content-Type"], body) == (200, "audio/wav", wav)
    status, headers, body = request(server, "GET", "/audio?id=c1", Range="bytes=10-19")
    assert (status, body) == (206, wav[10:20])
    assert headers["Content-Range"] == f"bytes 10-19/{len(wav)}"
    assert request(server, "GET", "/audio?id=c1", Range="bytes=999999-")[0] == 416
    assert request(server, "GET", "/audio?id=c3")[0] == 404  # file missing
    assert request(server, "GET", "/audio?id=../gold.jsonl")[0] == 404


def test_only_audio_files_are_served(server: GoldServer, gold: Path) -> None:
    (gold.parent / "secret.txt").write_text("x", "utf-8")
    gold.write_text('{"id": "t", "audio_path": "secret.txt"}\n', encoding="utf-8")
    assert request(server, "GET", "/audio?id=t")[0] == 404


def test_save_errors_have_their_own_status(server: GoldServer, gold: Path) -> None:
    before = gold.read_bytes()

    def save(**body: Any) -> tuple[int, dict[str, Any]]:
        status, _, raw = request(server, "POST", "/api/save", body)
        return status, json.loads(raw)

    assert save(id="c1", text="x", base_text="older")[0] == 409
    assert save(id="nope", text="x", base_text="")[0] == 404
    assert save(id="c3", text=" ", base_text="")[0] == 422
    assert save(id="c3")[0] == 400
    status, data = save(id="c2", text="कुछ और", base_text=HINGLISH)
    assert (status, data["lost_entities"]) == (422, ["2.5 lakh"])
    assert gold.read_bytes() == before


def test_other_websites_cannot_read_or_write(server: GoldServer, gold: Path) -> None:
    before = gold.read_bytes()
    edit = {"id": "c3", "text": "x", "base_text": ""}
    assert request(server, "GET", "/api/clips", Host="evil.example")[0] == 403
    assert request(server, "POST", "/api/save", edit, Host="evil.example")[0] == 403
    form = {"Content-Type": "text/plain"}
    assert request(server, "POST", "/api/save", edit, **form)[0] == 415
    assert gold.read_bytes() == before


def test_port_in_use_is_reported(server: GoldServer, gold: Path) -> None:
    result = CliRunner().invoke(
        app, ["gold", "serve", str(gold), "--port", str(server.server_port)]
    )
    assert result.exit_code == 1
    assert "try another --port" in result.output


def test_cli_needs_run_and_system_together(gold: Path) -> None:
    result = CliRunner().invoke(app, ["gold", "serve", str(gold), "--system", "x"])
    assert result.exit_code == 2


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (None, None),
        ("bytes=-", None),
        ("bytes=0-1,4-5", None),
        ("bytes=0-", (0, 9)),
        ("bytes=2-5", (2, 5)),
        ("bytes=5-99", (5, 9)),
        ("bytes=-3", (7, 9)),
    ],
)
def test_parse_range(header: str | None, expected: tuple[int, int] | None) -> None:
    assert parse_range(header, 10) == expected
