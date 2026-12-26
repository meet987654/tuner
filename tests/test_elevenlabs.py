"""ElevenLabs Scribe. Synthetic fixture response; nothing touches the network."""

from pathlib import Path

import pytest

from tests import audio_gen
from tests.test_adapters import EXPECTED, FakeTransport
from tuner.adapters import AdapterError, create_adapter


@pytest.fixture
def wav(tmp_path: Path) -> Path:
    return audio_gen.write(tmp_path / "u.wav", audio_gen.tone(3.0, 16000), 16000)


def test_request_and_parse(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ELEVENLABS_API_KEY", "el-test-key")
    transport = FakeTransport("elevenlabs_stt.json")
    adapter = create_adapter("elevenlabs", "el", transport=transport)
    assert adapter.missing() is None
    result = adapter.transcribe(wav)
    assert result.text == EXPECTED
    assert result.cost_usd == pytest.approx(3.0 / 60 * 0.20 / 60)
    (req,) = transport.requests
    assert req.url == "https://api.elevenlabs.io/v1/speech-to-text"
    assert req.headers["xi-api-key"] == "el-test-key"
    for name, value in (
        ("model_id", "scribe_v3"),
        ("language_code", "hin"),
        ("tag_audio_events", "false"),
    ):
        assert f'name="{name}"\r\n\r\n{value}\r\n'.encode() in req.body
    assert b'name="keyterms"' not in req.body and wav.read_bytes() in req.body


def test_without_key_is_skippable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    missing = create_adapter("elevenlabs", "el").missing()
    assert missing == "no API key (set ELEVENLABS_API_KEY)"


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [(403, b'{"detail":"no"}', "HTTP 403"), (200, b'{"x":1}', "unexpected response")],
)
def test_errors_raise(wav: Path, status: int, body: bytes, message: str) -> None:
    transport = FakeTransport(status=status, body=body)
    with pytest.raises(AdapterError, match=message):
        create_adapter("elevenlabs", "el", transport=transport).transcribe(wav)
