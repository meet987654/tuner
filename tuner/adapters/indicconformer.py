"""AI4Bharat IndicConformer 600M multilingual, run locally.

Model card: https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual
The repository is gated: accept its conditions on Hugging Face and set HF_TOKEN. It loads
with `trust_remote_code=True`, which runs code from that repository, and needs
transformers, torch and torchaudio (pip install "tuner-asr[indic]"). About 2.6 GB.

The repository's commit hash is resolved when the system is set up and goes into
`version()` (so the cache never mixes results from two revisions) and `revision()` (so
run.json records it). If it can't be resolved, setup raises instead of running unpinned.
The `revision` option pins a commit by hand.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from tuner.adapters.base import ASRAdapter

REPO_ID = "ai4bharat/indic-conformer-600m-multilingual"


class RevisionError(ValueError):
    """The model's commit hash could not be resolved, or the loaded files don't match it."""


def resolve_commit(repo_id: str) -> str:
    """The repository's current commit on Hugging Face, else the locally cached one."""
    errors: list[str] = []
    try:
        from huggingface_hub import HfApi

        sha = HfApi().model_info(repo_id).sha
        if sha:
            return sha
        errors.append("Hugging Face returned no commit hash")
    except Exception as e:  # offline, gated, rate-limited: try the local snapshot next
        errors.append(f"Hugging Face: {type(e).__name__}: {e}")
    try:
        from huggingface_hub import snapshot_download

        return Path(snapshot_download(repo_id, local_files_only=True)).name
    except Exception as e:
        errors.append(f"local cache: {type(e).__name__}: {e}")
    raise RevisionError(
        f"can't resolve the commit hash of {repo_id}; refusing to run unpinned ("
        + "; ".join(errors)
        + ")"
    )


class IndicConformerAdapter(ASRAdapter):
    kind = "indicconformer"

    def __init__(self, name: str, model: Any = None, **options: Any) -> None:
        super().__init__(name, **options)
        self.language = str(options.get("language", "hi"))
        self.decoding = str(options.get("decoding", "ctc"))
        self.repo_id = str(options.get("repo_id", REPO_ID))
        self._model = model  # tests inject a fake
        self._resolver: Callable[[str], str] = options.get("resolver", resolve_commit)
        pinned = options.get("revision")
        self._revision: str | None = str(pinned) if pinned else None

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

    def revision(self) -> str:
        if self._revision is None:
            self._revision = self._resolver(self.repo_id)
        return self._revision

    def version(self) -> str:
        return (
            f"indicconformer {self.repo_id}@{self.revision()} "
            f"decoding={self.decoding} language={self.language}"
        )

    def _load(self) -> Any:
        if self._model is None:
            from transformers import AutoModel

            sha = self.revision()
            model = AutoModel.from_pretrained(self.repo_id, revision=sha, trust_remote_code=True)
            # The repository's loader fetches its assets itself; its snapshot folder is
            # named after the commit it got. Refuse anything but the pinned one.
            loaded = Path(str(model.config.ts_folder)).name
            if loaded != sha:
                raise RevisionError(f"{self.repo_id}: loaded commit {loaded}, expected {sha}")
            self._model = model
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
