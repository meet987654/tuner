"""Shadow proxy with fake adapters: the caller never waits on, or sees, the candidate."""

import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from tests import audio_gen
from tuner.adapters.base import AdapterError, ASRAdapter
from tuner.cli import app as cli_app
from tuner.shadow.app import create_app
from tuner.shadow.config import ShadowConfig
from tuner.shadow.report import summarize, to_markdown
from tuner.shadow.store import ShadowRecord, ShadowStore, compare, word_diff

PRIMARY_TEXT = "मुझे ढाई लाख का लोन चाहिए"
CANDIDATE_TEXT = "मुझे 2.5 लाख का काम चाहिये"


class Fake(ASRAdapter):
    kind = "fake"

    def __init__(
        self,
        name: str,
        text: str,
        gate: threading.Event | None = None,
        delay: float = 0.0,
        error: Exception | None = None,
        **options: Any,
    ) -> None:
        super().__init__(name, **options)
        self.text, self.gate, self.delay, self.error = text, gate, delay, error
        self.started = threading.Event()
        self.calls = 0

    def version(self) -> str:
        return "fake"

    def _transcribe(self, audio_path: Path) -> str:
        self.calls += 1
        self.started.set()
        assert audio_path.is_file()
        if self.gate is not None:
            assert self.gate.wait(timeout=30), "test never released the candidate"
        time.sleep(self.delay)
        if self.error:
            raise self.error
        return self.text


@pytest.fixture
def wav_bytes(tmp_path: Path) -> bytes:
    return audio_gen.write(tmp_path / "a.wav", audio_gen.tone(2.0, 16000), 16000).read_bytes()


@pytest.fixture
def store(tmp_path: Path) -> ShadowStore:
    return ShadowStore(tmp_path / "shadow.sqlite")


def make(
    store: ShadowStore, tmp_path: Path, candidate: Fake, primary: Fake | None = None, **kw: Any
) -> tuple[TestClient, Any]:
    spool = tmp_path / "spool"
    spool.mkdir(exist_ok=True)
    app = create_app(
        primary or Fake("primary", PRIMARY_TEXT), candidate, store, spool_dir=spool, **kw
    )
    return TestClient(app), app.state.shadow


def drain(state: Any) -> None:
    state.executor.shutdown(wait=True)


def test_caller_gets_primary_while_candidate_is_still_blocked(
    store: ShadowStore, tmp_path: Path, wav_bytes: bytes
) -> None:
    gate = threading.Event()
    candidate = Fake("candidate", CANDIDATE_TEXT, gate=gate)
    client, state = make(store, tmp_path, candidate)

    response = client.post("/transcribe", content=wav_bytes)

    # The response is complete although the candidate cannot finish until the gate opens.
    assert response.status_code == 200
    assert candidate.started.wait(5)
    assert not gate.is_set()
    body = response.json()
    assert body["text"] == PRIMARY_TEXT and body["system"] == "primary"
    assert "candidate" not in response.text and CANDIDATE_TEXT not in response.text
    assert store.rows() == []  # nothing logged until the candidate finishes

    gate.set()
    drain(state)
    (row,) = store.rows()
    assert row["request_id"] == body["request_id"]
    assert row["primary_text"] == PRIMARY_TEXT and row["candidate_text"] == CANDIDATE_TEXT
    assert row["candidate_error"] is None
    assert row["audio_seconds"] == pytest.approx(2.0)
    assert row["primary_latency_s"] >= 0 and row["candidate_latency_s"] >= 0
    assert row["agree"] == 0  # 2.5 = ढाई and चाहिये = चाहिए, but काम is not लोन
    assert row["word_errors"] == 1
    assert row["diff"] == "मुझे 250000 का [-loan-] {+काम+} चाहिए"  # loanwords fold to Roman
    assert list((tmp_path / "spool").iterdir()) == []  # temp audio cleaned up


def test_slow_candidate_adds_no_latency(
    store: ShadowStore, tmp_path: Path, wav_bytes: bytes
) -> None:
    candidate = Fake("candidate", PRIMARY_TEXT, delay=3.0)
    client, state = make(store, tmp_path, candidate)
    start = time.perf_counter()
    for _ in range(3):
        assert client.post("/transcribe", content=wav_bytes).status_code == 200
    elapsed = time.perf_counter() - start
    assert elapsed < 2.0, f"three calls took {elapsed:.1f}s with a 3s candidate"
    drain(state)
    assert len(store.rows()) == 3


def test_candidate_failure_is_logged_not_seen(
    store: ShadowStore, tmp_path: Path, wav_bytes: bytes
) -> None:
    candidate = Fake("candidate", "", error=AdapterError("vendor down"))
    client, state = make(store, tmp_path, candidate)
    response = client.post("/transcribe", content=wav_bytes)
    assert response.status_code == 200 and response.json()["text"] == PRIMARY_TEXT
    drain(state)
    (row,) = store.rows()
    assert row["candidate_error"] == "AdapterError: vendor down"
    assert row["candidate_text"] is None and row["agree"] is None
    assert client.get("/health").json()["candidate_errors"] == 1


def test_primary_failure_is_502_and_candidate_not_called(
    store: ShadowStore, tmp_path: Path, wav_bytes: bytes
) -> None:
    primary = Fake("primary", "", error=AdapterError("boom"))
    candidate = Fake("candidate", CANDIDATE_TEXT)
    client, state = make(store, tmp_path, candidate, primary=primary)
    response = client.post("/transcribe", content=wav_bytes)
    assert response.status_code == 502
    drain(state)
    assert candidate.calls == 0 and store.rows() == []
    assert list((tmp_path / "spool").iterdir()) == []


def test_empty_body_is_400(store: ShadowStore, tmp_path: Path) -> None:
    client, _ = make(store, tmp_path, Fake("candidate", ""))
    assert client.post("/transcribe", content=b"").status_code == 400


def test_full_queue_drops_shadow_but_serves_caller(
    store: ShadowStore, tmp_path: Path, wav_bytes: bytes
) -> None:
    gate = threading.Event()
    candidate = Fake("candidate", PRIMARY_TEXT, gate=gate)
    client, state = make(store, tmp_path, candidate, max_pending=1)
    first = client.post("/transcribe", content=wav_bytes)
    second = client.post("/transcribe", content=wav_bytes)
    assert first.status_code == second.status_code == 200
    assert second.json()["text"] == PRIMARY_TEXT
    assert client.get("/health").json()["dropped"] == 1
    gate.set()
    drain(state)
    assert len(store.rows()) == 1
    assert len(list((tmp_path / "spool").iterdir())) == 0


def test_compare_uses_the_normalizer() -> None:
    same = compare("मुझे ढाई लाख चाहिए", "मुझे 2.5 लाख चाहिए")
    assert same.agree and same.word_errors == 0 and same.word_count == 3
    different = compare("नौ बजे कॉल करो", "दस बजे कॉल करो")
    assert not different.agree and different.word_errors == 1
    assert word_diff(["a", "b", "c"], ["a", "x", "c", "d"]) == "a [-b-] {+x+} c {+d+}"


def seed(store: ShadowStore) -> None:
    pairs = [
        ("कल आना", "कल आना", None),
        ("नौ बजे कॉल करो", "दस बजे कॉल करो", None),
        ("खाता बंद करो", None, "TimeoutError: slow"),
    ]
    for i, (primary, candidate, error) in enumerate(pairs):
        store.add(
            ShadowRecord(
                request_id=f"r{i}",
                audio_sha256="0" * 64,
                audio_seconds=2.0,
                primary_system="p",
                primary_text=primary,
                primary_latency_s=0.1 * (i + 1),
                candidate_system="c",
                candidate_text=candidate,
                candidate_latency_s=None if error else 1.0,
                candidate_error=error,
            )
        )


def test_shadow_report_summary(store: ShadowStore) -> None:
    seed(store)
    summary = summarize(store)
    assert summary["systems"] == ["p -> c"]
    assert summary["requests"] == 3 and summary["compared"] == 2
    assert summary["candidate_failures"] == 1
    assert summary["agreement_rate"] == 0.5
    assert summary["word_difference_rate"] == pytest.approx(1 / 6)  # 1 edit over 2+4 words
    assert summary["latency_s"]["candidate"]["p50"] == 1.0
    (top,) = summary["top_disagreements"]
    assert top["request_id"] == "r1" and top["diff"] == "[-9-] {+10+} बजे कॉल करो"
    md = to_markdown(summary)
    assert "Agreement (same words after normalization): 50.0%" in md
    assert "[-9-] {+10+}" in md


def test_shadow_report_empty(store: ShadowStore) -> None:
    md = to_markdown(summarize(store))
    assert "Requests: 0" in md and "n/a" in md


def test_cli_shadow_report(store: ShadowStore, tmp_path: Path) -> None:
    seed(store)
    runner = CliRunner()
    result = runner.invoke(cli_app, ["shadow", "report", "--db", str(store.path)])
    assert result.exit_code == 0, result.output
    assert "Agreement" in result.output
    out = tmp_path / "shadow.md"
    result = runner.invoke(cli_app, ["shadow", "report", "--db", str(store.path), "-o", str(out)])
    assert result.exit_code == 0 and out.read_text("utf-8").startswith("# Shadow report")
    result = runner.invoke(cli_app, ["shadow", "report", "--db", str(tmp_path / "none.sqlite")])
    assert result.exit_code == 1 and "error:" in result.output


def test_shipped_shadow_config_is_valid() -> None:
    import yaml

    path = Path(__file__).parents[1] / "configs" / "shadow.yaml"
    config = ShadowConfig.model_validate(yaml.safe_load(path.read_text("utf-8")))
    assert config.db.as_posix().startswith("data/")
