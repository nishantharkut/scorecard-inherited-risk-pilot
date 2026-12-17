from email.utils import formatdate
from io import BytesIO
from types import SimpleNamespace
from typing import ClassVar
from unittest.mock import Mock, call
from urllib.error import HTTPError

import pytest

from bear_pilot import http
from bear_pilot.scorecard import BASE, scorecard

REPO = "github.com/a/b"
NOW = 1_800_000_000


class JsonResponse(BytesIO):
    status = 200
    headers: ClassVar = {"X-Response": "ok"}


@pytest.fixture
def http_mocks(monkeypatch):
    opener, sleeper = Mock(), Mock()
    monkeypatch.setattr(http, "urlopen", opener)
    monkeypatch.setattr(http, "sleep", sleeper)
    monkeypatch.setattr(http, "time", SimpleNamespace(time=lambda: NOW))
    return opener, sleeper


@pytest.mark.parametrize(
    ("status", "headers", "options", "delay"),
    [
        (429, {"retry-after": "7"}, {}, 7),
        (503, {"Retry-After": formatdate(NOW + 35, usegmt=True)}, {}, 35),
        (503, {"Retry-After": formatdate(NOW - 10, usegmt=True)}, {}, 0),
        (503, {"Retry-After": "invalid"}, {}, 1),
        (429, {"Retry-After": "400"}, {}, 120),
        (429, {"Retry-After": "400"}, {"max_retry_delay": 20}, 20),
    ],
)
def test_retry_after(status, headers, options, delay, http_mocks):
    opener, sleeper = http_mocks
    url = BASE + REPO
    opener.side_effect = [
        HTTPError(url, status, "", headers, None),
        HTTPError(url, status, "", headers, None),
    ]
    response = http.fetch_response(url, retries=2, **options)
    assert response == http.Response(status, None, headers)
    sleeper.assert_called_once_with(delay)


def test_github_rate_limit_is_a_lookup_error(http_mocks):
    opener, sleeper = http_mocks
    url = BASE + REPO
    github_url = "https://api.github.com/repos/a/b"
    headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(NOW + 42)}
    opener.side_effect = [
        HTTPError(url, 404, "", {}, None),
        HTTPError(url + "/", 404, "", {}, None),
        *(HTTPError(github_url, 403, "", headers, None) for _ in range(3)),
    ]
    result = scorecard(http.fetch_json, REPO)
    assert (result.status, result.score) == ("error", None)
    assert sleeper.call_args_list == [call(42), call(42)]


def test_success_after_retry_returns_json_and_headers(http_mocks):
    opener, sleeper = http_mocks
    url = BASE + REPO
    opener.side_effect = [
        HTTPError(url, 503, "", {"Retry-After": "4"}, None),
        JsonResponse(b'{"score": 6}'),
    ]
    response = http.fetch_response(url)
    assert response == http.Response(200, {"score": 6}, {"X-Response": "ok"})
    sleeper.assert_called_once_with(4)


def test_malformed_json_remains_a_lookup_error(http_mocks):
    opener, sleeper = http_mocks
    opener.side_effect = [JsonResponse(b"{") for _ in range(3)]
    assert scorecard(http.fetch_json, REPO).status == "error"
    assert sleeper.call_args_list == [call(1), call(2)]
