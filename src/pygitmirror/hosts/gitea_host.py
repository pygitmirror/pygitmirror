"""Gitea and the servers which share its API."""

import time
from typing import ClassVar

from pygitmirror._compat import override
from pygitmirror.errors import ApiError
from pygitmirror.hosts.github_style_host import GitHubStyleHost
from pygitmirror.repository_ref import RepositoryRef

#: How long to wait for the server to notice the first push, and how often
#: to ask, in seconds.
_PATIENCE = 60.0
_INTERVAL = 0.25


class GiteaHost(GitHubStyleHost):
    """A Gitea server, or one with the same API such as Forgejo.

    There is no public server to default to: the URL is required. The token
    needs the ``repository`` scope with write access, and the
    ``organization`` and ``user`` scopes with read access. Creating a
    repository needs write access to ``organization``, and for one of the
    account itself to ``user`` as well.
    """

    provider: ClassVar[str] = "gitea"
    _page_size: ClassVar[tuple[str, int]] = ("limit", 50)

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
    def set_default_branch(self, repository: RepositoryRef, branch: str) -> None:
        self._wait_for_first_push(repository)
        super().set_default_branch(repository, branch)

    def _wait_for_first_push(self, repository: RepositoryRef) -> None:
        """Wait until the server no longer takes a repository for an empty one.

        The server looks at a push after git has finished. At the first one
        it chooses a default branch itself, and Forgejo replaces the one
        which was set until then.
        """
        deadline = time.monotonic() + _PATIENCE
        while self._api.request("GET", f"/repos/{repository.path}").body.get("empty"):
            if time.monotonic() >= deadline:
                raise ApiError(
                    f"{self.url} still reports {repository} as empty after the push, so its "
                    "default branch was not set; sync it once the server has caught up",
                    status=200,
                )
            time.sleep(_INTERVAL)
