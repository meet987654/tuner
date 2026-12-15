"""OpenAI Whisper run locally with faster-whisper (CTranslate2). CPU friendly with int8.

Install: pip install "tuner-asr[whisper]". Models (tiny, base, small, medium, large-v3,
large-v3-turbo) download from the Hugging Face Hub on first use.
"""

from pathlib import Path
from typing import Any

from tuner.adapters.base import ASRAdapter


class FasterWhisperAdapter(ASRAdapter):
    kind = "faster_whisper"

    def __init__(self, name: str, **options: Any) -> None:
        super().__init__(name, **options)
        self.model_size = str(options.get("model", "small"))
        self.language = options.get("language", "hi")
        self.compute_type = str(options.get("compute_type", "int8"))
        self.beam_size = int(options.get("beam_size", 5))
        self.cpu_threads = int(options.get("cpu_threads", 0))
        self._model: Any = None

    def missing(self) -> str | None:
        try:
            import faster_whisper  # noqa: F401
        except ImportError:
            return 'faster-whisper not installed (pip install "tuner-asr[whisper]")'
        return None

    def version(self) -> str:
        import faster_whisper

        return (
            f"faster-whisper {faster_whisper.__version__} model={self.model_size} "
            f"compute={self.compute_type} beam={self.beam_size} language={self.language} "
            f"cpu_threads={self.cpu_threads}"
        )

    def _load(self) -> Any:
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_size,
                device="cpu",
                compute_type=self.compute_type,
                cpu_threads=self.cpu_threads,
            )
        return self._model

    def close(self) -> None:
        self._model = None

    def warm_up(self) -> None:
        """Load the model before timing, so the first file's latency excludes loading."""
        self._load()

    def _transcribe(self, audio_path: Path) -> str:
        from tuner.ingest.audio import load_audio

        # Pass samples, not a path: faster-whisper's own decoder needs a matching PyAV.
        samples, _ = load_audio(audio_path)  # 16 kHz mono float32
        segments, _info = self._load().transcribe(
            samples, language=self.language, beam_size=self.beam_size
        )
        return " ".join(s.text.strip() for s in segments)
