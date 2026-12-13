"""Shadow-routing proxy.

POST /transcribe with the raw audio file as the request body. The primary system
transcribes it and its result goes straight back to the caller. The same audio is then
handed to a background thread pool for the candidate; the caller never waits for it and
never sees its output. Both results, their latencies and a word diff go to SQLite.

If the candidate falls behind (more than `max_pending` jobs queued), new requests are
not shadowed rather than letting the queue grow without bound; they are counted in
/health as `dropped`.
"""

import hashlib
import io
import tempfile
import threading
import uuid
from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import soundfile as sf
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from tuner.adapters.base import ASRAdapter
from tuner.shadow.store import ShadowRecord, ShadowStore


class ShadowState:
    def __init__(
        self,
        primary: ASRAdapter,
        candidate: ASRAdapter,
        store: ShadowStore,
        workers: int,
        max_pending: int,
        spool_dir: Path | None,
    ) -> None:
        self.primary = primary
        self.candidate = candidate
        self.store = store
        self.executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="shadow")
        self.slots = threading.BoundedSemaphore(max_pending)
        self.spool_dir = spool_dir
        self.lock = threading.Lock()
        self.dropped = 0
        self.shadowed = 0
        self.candidate_errors = 0

    def run_candidate(self, path: Path, base: ShadowRecord) -> None:
        """Runs in the background pool. Never raises: errors are logged in the record."""
        text: str | None = None
        latency: float | None = None
        error: str | None = None
        try:
            result = self.candidate.transcribe(path)
            text, latency = result.text, result.latency_s
        except Exception as e:  # noqa: BLE001 - any candidate failure is just data
            error = f"{type(e).__name__}: {e}"[:500]
        finally:
            path.unlink(missing_ok=True)
            self.slots.release()
        record = ShadowRecord(
            **{
                **base.__dict__,
                "candidate_text": text,
                "candidate_latency_s": latency,
                "candidate_error": error,
            }
        )
        try:
            self.store.add(record)
        finally:
            with self.lock:
                self.shadowed += 1
                self.candidate_errors += error is not None


def _audio_seconds(body: bytes) -> float | None:
    try:
        return float(sf.info(io.BytesIO(body)).duration)
    except Exception:  # noqa: BLE001 - duration is optional metadata
        return None


def create_app(
    primary: ASRAdapter,
    candidate: ASRAdapter,
    store: ShadowStore,
    *,
    workers: int = 1,
    max_pending: int = 100,
    spool_dir: Path | None = None,
) -> FastAPI:
    state = ShadowState(primary, candidate, store, workers, max_pending, spool_dir)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        # finish logging what is already queued before exiting
        state.executor.shutdown(wait=True)

    app = FastAPI(title="tuner shadow proxy", lifespan=lifespan)
    app.state.shadow = state

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "primary": primary.name,
            "candidate": candidate.name,
            "shadowed": state.shadowed,
            "candidate_errors": state.candidate_errors,
            "dropped": state.dropped,
        }

    @app.post("/transcribe")
    async def transcribe(request: Request) -> dict[str, Any]:
        body = await request.body()
        if not body:
            raise HTTPException(400, "send the audio file as the request body")
        request_id = uuid.uuid4().hex
        with tempfile.NamedTemporaryFile(
            suffix=".wav", prefix="shadow-", dir=spool_dir, delete=False
        ) as f:
            f.write(body)
            path = Path(f.name)

        try:
            result = await run_in_threadpool(primary.transcribe, path)
        except Exception as e:
            path.unlink(missing_ok=True)
            raise HTTPException(502, f"primary failed: {type(e).__name__}") from e

        if state.slots.acquire(blocking=False):
            base = ShadowRecord(
                request_id=request_id,
                audio_sha256=hashlib.sha256(body).hexdigest(),
                audio_seconds=_audio_seconds(body),
                primary_system=primary.name,
                primary_text=result.text,
                primary_latency_s=result.latency_s,
                candidate_system=candidate.name,
                candidate_text=None,
                candidate_latency_s=None,
                candidate_error=None,
            )
            state.executor.submit(state.run_candidate, path, base)
        else:
            path.unlink(missing_ok=True)
            with state.lock:
                state.dropped += 1

        return {
            "request_id": request_id,
            "system": primary.name,
            "text": result.text,
            "latency_s": result.latency_s,
        }

    return app
