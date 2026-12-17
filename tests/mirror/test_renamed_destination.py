"""A host which answers for a renamed repository under its old name."""

import pytest

from pygitmirror import ConfigError, Mirror, RepositoryInfo, RepositoryRef
from tests.helpers import FolderHost, git, refs
from tests.mirror.conftest import World


class RenamingHost(FolderHost):
    """A host which knows every repository under another name."""

    known_as = RepositoryRef("org", "renamed")

    def get_repository(self, repository: RepositoryRef) -> RepositoryInfo | None:
        info = super().get_repository(repository)
        return None if info is None else RepositoryInfo(self.known_as, private=False)


@pytest.fixture
def host(world: World) -> RenamingHost:
    world.api_repo.mkdir(parents=True)
    git("init", "-q", "--bare", "-b", "main", cwd=world.api_repo)
    return RenamingHost(str(world.root / "api"))


@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("operation", ["clone", "sync", "migrate"])
def test_nothing_is_written(
    world: World, host: RenamingHost, operation: str, dry_run: bool
) -> None:
    mirror = Mirror(world.source, host, workdir=world.workdir)
    with pytest.raises(ConfigError, match="org/repo at .* was renamed to org/renamed"):
        getattr(mirror, operation)("org/repo", dry_run=dry_run)
    assert refs(world.api_repo) == {}


def test_another_case_is_the_same_name(world: World, host: RenamingHost) -> None:
    host.known_as = RepositoryRef("Org", "Repo")
    assert Mirror(world.source, host, workdir=world.workdir).sync("org/repo").changed
