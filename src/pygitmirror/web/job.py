"""An operation on several repositories which runs in the background."""

import logging
import threading
from collections.abc import Iterator, Sequence
from typing import Any

from pygitmirror.git import Watch
from pygitmirror.mirror import MirrorResult
from pygitmirror.repository_ref import RepositoryRef

_logger = logging.getLogger(__name__)


class Job:
    """Runs an operation in a thread and collects its results as they arrive.

    The job is given the results as an iterator, which holds the hosts and
    their tokens. It drops the iterator when it is finished, so that a
    finished job holds no credential.

    :param identifier: the name of the job in the URLs of the API
    :param repositories: the repositories it processes, in order
    :param results: yields the result of each repository
    :param watch: stops the git commands behind the results and is told
        their progress
    """

    def __init__(
        self,
        identifier: str,
        repositories: Sequence[RepositoryRef],
        results: Iterator[MirrorResult],
        watch: Watch | None = None,
    ) -> None:
        self.identifier = identifier
        self._names = [repository.path for repository in repositories]
        self._results: Iterator[MirrorResult] | None = results
        self._done: list[dict[str, Any]] = []
        self._progress: dict[str, Any] | None = None
        self._watch = watch or Watch()
        self._watch.on_progress = self._report
        self._error: str | None = None
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, name=f"job-{identifier}", daemon=True)

    def start(self) -> None:
        """Start the job in its thread."""
        self._thread.start()

    def wait(self, timeout: float | None = None) -> None:
        """Wait until the job is finished.

        :param timeout: the number of seconds to wait at most
        """
        self._thread.join(timeout)

    def stop(self) -> None:
        """End the running git command and skip what has not been started.

        The job finishes soon after: the repositories which it did not
        complete have results which say that they were stopped.
        """
        self._watch.stop()

    def _report(self, phase: str, percent: int) -> None:
        """Remember how far the repository in work is."""
        with self._lock:
            self._progress = {"phase": phase, "percent": percent}

    @property
    def running(self) -> bool:
        """Whether the job has results still to come."""
        with self._lock:
            return self._results is not None

    def _run(self) -> None:
        """Take the results one by one."""
        results = self._results
        try:
            for result in results or ():
                with self._lock:
                    self._done.append(result.to_dict())
                    self._progress = None
        except Exception as error:  # noqa: BLE001 - reported to the page, and logged
            _logger.exception("job %s stopped", self.identifier)
            with self._lock:
                self._error = f"the job stopped: {type(error).__name__}"
        finally:
            with self._lock:
                self._results = None
                self._progress = None

    def to_dict(self) -> dict[str, Any]:
        """Return the state of the job as plain data.

        :returns: its identifier, whether it runs and is being stopped, the
            repositories, the results so far, the progress of the first
            repository without a result and, if the job broke, why
        """
        with self._lock:
            return {
                "id": self.identifier,
                "state": "running" if self._results is not None else "done",
                "stopping": self._results is not None and self._watch.stopped,
                "repositories": list(self._names),
                "results": list(self._done),
                "progress": self._progress,
                "error": self._error,
            }
