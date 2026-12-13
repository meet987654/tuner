"""Deepgram pre-recorded API (Nova-3). Key: DEEPGRAM_API_KEY.

Docs: https://developers.deepgram.com/docs/models-languages-overview (nova-3 supports `hi`).
"""

import os
import urllib.parse
from pathlib import Path
from typing import Any

from tuner.adapters.base import AdapterError, ASRAdapter, Price
from tuner.adapters.http import Request, Transport, check, urllib_transport

ENV_KEY = "DEEPGRAM_API_KEY"
URL = "https://api.deepgram.com/v1/listen"


class DeepgramAdapter(ASRAdapter):
    kind = "deepgram"
    price = Price(
        0.0048, "https://deepgram.com/pricing (Nova-3 monolingual, pay as you go)", "2026-12-13"
    )

    def __init__(self, name: str, transport: Transport | None = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.model = str(options.get("model", "nova-3"))
        self.language = str(options.get("language", "hi"))
        self.transport = transport or urllib_transport

    def missing(self) -> str | None:
        return None if os.environ.get(ENV_KEY) else f"no API key (set {ENV_KEY})"

    def version(self) -> str:
        return f"deepgram {self.model} language={self.language}"

    def _transcribe(self, audio_path: Path) -> str:
        query = urllib.parse.urlencode(
            {"model": self.model, "language": self.language, "smart_format": "false"}
        )
        request = Request(
            "POST",
            f"{URL}?{query}",
            {"Authorization": f"Token {os.environ.get(ENV_KEY, '')}", "Content-Type": "audio/wav"},
            audio_path.read_bytes(),
        )
        data = check(self.transport(request), "deepgram")
        try:
            return str(data["results"]["channels"][0]["alternatives"][0]["transcript"])
        except (KeyError, IndexError, TypeError) as e:
            raise AdapterError("deepgram: unexpected response shape") from e
