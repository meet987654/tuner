"""AI4Bharat IndicConformer 600M multilingual, run locally.

Model card: https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual
The repository is gated: accept its conditions on Hugging Face and set HF_TOKEN. It loads
with `trust_remote_code=True`, which runs code from that repository, and needs
transformers, torch and torchaudio (pip install "tuner-asr[indic]"). About 2.6 GB.
"""

from pathlib import Path
from typing import Any

from tuner.adapters.base import ASRAdapter

REPO_ID = "ai4bharat/indic-conformer-600m-multilingual"


class IndicConformerAdapter(ASRAdapter):
    kind = "indicconformer"

    def __init__(self, name: str, model: Any = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.language = str(options.get("language", "hi"))
        self.decoding = str(options.get("decoding", "ctc"))
        self.repo_id = str(options.get("repo_id", REPO_ID))
        self._model = model  # tests inject a fake

    def missing(self) -> str | None:
        if self._model is not None:
            return None
        try:
            import torch  # noqa: F401
            import torchaudio  # noqa: F401
            import transformers  # noqa: F401
        except ImportError:
            return 'transformers/torch/torchaudio not installed (pip install "tuner-asr[indic]")'
        return None

    def version(self) -> str:
        return f"indicconformer {self.repo_id} decoding={self.decoding} language={self.language}"

    def _load(self) -> Any:
        if self._model is None:
            from transformers import AutoModel

            self._model = AutoModel.from_pretrained(self.repo_id, trust_remote_code=True)
        return self._model

    def close(self) -> None:
        self._model = None

    def warm_up(self) -> None:
        self._load()

    def _transcribe(self, audio_path: Path) -> str:
        from tuner.ingest.audio import load_audio

        model = self._load()
        samples, _ = load_audio(audio_path)  # 16 kHz mono float32
        try:
            import torch

            wav: Any = torch.from_numpy(samples).unsqueeze(0)
        except ImportError:  # only reachable with an injected fake model
            wav = samples[None, :]
        return str(model(wav, self.language, self.decoding))
