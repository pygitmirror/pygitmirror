"""Following git commands while they run, and stopping them."""

import logging
import threading
from collections.abc import Callable

from pygitmirror.errors import StoppedError

_logger = logging.getLogger(__name__)


class Watch:
    """Stops the git commands of an operation, and is told how far they are.

    Give it to a runner with :meth:`~pygitmirror.git.git.Git.watched`. It
    may be used from another thread than the one which runs git.

    :param on_progress: called with what git is doing, such as
        ``Receiving objects``, and with the percentage which is done. The
        calls come from a thread of the runner.
    """

    def __init__(self, on_progress: Callable[[str, int], None] | None = None) -> None:
        self.on_progress = on_progress
        self._stop = threading.Event()

    def stop(self) -> None:
        """End the running command, and refuse those which would follow."""
        self._stop.set()

    @property
    def stopped(self) -> bool:
        """Whether :meth:`stop` was called."""
        return self._stop.is_set()

    def sleep(self, seconds: float) -> None:
        """Wait, but no longer than until :meth:`stop` is called.

        It is for a :class:`~pygitmirror.hosts.RateLimitPolicy`, so that
        stopping ends its waits too.

        :param seconds: how long to wait
        :raises StoppedError: if the watch was stopped
        """
        if self._stop.wait(seconds):
            raise StoppedError

    def report(self, phase: str, percent: int) -> None:
        """Pass progress on to the callback, if there is one.

        :param phase: what git is doing, in its words
        :param percent: how much of it is done, from 0 to 100
        """
        if self.on_progress is not None:
            try:
                self.on_progress(phase, percent)
            except Exception:  # noqa: BLE001 - git would wait for its output to be read
                _logger.exception("the callback for the progress failed")
