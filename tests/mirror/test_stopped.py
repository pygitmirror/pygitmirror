import threading
import time
from pathlib import Path

import pytest

from pygitmirror import Git, Mirror, RepositoryInfo, RepositoryRef, StoppedError, Watch, make_host
from pygitmirror.hosts import ApiResponse, RateLimitPolicy
from tests.helpers import FolderHost, Workshop, refs

REPO = RepositoryRef("org", "repo")


class _StopsWhenRead(FolderHost):
    """A host during whose answer the user presses Stop."""

    watch: Watch

    def get_repository(self, repository: RepositoryRef) -> RepositoryInfo | None:
        self.watch.stop()
        return super().get_repository(repository)


def _mirror(tmp_path: Path, watch: Watch) -> tuple[Mirror, FolderHost, _StopsWhenRead]:
    source = FolderHost(str(tmp_path / "source"))
    destination = _StopsWhenRead(str(tmp_path / "destination"))
    destination.watch = watch
    Workshop(tmp_path / "work", tmp_path / "source" / "org" / "repo.git")
    return Mirror(source, destination, git=Git().watched(watch)), source, destination


def test_nothing_is_created_after_stop(tmp_path: Path) -> None:
    mirror, _, destination = _mirror(tmp_path, Watch())
    with pytest.raises(StoppedError):
        mirror.clone(REPO)
    assert not destination.created


def test_nothing_is_archived_after_stop(tmp_path: Path) -> None:
    watch = Watch()
    mirror, source, destination = _mirror(tmp_path, watch)
    Mirror(source, FolderHost(destination.url)).clone(REPO)
    assert refs(tmp_path / "destination" / "org" / "repo.git")
    with pytest.raises(StoppedError):
        mirror.migrate(REPO, archive_source=True)
    assert not source.archived


def test_stop_ends_the_wait_for_a_rate_limit() -> None:
    sent: list[str] = []

    def limited(method: str, *_: object) -> ApiResponse:
        sent.append(method)
        return ApiResponse(429, {"retry-after": "60"}, None)

    watch = Watch()
    host = make_host("gitea", url="https://git.example.com", token="t", transport=limited)
    host.limit_waits(RateLimitPolicy(sleep=watch.sleep))
    threading.Timer(0.3, watch.stop).start()
    begin = time.monotonic()
    with pytest.raises(StoppedError):
        host.archive_repository(REPO)
    assert time.monotonic() - begin < 20 and len(sent) == 1
