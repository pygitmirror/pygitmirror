import logging
from collections.abc import Mapping
from typing import Any

import pytest

from pygitmirror import ApiError
from pygitmirror.hosts import ApiClient, ApiResponse, RateLimitPolicy
from pygitmirror.mirror._advice import advise

BASE = "https://api.example.com"
NOW = 1_800_000_000  # Fri, 15 Jan 2027 08:00:00 GMT
OK = ApiResponse(200, {}, {"id": 7})


class Server:
    """Answer with one response after the other; the last one stays."""

    def __init__(self, *answers: ApiResponse) -> None:
        self.answers = list(answers)
        self.sent = 0
        self.now = float(NOW)
        self.waits: list[float] = []
        limits = RateLimitPolicy(sleep=self.sleep, clock=lambda: self.now)
        self.client = ApiClient(BASE, transport=self.answer, rate_limits=limits)

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds

    def answer(
        self, method: str, url: str, headers: Mapping[str, str], data: bytes | None, timeout: float
    ) -> ApiResponse:
        self.sent += 1
        return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]


@pytest.mark.parametrize(
    ("status", "headers", "body", "wait"),
    [
        (429, {"retry-after": "30"}, "Retry later", 30),
        (429, {"retry-after": "0"}, None, 1),
        (429, {"retry-after": "Fri, 15 Jan 2027 08:00:45 GMT"}, None, 45),
        (429, {"retry-after": "Fri, 15 Jan 2027 07:00:00 GMT"}, None, 1),
        (429, {"retry-after": "soon"}, None, 60),
        (429, {}, None, 60),
        (429, {"ratelimit-remaining": "0", "ratelimit-reset": str(NOW + 20)}, None, 20),
        # Another limit than the one which the headers count.
        (429, {"ratelimit-remaining": "9", "ratelimit-reset": str(NOW + 20)}, None, 60),
        (429, {"ratelimit-reset": str(NOW - 5)}, None, 60),
        (403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(NOW + 90)}, None, 90),
        (403, {"retry-after": "10", "x-ratelimit-remaining": "40"}, None, 10),
        (403, {}, {"message": "You have exceeded a secondary rate limit"}, 60),
    ],
)
def test_a_limited_request_is_sent_again(
    status: int, headers: dict[str, str], body: Any, wait: float
) -> None:
    server = Server(ApiResponse(status, headers, body), OK)
    # It was refused, so even one which creates something can be repeated.
    assert server.client.request("POST", "/repos", body={"name": "x"}).body == {"id": 7}
    assert server.waits == [wait]
    assert server.sent == 2


@pytest.mark.parametrize(
    ("status", "headers"),
    [
        (403, {}),
        (403, {"x-ratelimit-remaining": "4999", "x-ratelimit-reset": str(NOW + 90)}),
        (401, {"retry-after": "1"}),
        (500, {}),
        (503, {"retry-after": "1"}),
    ],
)
def test_other_refusals_are_not_repeated(status: int, headers: dict[str, str]) -> None:
    server = Server(ApiResponse(status, headers, {"message": "Must have admin rights"}))
    with pytest.raises(ApiError, match=f"{status}: Must have admin rights$"):
        server.client.request("POST", "/repos")
    assert server.sent == 1 and server.waits == []


def test_a_timeout_is_not_repeated() -> None:
    sent = []

    def fail(*request: object) -> ApiResponse:
        sent.append(request)
        raise ApiError("timed out")

    with pytest.raises(ApiError, match="timed out"):
        ApiClient(BASE, transport=fail).request("POST", "/repos")
    assert len(sent) == 1


def test_a_long_limit_fails_at_once_and_says_when_it_ends() -> None:
    headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(NOW + 3600)}
    server = Server(ApiResponse(403, headers, {"message": "Slow down"}))
    with pytest.raises(
        ApiError, match="403: Slow down .*ends at 2027-01-15 09:00:00 UTC"
    ) as raised:
        server.client.request("GET", "/x")
    assert raised.value.status == 403
    assert server.sent == 1 and server.waits == []
    # Not the advice about a missing permission.
    assert "Wait a while" in (advise(raised.value) or "")


def test_the_number_of_tries_is_bounded() -> None:
    server = Server(ApiResponse(429, {"retry-after": "5"}))
    with pytest.raises(ApiError, match="429"):
        server.client.request("GET", "/x")
    assert server.sent == 4 and server.waits == [5, 5, 5]


def test_the_whole_wait_is_bounded_and_grows_without_a_stated_time() -> None:
    server = Server(ApiResponse(429))
    with pytest.raises(ApiError, match="a rate limit of the server"):
        server.client.request("GET", "/x")
    assert server.waits == [60, 120]


@pytest.mark.parametrize("header", ["retry-after", "ratelimit-reset"])
def test_a_date_out_of_range_is_not_shown(header: str) -> None:
    server = Server(ApiResponse(429, {header: "9" * 400}))
    with pytest.raises(ApiError, match="a rate limit of the server"):
        server.client.request("GET", "/x")
    assert server.waits == []


def test_a_wait_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    server = Server(ApiResponse(429, {"retry-after": "30"}), OK)
    with caplog.at_level(logging.WARNING, logger="pygitmirror"):
        server.client.request("GET", "/x")
    assert f"GET {BASE}/x answered 429" in caplog.text
    assert "waiting 30 seconds before try 2 of 4" in caplog.text
