"""Minimal HTTP for hosted adapters, using only the standard library.

Adapters take a `Transport` so tests can replace the network with recorded fixtures.
"""

import http.client
import json
import logging
import math
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from tuner.adapters.base import AdapterError, OutOfCreditsError

logger = logging.getLogger(__name__)

RETRY_STATUSES = frozenset({429, 503})
BASE_DELAY_S = 1.0
MAX_DELAY_S = 60.0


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
    headers: Mapping[str, str] = field(default_factory=dict)  # lower-case names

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
        return Response(e.code, e.read(), {k.lower(): v for k, v in e.headers.items()})


def _retry_delay(response: Response | None, attempt: int) -> float:
    """Retry-After in seconds when the vendor sends one, else 1, 2, 4... Capped."""
    delay = BASE_DELAY_S * 2 ** (attempt - 1)
    if response is not None:
        try:
            asked = float(response.headers.get("retry-after", ""))
        except ValueError:  # absent, or an HTTP date
            asked = math.nan
        if math.isfinite(asked) and asked >= 0:
            delay = asked
    return min(delay, MAX_DELAY_S)


class RetryingTransport:
    """Retry rate limits (429), 503 and network errors, at most `max_attempts` tries in all.

    The last response is returned as it is, so `check` reports it. Any other status is never
    retried. `overhead_s` is the time the last call spent before its final attempt began.
    """

    def __init__(
        self,
        inner: Transport,
        max_attempts: int = 1,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self.inner = inner
        self.max_attempts = max_attempts
        self.overhead_s = 0.0
        self._sleep = sleep
        self._clock = clock

    def __call__(self, request: Request) -> Response:
        start = self._clock()
        attempt = 1
        while True:
            self.overhead_s = self._clock() - start
            response: Response | None = None
            try:
                response = self.inner(request)
            except (OSError, http.client.HTTPException) as e:
                problem = type(e).__name__
                if attempt >= self.max_attempts:
                    raise AdapterError(
                        f"network error after {attempt} attempt(s): {problem}"
                    ) from e
            else:
                if response.status not in RETRY_STATUSES or attempt >= self.max_attempts:
                    return response
                problem = f"HTTP {response.status}"
            delay = _retry_delay(response, attempt)
            attempt += 1
            logger.warning(
                "%s; retrying in %.1f s (attempt %d/%d)",
                problem,
                delay,
                attempt,
                self.max_attempts,
            )
            self._sleep(delay)


def check(response: Response, vendor: str) -> Any:
    """Parsed JSON body, or AdapterError with the vendor's message on a non-2xx status."""
    if not 200 <= response.status < 300:
        detail = response.body[:300].decode("utf-8", "replace")
        error = OutOfCreditsError if response.status == 402 else AdapterError
        raise error(f"{vendor}: HTTP {response.status}: {detail}")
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
