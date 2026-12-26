"""Speech-to-text adapters, one file per system. Create them by kind with `create_adapter`."""

import importlib
from typing import Any

from tuner.adapters.base import (
    AdapterError,
    ASRAdapter,
    OutOfCreditsError,
    Price,
    Transcription,
)

ADAPTERS: dict[str, str] = {
    "deepgram": "tuner.adapters.deepgram:DeepgramAdapter",
    "elevenlabs": "tuner.adapters.elevenlabs:ElevenLabsAdapter",
    "cartesia": "tuner.adapters.cartesia:CartesiaAdapter",
    "google": "tuner.adapters.google:GoogleAdapter",
    "sarvam": "tuner.adapters.sarvam:SarvamAdapter",
    "faster_whisper": "tuner.adapters.faster_whisper:FasterWhisperAdapter",
    "indicconformer": "tuner.adapters.indicconformer:IndicConformerAdapter",
}


def adapter_class(kind: str) -> type[ASRAdapter]:
    if kind not in ADAPTERS:
        raise ValueError(f"unknown adapter {kind!r}; choose from {sorted(ADAPTERS)}")
    module_name, class_name = ADAPTERS[kind].split(":")
    cls: type[ASRAdapter] = getattr(importlib.import_module(module_name), class_name)
    return cls


def create_adapter(kind: str, name: str, **options: Any) -> ASRAdapter:
    return adapter_class(kind)(name, **options)


__all__ = [
    "ADAPTERS",
    "ASRAdapter",
    "AdapterError",
    "OutOfCreditsError",
    "Price",
    "Transcription",
    "create_adapter",
]
