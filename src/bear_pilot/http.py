import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from time import sleep
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

Fetch = Callable[..., tuple[int, Any]]
USER_AGENT = "scorecard-inherited-risk-pilot"


@dataclass(frozen=True)
class Response:
    status: int
    data: Any
    headers: dict[str, str]


def _retry_delay(response: Response, fallback: int) -> float:
    headers = {name.lower(): value for name, value in response.headers.items()}
    if response.status in (429, 503) and "retry-after" in headers:
        value = headers["retry-after"]
        try:
            return int(value)
        except ValueError:
            try:
                date = parsedate_to_datetime(value)
                if date.tzinfo is None:
                    date = date.replace(tzinfo=UTC)
                return date.timestamp() - time.time()
            except (ValueError, OverflowError):
                return fallback
    if response.status == 403 and headers.get("x-ratelimit-remaining") == "0":
        try:
            return int(headers["x-ratelimit-reset"]) - time.time()
        except (KeyError, ValueError, OverflowError):
            return fallback
    return fallback


def fetch_response(
    url: str,
    body: dict[str, Any] | None = None,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    retries: int = 3,
    max_retry_delay: float = 120,
) -> Response:
    """Return the HTTP status, decoded JSON and response headers."""
    request = Request(
        url,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/json",
            **(headers or {}),
        },
    )
    result = Response(0, None, {})
    for attempt in range(retries):
        response_headers = {}
        try:
            with urlopen(request, timeout=timeout) as response:
                response_headers = dict(response.headers.items())
                return Response(response.status, json.load(response), response_headers)
        except HTTPError as error:
            result = Response(error.code, None, dict(error.headers or {}))
            error.close()
            if result.status == 404:
                break
        except (OSError, HTTPException, ValueError):
            result = Response(0, None, response_headers)
        if attempt + 1 < retries:
            delay = _retry_delay(result, 1 + attempt)
            sleep(max(0, min(max_retry_delay, delay)))
    return result


def fetch_json(
    url: str,
    body: dict[str, Any] | None = None,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    retries: int = 3,
    max_retry_delay: float = 120,
) -> tuple[int, Any]:
    """Return the HTTP status and decoded JSON, or status 0 on transport or decode failure."""
    response = fetch_response(
        url,
        body,
        headers=headers,
        timeout=timeout,
        retries=retries,
        max_retry_delay=max_retry_delay,
    )
    return response.status, response.data
