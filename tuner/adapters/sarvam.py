"""Sarvam AI speech-to-text REST API (Saaras and Saarika). Key: SARVAM_API_KEY.

Docs: https://docs.sarvam.ai/api-reference-docs/speech-to-text/transcribe
Sarvam recommends `saaras:v4` with mode "transcribe"; Saarika is listed as deprecated but
can still be configured (`model: "saarika:v2.5"`). The `mode` field applies to Saaras
models only, so it is not sent for Saarika. The REST endpoint is for clips under 30
seconds; longer clips fail here before any upload (gold utterances are 2-20 s).

`max_attempts` (default 1, no retries) retries rate limits, 503 and network errors with
backoff. Bench configs set it; the shadow proxy should not, since a live caller would wait.

Sarvam bills in rupees. The price below converts its pay-as-you-go rate at the exchange
rate its own pricing page shows; tax is excluded.
"""

import os
from pathlib import Path
from typing import Any, ClassVar

import soundfile as sf

from tuner.adapters.base import AdapterError, ASRAdapter, Price
from tuner.adapters.http import (
    Request,
    RetryingTransport,
    Transport,
    check,
    multipart,
    urllib_transport,
)

ENV_KEY = "SARVAM_API_KEY"
URL = "https://api.sarvam.ai/speech-to-text"
MAX_SECONDS = 30.0
# Valid `mode` values for Saaras models (from the API reference, checked 2026-12-17).
SAARAS_MODES = frozenset({"transcribe", "translate", "verbatim", "translit", "codemix"})


class SarvamAdapter(ASRAdapter):
    kind = "sarvam"
    price: ClassVar[Price | None] = Price(
        usd_per_minute=0.49 / 94,
        source=(
            "https://docs.sarvam.ai/api/getting-started/pricing (pay as you go, INR 0.49/min "
            "excluding GST, at the page's INR 94 = USD 1)"
        ),
        checked="2026-12-19",
    )

    def __init__(self, name: str, transport: Transport | None = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.model = str(options.get("model", "saaras:v4"))
        self.language = str(options.get("language", "hi-IN"))
        self.transport = RetryingTransport(
            transport or urllib_transport, int(options.get("max_attempts", 1))
        )
        self.mode: str | None = None
        if self.model.startswith("saaras"):
            self.mode = str(options.get("mode", "transcribe"))
            if self.mode not in SAARAS_MODES:
                raise ValueError(
                    f"sarvam: unknown mode {self.mode!r}; choose from {sorted(SAARAS_MODES)}"
                )
        elif "mode" in options:
            raise ValueError(f"sarvam: mode applies to saaras models only, not {self.model}")

    def missing(self) -> str | None:
        return None if os.environ.get(ENV_KEY) else f"no API key (set {ENV_KEY})"

    def retry_overhead_s(self) -> float:
        return self.transport.overhead_s

    def version(self) -> str:
        mode = f" mode={self.mode}" if self.mode else ""
        return f"sarvam {self.model}{mode} language={self.language}"

    def _transcribe(self, audio_path: Path) -> str:
        duration = sf.info(audio_path).duration
        if duration >= MAX_SECONDS:
            raise AdapterError(
                f"sarvam: {audio_path.name} is {duration:.1f} s; the REST API takes clips "
                f"under {MAX_SECONDS:.0f} s"
            )
        fields = {"model": self.model, "language_code": self.language}
        if self.mode:
            fields["mode"] = self.mode
        body, content_type = multipart(
            fields, {"file": (audio_path.name, audio_path.read_bytes(), "audio/wav")}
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
