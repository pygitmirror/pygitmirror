"""Gogs."""

from typing import ClassVar, NoReturn

from pygitmirror._compat import override
from pygitmirror.errors import UnsupportedError
from pygitmirror.hosts.github_style_host import GitHubStyleHost
from pygitmirror.hosts.repository_info import RepositoryInfo
from pygitmirror.repository_ref import RepositoryRef


class GogsHost(GitHubStyleHost):
    """A Gogs server.

    There is no public server to default to: the URL is required. A token
    of Gogs has no scopes; it may do what its user may do.

    The API reads, creates and lists repositories, but cannot change one:
    neither its default branch nor whether it is read-only.
    """

    provider: ClassVar[str] = "gogs"
    can_archive: ClassVar[bool] = False
    can_set_default_branch: ClassVar[bool] = False
    _size_unit: ClassVar[int] = 1

    def _unsupported(self, action: str) -> NoReturn:
        raise UnsupportedError(f"the API of Gogs cannot {action}; do it on the page of {self.url}")

    @override
    def _api_url(self) -> str:
        return f"{self.url}/api/v1"

    @override
    def _api_headers(self) -> dict[str, str]:
        return {"Authorization": f"token {self._token}"} if self._token else {}

    @override
    def _own_repositories(self) -> tuple[str, dict[str, str | int]]:
        return "/user/repos", {}

    @override
    def create_repository(
        self, repository: RepositoryRef, *, description: str = "", private: bool = True
    ) -> RepositoryInfo:
        body = {"name": repository.name, "description": description, "private": private}
        if self._is_account(repository.owner):
            return self._info(self._api.request("POST", "/user/repos", body=body).body)
        # Creating for an owner which does not exist is answered with a
        # failure of the server; asking for the owner says what is wrong.
        self._api.request("GET", f"/users/{repository.owner}")
        path = f"/org/{repository.owner}/repos"
        return self._info(self._api.request("POST", path, body=body).body)

    @override
    def list_repositories(self, owner: str) -> list[RepositoryInfo]:
        # Organizations are users here. The list has no pages, and for the
        # account itself it has the repositories shared with it as well.
        items = [self._info(item) for item in self._api.paginate(f"/users/{owner}/repos")]
        return [item for item in items if item.ref.owner.lower() == owner.lower()]

    @override
    def set_default_branch(self, repository: RepositoryRef, branch: str) -> None:
        self._unsupported("change the default branch")

    @override
    def archive_repository(self, repository: RepositoryRef) -> None:
        self._unsupported("archive a repository")
