"""Sarvam AI speech-to-text REST API. Key: SARVAM_API_KEY.

Docs: https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api
Saarika is listed under deprecated models; Sarvam recommends `saaras:v4` with
mode "transcribe". The REST endpoint takes audio up to 30 seconds.

No price is set: the units on https://www.sarvam.ai/api-pricing were unclear when this
was written (2026-12-13). Set one in the bench config once checked.
"""

import os
from pathlib import Path
from typing import Any

from tuner.adapters.base import AdapterError, ASRAdapter
from tuner.adapters.http import Request, Transport, check, multipart, urllib_transport

ENV_KEY = "SARVAM_API_KEY"
URL = "https://api.sarvam.ai/speech-to-text"


class SarvamAdapter(ASRAdapter):
    kind = "sarvam"

    def __init__(self, name: str, transport: Transport | None = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.model = str(options.get("model", "saaras:v4"))
        self.mode = str(options.get("mode", "transcribe"))
        self.language = str(options.get("language", "hi-IN"))
        self.transport = transport or urllib_transport

    def missing(self) -> str | None:
        return None if os.environ.get(ENV_KEY) else f"no API key (set {ENV_KEY})"

    def version(self) -> str:
        return f"sarvam {self.model} mode={self.mode} language={self.language}"

    def _transcribe(self, audio_path: Path) -> str:
        body, content_type = multipart(
            {"model": self.model, "mode": self.mode, "language_code": self.language},
            {"file": (audio_path.name, audio_path.read_bytes(), "audio/wav")},
        )
        request = Request(
            "POST",
            URL,
            {"api-subscription-key": os.environ.get(ENV_KEY, ""), "Content-Type": content_type},
            body,
        )
        data = check(self.transport(request), "sarvam")
        if not isinstance(data, dict) or "transcript" not in data:
            raise AdapterError("sarvam: unexpected response shape")
        return str(data["transcript"])
