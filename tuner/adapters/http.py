"""Minimal HTTP for hosted adapters, using only the standard library.

Adapters take a `Transport` so tests can replace the network with recorded fixtures.
"""

import json
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from tuner.adapters.base import AdapterError


@dataclass(frozen=True)
class Request:
    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body.decode("utf-8"))


Transport = Callable[[Request], Response]


def urllib_transport(request: Request, timeout: float = 60.0) -> Response:
    req = urllib.request.Request(
        request.url, data=request.body, headers=dict(request.headers), method=request.method
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return Response(resp.status, resp.read())
    except urllib.error.HTTPError as e:
        return Response(e.code, e.read())


def check(response: Response, vendor: str) -> Any:
    """Parsed JSON body, or AdapterError with the vendor's message on a non-2xx status."""
    if not 200 <= response.status < 300:
        detail = response.body[:300].decode("utf-8", "replace")
        raise AdapterError(f"{vendor}: HTTP {response.status}: {detail}")
    try:
        return response.json()
    except (ValueError, UnicodeDecodeError) as e:
        raise AdapterError(f"{vendor}: response is not JSON") from e


def multipart(
    fields: Mapping[str, str], files: Mapping[str, tuple[str, bytes, str]]
) -> tuple[bytes, str]:
    """Encode form fields and files as multipart/form-data. Returns (body, content type)."""
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for name, value in fields.items():
        head = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
        parts.append(f"{head}{value}\r\n".encode())
    for name, (filename, data, content_type) in files.items():
        head = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; '
            f'filename="{filename}"\r\nContent-Type: {content_type}\r\n\r\n'
        )
        parts.append(head.encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
