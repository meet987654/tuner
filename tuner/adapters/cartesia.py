"""Cartesia batch speech-to-text (`POST /stt`). Key: CARTESIA_API_KEY.

Docs: https://docs.cartesia.ai/api-reference/stt/transcribe and
https://docs.cartesia.ai/use-the-api/stt/compare-endpoints. The batch endpoint takes
`ink-whisper` only. Cartesia's newer models (`ink-2`, `ink-preview`) stream over WebSocket,
which this HTTP client does not speak, so they are not covered here.

`language` is set to `hi`: left out, it defaults to `en` and other speech can come back
translated into English. No cost is estimated: Cartesia bills in plan credits (1 credit per
2 seconds of audio for this endpoint).
"""

import os
from pathlib import Path
from typing import Any

from tuner.adapters.base import AdapterError, ASRAdapter
from tuner.adapters.http import (
    Request,
    RetryingTransport,
    Transport,
    check,
    multipart,
    urllib_transport,
)

ENV_KEY = "CARTESIA_API_KEY"
URL = "https://api.cartesia.ai/stt"
API_VERSION = "2026-08-14"


class CartesiaAdapter(ASRAdapter):
    kind = "cartesia"

    def __init__(self, name: str, transport: Transport | None = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.model = str(options.get("model", "ink-whisper"))
        self.language = str(options.get("language", "hi"))
        self.transport = RetryingTransport(
            transport or urllib_transport, int(options.get("max_attempts", 1))
        )

    def missing(self) -> str | None:
        return None if os.environ.get(ENV_KEY) else f"no API key (set {ENV_KEY})"

    def retry_overhead_s(self) -> float:
        return self.transport.overhead_s

    def version(self) -> str:
        return f"cartesia {self.model} language={self.language} api={API_VERSION}"

    def _transcribe(self, audio_path: Path) -> str:
        body, content_type = multipart(
            {"model": self.model, "language": self.language},
            {"file": (audio_path.name, audio_path.read_bytes(), "audio/wav")},
        )
        headers = {
            "Authorization": f"Bearer {os.environ.get(ENV_KEY, '')}",
            "Cartesia-Version": API_VERSION,
            "Content-Type": content_type,
        }
        data = check(self.transport(Request("POST", URL, headers, body)), "cartesia")
        if not isinstance(data, dict) or "text" not in data:
            raise AdapterError("cartesia: unexpected response shape")
        return str(data["text"])
