"""ElevenLabs Scribe speech-to-text API. Key: ELEVENLABS_API_KEY.

Docs: https://elevenlabs.io/docs/api-reference/speech-to-text/convert. The default is
`scribe_v3` (https://elevenlabs.io/docs/overview/models#scribe-v3) with
`language_code: hin`. `numbers_format` and `secondary_language_codes` are left unset.
Audio-event tags such as
"(laughter)" are turned off, since they are not speech. No keyterms are sent.
"""

import os
from pathlib import Path
from typing import Any, ClassVar

from tuner.adapters.base import AdapterError, ASRAdapter, Price
from tuner.adapters.http import (
    Request,
    RetryingTransport,
    Transport,
    check,
    multipart,
    urllib_transport,
)

ENV_KEY = "ELEVENLABS_API_KEY"
URL = "https://api.elevenlabs.io/v1/speech-to-text"


class ElevenLabsAdapter(ASRAdapter):
    kind = "elevenlabs"
    price: ClassVar[Price | None] = Price(
        0.20 / 60, "https://elevenlabs.io/pricing/api (Scribe v3, USD 0.20/hour)", "2026-12-26"
    )

    def __init__(self, name: str, transport: Transport | None = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.model = str(options.get("model", "scribe_v3"))
        self.language = str(options.get("language", "hin"))
        self.transport = RetryingTransport(
            transport or urllib_transport, int(options.get("max_attempts", 1))
        )

    def missing(self) -> str | None:
        return None if os.environ.get(ENV_KEY) else f"no API key (set {ENV_KEY})"

    def retry_overhead_s(self) -> float:
        return self.transport.overhead_s

    def version(self) -> str:
        return f"elevenlabs {self.model} language_code={self.language} tag_audio_events=false"

    def _transcribe(self, audio_path: Path) -> str:
        fields = {
            "model_id": self.model,
            "language_code": self.language,
            "tag_audio_events": "false",
            "timestamps_granularity": "none",
        }
        body, content_type = multipart(
            fields, {"file": (audio_path.name, audio_path.read_bytes(), "audio/wav")}
        )
        request = Request(
            "POST",
            URL,
            {"xi-api-key": os.environ.get(ENV_KEY, ""), "Content-Type": content_type},
            body,
        )
        data = check(self.transport(request), "elevenlabs")
        if not isinstance(data, dict) or "text" not in data:
            raise AdapterError("elevenlabs: unexpected response shape")
        return str(data["text"])
