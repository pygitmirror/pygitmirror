from typing import Any

import pytest

from pygitmirror import ApiError, RepositoryInfo, RepositoryRef, UnsupportedError, make_host
from tests.helpers import FakeTransport

API = "https://gogs.example.com/api/v1"
REPO = RepositoryRef("acme", "api")


def _data(path: str) -> dict[str, Any]:
    """Return a repository as Gogs describes it, without a field for archived."""
    return {"full_name": path, "description": "d", "private": True, "default_branch": "master"}


def _host(answers: dict[tuple[str, str], Any]) -> Any:
    transport = FakeTransport({("GET", f"{API}/user"): {"login": "me"}, **answers})
    return make_host("gogs", url="https://gogs.example.com", token="t", transport=transport)


def test_get() -> None:
    host = _host({("GET", f"{API}/repos/acme/api"): _data("acme/api")})
    assert host.get_repository(REPO) == RepositoryInfo(REPO, "d", True, "master", False)
    sized = _host({("GET", f"{API}/repos/acme/api"): {**_data("acme/api"), "size": 3000}})
    assert sized.get_repository(REPO).size == 3000  # bytes, unlike Gitea
    assert host.get_repository(RepositoryRef("acme", "other")) is None
    assert host._transport.headers["Authorization"] == "token t"


def test_create_in_an_organization_and_for_the_account() -> None:
    host = _host(
        {
            ("GET", f"{API}/users/acme"): {"login": "acme"},
            ("POST", f"{API}/org/acme/repos"): _data("acme/api"),
            ("POST", f"{API}/user/repos"): _data("me/api"),
        }
    )
    assert host.create_repository(REPO, description="d").ref == REPO
    body = {"name": "api", "description": "d", "private": True}
    assert host._transport.requests[-1] == ("POST", f"{API}/org/acme/repos", body)
    assert host.create_repository(RepositoryRef("Me", "api")).ref.owner == "me"


def test_creating_for_a_missing_owner_names_the_owner() -> None:
    host = _host({})
    with pytest.raises(ApiError, match="users/acme") as caught:
        host.create_repository(REPO)
    assert caught.value.status == 404


def test_the_list_has_the_repositories_of_the_owner_only() -> None:
    items = [_data("me/notes"), _data("acme/api")]
    host = _host({("GET", f"{API}/users/me/repos"): items})
    assert [info.ref.path for info in host.list_repositories("me")] == ["me/notes"]


def test_what_the_api_lacks_is_refused() -> None:
    host = _host({})
    assert not host.can_archive and not host.can_set_default_branch
    with pytest.raises(UnsupportedError, match="default branch"):
        host.set_default_branch(REPO, "main")
    with pytest.raises(UnsupportedError, match="archive"):
        host.archive_repository(REPO)
