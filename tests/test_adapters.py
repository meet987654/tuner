"""Adapter tests. Hosted adapters run against fixture responses; nothing touches the network."""

import base64
import json
import socket
from pathlib import Path

import numpy as np
import pytest

from tests import audio_gen
from tuner.adapters import ADAPTERS, AdapterError, OutOfCreditsError, create_adapter
from tuner.adapters.base import ASRAdapter
from tuner.adapters.http import (
    Request,
    Response,
    RetryingTransport,
    Transport,
    multipart,
    urllib_transport,
)

FIXTURES = Path(__file__).parent / "fixtures" / "vendors"
EXPECTED = "मुझे ढाई लाख का लोन चाहिए"


@pytest.fixture
def wav(tmp_path: Path) -> Path:
    return audio_gen.write(tmp_path / "u.wav", audio_gen.tone(3.0, 16000), 16000)


class FakeTransport:
    def __init__(self, fixture: str | None = None, status: int = 200, body: bytes = b"") -> None:
        self.body = (FIXTURES / fixture).read_bytes() if fixture else body
        self.status = status
        self.requests: list[Request] = []

    def __call__(self, request: Request) -> Response:
        self.requests.append(request)
        return Response(self.status, self.body)


def test_every_adapter_kind_is_registered_and_importable() -> None:
    for kind in ADAPTERS:
        adapter = create_adapter(kind, f"test-{kind}")
        assert isinstance(adapter, ASRAdapter)
        assert adapter.kind == kind
    with pytest.raises(ValueError, match="unknown adapter"):
        create_adapter("nope", "x")


# --- Deepgram ---------------------------------------------------------------------


def test_deepgram_request_and_parse(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPGRAM_API_KEY", "dg-test-key")
    transport = FakeTransport("deepgram_listen.json")
    adapter = create_adapter("deepgram", "dg", transport=transport, model="nova-3", language="hi")
    assert adapter.missing() is None
    result = adapter.transcribe(wav)
    assert result.text == EXPECTED
    assert result.cost_usd == pytest.approx(3.0 / 60 * 0.0048)
    assert result.latency_s >= 0
    (req,) = transport.requests
    assert req.url.startswith("https://api.deepgram.com/v1/listen?")
    assert "model=nova-3" in req.url and "language=hi" in req.url
    assert req.headers["Authorization"] == "Token dg-test-key"
    assert req.body == wav.read_bytes()


def test_deepgram_without_key_is_skippable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEEPGRAM_API_KEY", raising=False)
    assert create_adapter("deepgram", "dg").missing() == "no API key (set DEEPGRAM_API_KEY)"


# --- Google ----------------------------------------------------------------------


def test_google_request_and_parse(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_ACCESS_TOKEN", "ya29.test")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "demo-project")
    transport = FakeTransport("google_v2_recognize.json")
    adapter = create_adapter("google", "g", transport=transport)
    assert adapter.transcribe(wav).text == EXPECTED  # two results joined
    (req,) = transport.requests
    assert req.url == (
        "https://us-speech.googleapis.com/v2/projects/demo-project/locations/us"
        "/recognizers/_:recognize"
    )
    assert req.headers["Authorization"] == "Bearer ya29.test"
    payload = json.loads(req.body)
    assert payload["config"]["model"] == "chirp_3"
    assert payload["config"]["languageCodes"] == ["hi-IN"]
    assert base64.b64decode(payload["content"]) == wav.read_bytes()


def test_google_needs_token_and_project(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "p")
    assert create_adapter("google", "g").missing() == "no API key (set GOOGLE_ACCESS_TOKEN)"


def test_google_empty_results_is_empty_text(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_ACCESS_TOKEN", "t")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "p")
    adapter = create_adapter("google", "g", transport=FakeTransport(body=b"{}"))
    assert adapter.transcribe(wav).text == ""


# --- Sarvam ----------------------------------------------------------------------


def test_sarvam_request_and_parse(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sv-test")
    transport = FakeTransport("sarvam_speech_to_text.json")
    adapter = create_adapter("sarvam", "s", transport=transport)
    result = adapter.transcribe(wav)
    assert result.text == EXPECTED
    assert result.cost_usd == pytest.approx(3.0 / 60 * 0.49 / 94)
    (req,) = transport.requests
    assert req.url == "https://api.sarvam.ai/speech-to-text"
    assert req.headers["api-subscription-key"] == "sv-test"
    assert req.headers["Content-Type"].startswith("multipart/form-data; boundary=")
    assert b'name="model"\r\n\r\nsaaras:v4' in req.body
    assert b'name="mode"\r\n\r\ntranscribe' in req.body
    assert b'name="language_code"\r\n\r\nhi-IN' in req.body
    assert wav.read_bytes() in req.body
    assert adapter.version() == "sarvam saaras:v4 mode=transcribe language=hi-IN"


def test_sarvam_saarika_sends_no_mode(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sv-test")
    transport = FakeTransport("sarvam_speech_to_text.json")
    adapter = create_adapter("sarvam", "s", transport=transport, model="saarika:v2.5")
    assert adapter.transcribe(wav).text == EXPECTED
    (req,) = transport.requests
    assert b'name="model"\r\n\r\nsaarika:v2.5' in req.body
    assert b'name="mode"' not in req.body
    assert adapter.version() == "sarvam saarika:v2.5 language=hi-IN"


def test_sarvam_codemix_mode_is_sent(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sv-test")
    transport = FakeTransport("sarvam_speech_to_text.json")
    adapter = create_adapter("sarvam", "s", transport=transport, mode="codemix")
    adapter.transcribe(wav)
    assert b'name="mode"\r\n\r\ncodemix' in transport.requests[0].body
    assert "mode=codemix" in adapter.version()  # a different mode never reuses the cache


def test_sarvam_rejects_bad_mode_options() -> None:
    with pytest.raises(ValueError, match="unknown mode"):
        create_adapter("sarvam", "s", mode="shout")
    with pytest.raises(ValueError, match="saaras models only"):
        create_adapter("sarvam", "s", model="saarika:v2.5", mode="transcribe")


def test_sarvam_long_clip_fails_before_upload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sv-test")
    long_wav = audio_gen.write(tmp_path / "long.wav", audio_gen.tone(31.0, 8000), 8000)
    transport = FakeTransport("sarvam_speech_to_text.json")
    adapter = create_adapter("sarvam", "s", transport=transport)
    with pytest.raises(AdapterError, match="under 30 s"):
        adapter.transcribe(long_wav)
    assert transport.requests == []


def test_sarvam_key_comes_from_env_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    adapter = create_adapter("sarvam", "s", api_key="should-be-ignored")
    assert adapter.missing() == "no API key (set SARVAM_API_KEY)"


# --- retries -----------------------------------------------------------------------


class Script:
    """A transport that plays back responses (or raises exceptions) in order."""

    def __init__(self, *steps: Response | Exception) -> None:
        self.steps = list(steps)
        self.calls = 0

    def __call__(self, request: Request) -> Response:
        step = self.steps[min(self.calls, len(self.steps) - 1)]
        self.calls += 1
        if isinstance(step, Exception):
            raise step
        return step


REQUEST = Request("POST", "https://example.invalid", {}, b"")
OK = Response(200, b'{"transcript": "ok"}')


def retrying(inner: Transport, attempts: int) -> tuple[RetryingTransport, list[float]]:
    """A retrying transport on a fake clock that only moves while it waits."""
    waits: list[float] = []
    return RetryingTransport(inner, attempts, waits.append, lambda: sum(waits)), waits


def test_retry_backs_off_then_succeeds() -> None:
    inner = Script(Response(429, b""), TimeoutError(), Response(503, b""), OK)
    transport, waits = retrying(inner, 6)
    assert transport(REQUEST) is OK
    assert waits == [1.0, 2.0, 4.0]
    assert transport.overhead_s == 7.0
    assert transport(REQUEST) is OK
    assert transport.overhead_s == 0.0  # reset for each call


def test_retry_after_is_followed_up_to_a_cap() -> None:
    def limited(value: str) -> Response:
        return Response(429, b"", {"retry-after": value})

    bad = [limited("Wed, 21 Oct 2026 07:28:00 GMT"), limited("nan"), limited("-5")]
    transport, waits = retrying(Script(limited("7"), limited("9999"), *bad, OK), 6)
    assert transport(REQUEST) is OK
    assert waits == [7.0, 60.0, 4.0, 8.0, 16.0]


def test_retry_gives_up_after_max_attempts() -> None:
    inner = Script(Response(429, b"slow down"))
    transport, waits = retrying(inner, 3)
    assert transport(REQUEST).status == 429
    assert inner.calls == 3 and len(waits) == 2
    dead = Script(ConnectionResetError())
    with pytest.raises(AdapterError, match="network error after 2 attempt"):
        retrying(dead, 2)[0](REQUEST)
    assert dead.calls == 2


@pytest.mark.parametrize("status", [400, 402, 403, 500])
def test_other_statuses_are_not_retried(status: int) -> None:
    inner = Script(Response(status, b""))
    assert retrying(inner, 6)[0](REQUEST).status == status
    assert inner.calls == 1


def test_sarvam_retries_only_when_asked_and_leaves_waits_out_of_latency(
    wav: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sv-test")
    limited = Response(429, b"", {"retry-after": "0.5"})
    once = Script(limited, OK)
    with pytest.raises(AdapterError, match="HTTP 429"):
        create_adapter("sarvam", "s", transport=once).transcribe(wav)
    assert once.calls == 1
    adapter = create_adapter("sarvam", "s", transport=Script(limited, OK), max_attempts=2)
    result = adapter.transcribe(wav)
    assert result.text == "ok"
    assert adapter.retry_overhead_s() >= 0.45
    assert result.latency_s < 0.4
    assert adapter.version() == create_adapter("sarvam", "s").version()  # same cache entries


def test_402_is_out_of_credits(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SARVAM_API_KEY", "sv-test")
    inner = Script(Response(402, b"insufficient_quota_error"))
    with pytest.raises(OutOfCreditsError, match="HTTP 402"):
        create_adapter("sarvam", "s", transport=inner, max_attempts=6).transcribe(wav)
    assert inner.calls == 1


# --- shared error handling ---------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "env"),
    [
        ("deepgram", {"DEEPGRAM_API_KEY": "k"}),
        ("sarvam", {"SARVAM_API_KEY": "k"}),
        ("google", {"GOOGLE_ACCESS_TOKEN": "k", "GOOGLE_CLOUD_PROJECT": "p"}),
    ],
)
def test_http_errors_and_bad_shapes_raise(
    kind: str, env: dict[str, str], wav: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    denied = create_adapter(kind, "x", transport=FakeTransport(status=403, body=b'{"error":"no"}'))
    with pytest.raises(AdapterError, match="HTTP 403"):
        denied.transcribe(wav)
    garbage = create_adapter(kind, "x", transport=FakeTransport(body=b"<html>"))
    with pytest.raises(AdapterError, match="not JSON"):
        garbage.transcribe(wav)
    if kind != "google":  # google treats a missing "results" as silence
        wrong = create_adapter(kind, "x", transport=FakeTransport(body=b'{"unexpected": 1}'))
        with pytest.raises(AdapterError, match="unexpected response"):
            wrong.transcribe(wav)


def test_multipart_encoding() -> None:
    body, content_type = multipart({"a": "1"}, {"file": ("x.wav", b"RIFF", "audio/wav")})
    boundary = content_type.split("boundary=")[1]
    assert body.startswith(f"--{boundary}\r\n".encode())
    assert body.endswith(f"--{boundary}--\r\n".encode())
    assert b'filename="x.wav"' in body and b"RIFF" in body


def test_network_is_blocked_in_tests() -> None:
    with pytest.raises(RuntimeError, match="blocked"):
        urllib_transport(Request("GET", "https://example.com", {}, b""))
    with pytest.raises(RuntimeError, match="blocked"):
        socket.create_connection(("example.com", 443))


# --- local models with injected fakes ----------------------------------------------


def test_indicconformer_with_fake_model(wav: Path) -> None:
    calls: list[tuple[object, str, str]] = []

    def fake_model(audio: object, language: str, decoding: str) -> str:
        calls.append((audio, language, decoding))
        return "नमस्ते"

    adapter = create_adapter("indicconformer", "ic", model=fake_model, decoding="rnnt")
    assert adapter.missing() is None
    result = adapter.transcribe(wav)
    assert result.text == "नमस्ते"
    assert result.cost_usd is None
    audio, language, decoding = calls[0]
    assert (language, decoding) == ("hi", "rnnt")
    assert np.asarray(audio).shape == (1, 48000)


def test_faster_whisper_with_fake_model(wav: Path) -> None:
    class Segment:
        def __init__(self, text: str) -> None:
            self.text = text

    class FakeWhisper:
        def transcribe(self, audio: object, language: str, beam_size: int) -> tuple[object, None]:
            assert (language, beam_size) == ("hi", 5)
            assert np.asarray(audio).shape == (48000,)
            return iter([Segment(" मुझे लोन "), Segment("चाहिए ")]), None

    adapter = create_adapter("faster_whisper", "w", model="tiny")
    adapter._model = FakeWhisper()  # type: ignore[attr-defined]
    assert adapter.transcribe(wav).text == "मुझे लोन चाहिए"
