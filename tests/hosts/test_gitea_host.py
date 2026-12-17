from collections.abc import Mapping

import pytest

from pygitmirror import ApiError, RepositoryRef, make_host
from pygitmirror.hosts import ApiResponse, gitea_host

REPO = RepositoryRef("owner", "name")


class BusyServer:
    """Answer as a server which takes a while to notice the first push."""

    def __init__(self, empty_answers: int) -> None:
        self.empty_answers = empty_answers
        self.methods: list[str] = []

    def __call__(
        self, method: str, url: str, headers: Mapping[str, str], data: bytes | None, timeout: float
    ) -> ApiResponse:
        self.methods.append(method)
        empty = self.methods.count("GET") <= self.empty_answers
        return ApiResponse(200, {}, {"full_name": "owner/name", "empty": empty})


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gitea_host, "_INTERVAL", 0.0)


def test_the_default_branch_waits_for_the_first_push() -> None:
    server = BusyServer(empty_answers=2)
    host = make_host("gitea", url="https://git.example.com", transport=server)
    host.set_default_branch(REPO, "dev")
    assert server.methods == ["GET", "GET", "GET", "PATCH"]


def test_a_server_which_never_notices_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gitea_host, "_PATIENCE", 0.0)
    server = BusyServer(empty_answers=1000)
    host = make_host("gitea", url="https://git.example.com", transport=server)
    with pytest.raises(ApiError, match="default branch was not set"):
        host.set_default_branch(REPO, "dev")
    assert "PATCH" not in server.methods
