"""A destination whose API cannot change the default branch."""

import pytest

from pygitmirror import Mirror, Operation
from tests.helpers import FolderHost, git, refs
from tests.mirror.conftest import World


@pytest.fixture
def mirror(world: World) -> Mirror:
    host = FolderHost(str(world.root / "api"), can_set_default_branch=False)
    return Mirror(world.source, host, workdir=world.workdir)


def test_the_result_says_which_branch_to_set(world: World, mirror: Mirror) -> None:
    preview = mirror.clone("org/repo", dry_run=True)
    assert "may have to be set to main by hand" in preview.summary()
    result = mirror.clone("org/repo")
    assert result.default_branch_to_set == "main" == result.to_dict()["default_branch_to_set"]
    assert "repository created" in result.summary()
    assert "has to be set to main by hand" in result.summary()
    assert git("symbolic-ref", "--short", "HEAD", cwd=world.api_repo) == "trunk"
    # It is said until it is done; a clone leaves an existing repository alone.
    assert mirror.clone("org/repo").default_branch_to_set is None
    again = mirror.sync("org/repo")
    assert not again.changed and "has to be set" in again.summary()
    git("symbolic-ref", "HEAD", "refs/heads/main", cwd=world.api_repo)
    assert mirror.sync("org/repo").summary().endswith("up to date")


def test_a_rename_is_explained_and_can_be_finished(world: World, mirror: Mirror) -> None:
    mirror.sync("org/repo")
    git("symbolic-ref", "HEAD", "refs/heads/main", cwd=world.api_repo)
    git("config", "receive.denyDeleteCurrent", "true", cwd=world.api_repo)
    git("branch", "-q", "-m", "main", "stable", cwd=world.shop.work)
    git("update-ref", "-d", "refs/heads/main", cwd=world.shop.bare)
    git("symbolic-ref", "HEAD", "refs/heads/stable", cwd=world.shop.bare)
    world.shop.publish()
    (failed,) = mirror.run(Operation.SYNC, ["org/repo"])
    assert failed.advice is not None and "does not delete its default branch" in failed.advice
    assert "refs/heads/stable" in refs(world.api_repo)
    git("symbolic-ref", "HEAD", "refs/heads/stable", cwd=world.api_repo)
    assert mirror.sync("org/repo").default_branch_to_set is None
    assert set(refs(world.api_repo)) == {"refs/heads/stable"}
