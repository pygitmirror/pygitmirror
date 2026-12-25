"""Waiting when a host limits how many requests it takes."""

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from pygitmirror.hosts.api_response import ApiResponse

_logger = logging.getLogger(__name__)

#: The prefixes of the headers which count the requests: GitHub's, GitLab's.
_PREFIXES = ("x-ratelimit-", "ratelimit-")

#: More seconds than any date has.
_LATEST = 10**12


def _number(text: str | None) -> int | None:
    """Read a whole number from a header, or ``None`` when it is not one."""
    try:
        # Bounded, since a server can send any number of digits.
        return min(int(text or ""), _LATEST)
    except ValueError:
        return None


class RateLimitPolicy:
    """Send a request again when the host refused it because of a limit.

    A host which limits requests answers 429, and GitHub also 403. Such a
    request was refused before it did anything, so it is safe to repeat
    whatever its method is. No other failure is repeated: after a server
    error or a timeout nobody knows whether the request was carried out, and
    a 403 without a sign of a limit is a missing permission.

    The host says how long to wait. When it does not, the first wait is a
    minute, and each one after it is twice as long. When the wait would be
    longer than allowed, the refusal is returned at once.

    :param tries: how often a request is sent at most
    :param max_wait: the number of seconds to wait at most for one request,
        over all its tries
    :param fallback_wait: the number of seconds of the first wait when the
        host does not say how long
    :param sleep: the function which waits
    :param clock: the function which tells the time, in seconds since 1970
    """

    def __init__(
        self,
        *,
        tries: int = 4,
        max_wait: float = 300.0,
        fallback_wait: float = 60.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._tries = tries
        self._max_wait = max_wait
        self._fallback_wait = fallback_wait
        self._sleep = sleep
        self._clock = clock

    def run(self, name: str, send: Callable[[], ApiResponse]) -> ApiResponse:
        """Send a request, and again after a wait while the host limits it.

        :param name: the method and the URL, for the log
        :param send: the function which sends the request
        :returns: the first response which is not a refusal because of a
            limit, or the last refusal
        """
        left = self._max_wait
        fallback = self._fallback_wait
        for attempt in range(1, self._tries + 1):
            response = send()
            if attempt == self._tries or not self.is_limit(response):
                break
            wait = self._stated_wait(response)
            if wait is None:
                wait, fallback = fallback, fallback * 2
            wait = max(wait, 1.0)
            if wait > left:
                break
            left -= wait
            _logger.warning(
                "%s answered %d: the server limits requests; waiting %.0f seconds "
                "before try %d of %d",
                name,
                response.status,
                wait,
                attempt + 1,
                self._tries,
            )
            self._sleep(wait)
        return response

    def is_limit(self, response: ApiResponse) -> bool:
        """Tell whether a host refused a request because of a limit.

        :param response: the response of the host
        :returns: whether it is a 429, or a 403 with a sign of a limit
        """
        if response.status == 429:
            return True
        return response.status == 403 and (
            "retry-after" in response.headers
            or self._remaining(response) == 0
            or "rate limit" in response.message.lower()
        )

    def describe(self, response: ApiResponse) -> str:
        """Say that a limit was reached, and when it ends if the host told.

        :param response: the response of the host
        :returns: words to add to an error message; empty when the response
            is not about a limit
        """
        if not self.is_limit(response):
            return ""
        wait = self._stated_wait(response)
        if wait is not None:
            try:
                end = datetime.fromtimestamp(self._clock() + wait, UTC)
            except (ValueError, OverflowError, OSError):
                pass
            else:
                return f" (the rate limit ends at {end:%Y-%m-%d %H:%M:%S} UTC)"
        return " (a rate limit of the server)"

    @staticmethod
    def _remaining(response: ApiResponse) -> int | None:
        """Return how many requests are left, if the host tells."""
        values = (_number(response.headers.get(f"{prefix}remaining")) for prefix in _PREFIXES)
        return next((value for value in values if value is not None), None)

    def _stated_wait(self, response: ApiResponse) -> float | None:
        """Return the seconds until the limit ends, if the host tells."""
        after = response.headers.get("retry-after", "")
        seconds = _number(after)
        if seconds is not None:
            return max(seconds, 0)
        try:
            date = parsedate_to_datetime(after)
        except ValueError:
            pass
        else:
            # A date without a zone is in UTC, as HTTP dates are.
            date = date if date.tzinfo else date.replace(tzinfo=UTC)
            return max(date.timestamp() - self._clock(), 0)
        if self._remaining(response) not in (0, None):
            # Another limit than the one which the headers count.
            return None
        for prefix in _PREFIXES:
            reset = _number(response.headers.get(f"{prefix}reset"))
            if reset is not None and reset > self._clock():
                return reset - self._clock()
        return None
