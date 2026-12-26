"""Cartesia batch STT. Synthetic fixture response; nothing touches the network."""

from pathlib import Path

import pytest

from tests import audio_gen
from tests.test_adapters import EXPECTED, FakeTransport
from tuner.adapters import AdapterError, create_adapter


@pytest.fixture
def wav(tmp_path: Path) -> Path:
    return audio_gen.write(tmp_path / "u.wav", audio_gen.tone(3.0, 16000), 16000)


def test_request_and_parse(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CARTESIA_API_KEY", "ca-test-key")
    transport = FakeTransport("cartesia_stt.json")
    adapter = create_adapter("cartesia", "c", transport=transport)
    assert adapter.missing() is None
    result = adapter.transcribe(wav)
    assert result.text == EXPECTED and result.cost_usd is None
    (req,) = transport.requests
    assert req.url == "https://api.cartesia.ai/stt"
    assert req.headers["Authorization"] == "Bearer ca-test-key"
    assert req.headers["Cartesia-Version"] == "2026-08-14"
    for name, value in (("model", "ink-whisper"), ("language", "hi")):
        assert f'name="{name}"\r\n\r\n{value}\r\n'.encode() in req.body
    assert wav.read_bytes() in req.body


def test_without_key_is_skippable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CARTESIA_API_KEY", raising=False)
    missing = create_adapter("cartesia", "c").missing()
    assert missing == "no API key (set CARTESIA_API_KEY)"


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [(401, b'{"message":"no"}', "HTTP 401"), (200, b'{"x":1}', "unexpected response")],
)
def test_errors_raise(wav: Path, status: int, body: bytes, message: str) -> None:
    transport = FakeTransport(status=status, body=body)
    with pytest.raises(AdapterError, match=message):
        create_adapter("cartesia", "c", transport=transport).transcribe(wav)
