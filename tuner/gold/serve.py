"""`tuner gold serve`: a local page for correcting reference transcripts.

Standard library only, and bound to 127.0.0.1. Requests must name this computer in their
Host header and saves must be JSON, so another website open in the same browser can
neither read the calls nor write to the gold set.

- GET  /            the page
- GET  /api/clips   every clip, with the chosen system's output if there is one
- GET  /audio?id=   one clip's audio, read from where it is; supports seeking (Range)
- POST /api/save    {"id", "text", "base_text", "entities", "base_entities", "drop_entities",
                     "language_mix", "base_language_mix", "audio_quality", "base_audio_quality"}
"""

import json
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from pydantic import BaseModel, ConfigDict, ValidationError

from tuner.gold.correct import GoldStore, LostEntitiesError, StaleTextError
from tuner.gold.hinglish import DIGIT_VALUE_TYPES
from tuner.gold.schema import (
    AudioQuality,
    Entity,
    EntityType,
    GoldUtterance,
    LanguageMix,
)

HOST = "127.0.0.1"
PAGE = Path(__file__).with_name("page.html")
MAX_BODY = 1 << 20
AUDIO_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
}


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    text: str
    base_text: str
    entities: list[Entity] | None = None  # None leaves the tags alone
    base_entities: list[Entity] | None = None
    drop_entities: bool = False
    language_mix: LanguageMix | None = None  # None leaves it alone
    base_language_mix: LanguageMix | None = None
    audio_quality: AudioQuality | None = None
    base_audio_quality: AudioQuality | None = None


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """(first, last) byte for a single-range header; None means send the whole file.

    Raises ValueError when the range starts past the end.
    """
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header or "")
    if match is None or match.group(0) == "bytes=-":
        return None
    first, last = match.groups()
    if not first:  # the last N bytes
        start, end = max(size - int(last), 0), size - 1
    else:
        start, end = int(first), min(int(last), size - 1) if last else size - 1
    if start > end:
        raise ValueError("range not satisfiable")
    return start, end


class GoldServer(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows, address reuse would let two servers share the port silently.
    allow_reuse_address = os.name != "nt"

    def __init__(
        self, store: GoldStore, port: int, system: str | None, hypotheses: dict[str, str]
    ) -> None:
        super().__init__((HOST, port), Handler)
        self.store = store
        self.system = system
        self.hypotheses = hypotheses

    def clip(self, u: GoldUtterance) -> dict[str, Any]:
        return u.model_dump(mode="json") | {"hypothesis": self.hypotheses.get(u.id)}


class Handler(BaseHTTPRequestHandler):
    server: GoldServer

    def log_message(self, format: str, *args: Any) -> None:
        """Keep clip ids out of the terminal."""

    def _send(
        self, status: int, body: bytes, content_type: str, headers: dict[str, str] | None = None
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: dict[str, Any]) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _error(self, status: int, message: str, **extra: Any) -> None:
        self._json(status, {"error": message, **extra})

    def _is_local(self) -> bool:
        port = self.server.server_port
        if self.headers.get("Host") in (f"{HOST}:{port}", f"localhost:{port}"):
            return True
        self._error(HTTPStatus.FORBIDDEN, "open this page at 127.0.0.1")
        return False

    def do_GET(self) -> None:
        if not self._is_local():
            return
        url = urlsplit(self.path)
        try:
            if url.path == "/":
                self._send(HTTPStatus.OK, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/api/clips":
                clips = [self.server.clip(u) for u in self.server.store.load()]
                data = {
                    "system": self.server.system,
                    "entity_types": [t.value for t in EntityType],
                    "language_mixes": [v.value for v in LanguageMix],
                    "audio_qualities": [v.value for v in AudioQuality],
                    "digit_types": sorted(t.value for t in DIGIT_VALUE_TYPES),
                    "clips": clips,
                }
                self._json(HTTPStatus.OK, data)
            elif url.path == "/audio":
                self._audio(parse_qs(url.query).get("id", [""])[0])
            else:
                self._error(HTTPStatus.NOT_FOUND, "not found")
        except ConnectionError:
            pass  # the browser stopped loading, e.g. moved to another clip
        except (OSError, ValueError) as e:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, str(e))

    def _audio(self, clip_id: str) -> None:
        store = self.server.store
        clip = next((u for u in store.load() if u.id == clip_id), None)
        path = store.audio_path(clip) if clip else None
        content_type = AUDIO_TYPES.get(path.suffix.lower()) if path else None
        if path is None or content_type is None or not path.is_file():
            self._error(HTTPStatus.NOT_FOUND, "audio not found")
            return
        data = path.read_bytes()  # clips are seconds long
        headers = {"Accept-Ranges": "bytes"}
        try:
            span = parse_range(self.headers.get("Range"), len(data))
        except ValueError:
            headers["Content-Range"] = f"bytes */{len(data)}"
            self._send(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, b"", content_type, headers)
            return
        if span is None:
            self._send(HTTPStatus.OK, data, content_type, headers)
            return
        start, end = span
        headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
        self._send(HTTPStatus.PARTIAL_CONTENT, data[start : end + 1], content_type, headers)

    def do_POST(self) -> None:
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or int(length) > MAX_BODY:
            self._error(HTTPStatus.BAD_REQUEST, "bad Content-Length")
            return
        # Read the body even if the request is refused below: closing a socket with unread
        # data resets the connection on Windows, and the client may never see the answer.
        body = self.rfile.read(int(length))
        if not self._is_local():
            return
        if self.path != "/api/save":
            self._error(HTTPStatus.NOT_FOUND, "not found")
            return
        if self.headers.get_content_type() != "application/json":
            self._error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "send JSON")
            return
        try:
            req = SaveRequest.model_validate_json(body)
        except ValidationError:
            self._error(HTTPStatus.BAD_REQUEST, "bad save request")
            return
        try:
            saved = self.server.store.save(
                req.id,
                req.text,
                base_text=req.base_text,
                entities=req.entities,
                base_entities=req.base_entities,
                drop_entities=req.drop_entities,
                language_mix=req.language_mix,
                base_language_mix=req.base_language_mix,
                audio_quality=req.audio_quality,
                base_audio_quality=req.base_audio_quality,
            )
        except KeyError:
            self._error(HTTPStatus.NOT_FOUND, "this clip is no longer in the gold set")
        except StaleTextError as e:
            self._error(HTTPStatus.CONFLICT, str(e))
        except LostEntitiesError as e:
            self._error(HTTPStatus.UNPROCESSABLE_ENTITY, str(e), lost_entities=e.entities)
        except ValueError as e:
            self._error(HTTPStatus.UNPROCESSABLE_ENTITY, str(e))
        except OSError as e:
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"could not write the file: {e}")
        else:
            self._json(HTTPStatus.OK, {"clip": self.server.clip(saved)})


def make_server(
    store: GoldStore,
    port: int = 8765,
    *,
    system: str | None = None,
    hypotheses: dict[str, str] | None = None,
) -> GoldServer:
    """A server bound to 127.0.0.1, ready for serve_forever(). Port 0 picks a free one."""
    try:
        return GoldServer(store, port, system, hypotheses or {})
    except OSError as e:
        raise OSError(f"cannot listen on {HOST}:{port} ({e.strerror}); try another --port") from e
