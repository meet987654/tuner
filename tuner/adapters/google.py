"""Google Cloud Speech-to-Text v2 with Chirp 3.

Needs GOOGLE_CLOUD_PROJECT and an OAuth access token in GOOGLE_ACCESS_TOKEN (for
example from `gcloud auth print-access-token`). The v2 API uses OAuth, not API keys.

Docs: https://docs.cloud.google.com/speech-to-text/docs/models/chirp-3
Recognize is for audio under one minute.
"""

import base64
import json
import os
from pathlib import Path
from typing import Any

from tuner.adapters.base import AdapterError, ASRAdapter, Price
from tuner.adapters.http import Request, Transport, check, urllib_transport

ENV_TOKEN = "GOOGLE_ACCESS_TOKEN"
ENV_PROJECT = "GOOGLE_CLOUD_PROJECT"


class GoogleAdapter(ASRAdapter):
    kind = "google"
    price = Price(
        0.016,
        "https://cloud.google.com/speech-to-text/pricing (V2 standard, first 500k min)",
        "2026-12-13",
    )

    def __init__(self, name: str, transport: Transport | None = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.model = str(options.get("model", "chirp_3"))
        self.language = str(options.get("language", "hi-IN"))
        self.location = str(options.get("location", "us"))
        self.transport = transport or urllib_transport

    def missing(self) -> str | None:
        absent = [v for v in (ENV_TOKEN, ENV_PROJECT) if not os.environ.get(v)]
        return f"no API key (set {' and '.join(absent)})" if absent else None

    def version(self) -> str:
        return f"google speech v2 {self.model} language={self.language} location={self.location}"

    def url(self) -> str:
        project = os.environ.get(ENV_PROJECT, "")
        host = (
            "speech.googleapis.com"
            if self.location == "global"
            else f"{self.location}-speech.googleapis.com"
        )
        return (
            f"https://{host}/v2/projects/{project}/locations/{self.location}"
            "/recognizers/_:recognize"
        )

    def _transcribe(self, audio_path: Path) -> str:
        payload = {
            "config": {
                "autoDecodingConfig": {},
                "languageCodes": [self.language],
                "model": self.model,
            },
            "content": base64.b64encode(audio_path.read_bytes()).decode("ascii"),
        }
        request = Request(
            "POST",
            self.url(),
            {
                "Authorization": f"Bearer {os.environ.get(ENV_TOKEN, '')}",
                "Content-Type": "application/json",
            },
            json.dumps(payload).encode("utf-8"),
        )
        data = check(self.transport(request), "google")
        if not isinstance(data, dict):
            raise AdapterError("google: unexpected response shape")
        try:
            parts = [
                r["alternatives"][0]["transcript"]
                for r in data.get("results", [])
                if r.get("alternatives")
            ]
        except (KeyError, IndexError, TypeError) as e:
            raise AdapterError("google: unexpected response shape") from e
        return " ".join(p.strip() for p in parts)
