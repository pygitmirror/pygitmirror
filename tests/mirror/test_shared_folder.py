"""Two processes which share the folder of the local mirrors."""

import subprocess
import sys
from pathlib import Path

import pytest

from pygitmirror import Git, LocalMirror, MirrorInUseError, Operation
from pygitmirror.git import MirrorLock
from tests.helpers import refs
from tests.holder import held_elsewhere
from tests.mirror.conftest import World


def _mirror(world: World) -> Path:
    return world.workdir / "org" / "repo.git"


@pytest.mark.parametrize("dry_run", [False, True])
def test_an_operation_fails_while_another_process_uses_the_mirror(
    world: World, dry_run: bool
) -> None:
    mirror = world.to_plain()
    with held_elsewhere(world.workdir, _mirror(world)):
        (result,) = mirror.run(Operation.SYNC, ["org/repo"], dry_run=dry_run)
        assert isinstance(result.error, MirrorInUseError)
        assert result.advice is not None and "Wait until it is finished" in result.advice
        assert refs(world.plain_repo) == {} and not _mirror(world).exists()
    assert mirror.sync("org/repo").error is None
    assert refs(world.plain_repo) == refs(world.shop.bare)


def test_nothing_to_change_needs_no_lock(world: World) -> None:
    mirror = world.to_plain()
    mirror.sync("org/repo")
    with held_elsewhere(world.workdir, _mirror(world)):
        assert mirror.sync("org/repo").error is None


def test_the_lock_is_held_until_the_last_push(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.to_plain().sync("org/repo")
    world.shop.commit("second")
    refused = []

    def watched(self: LocalMirror, *_: object, **__: object) -> None:
        with pytest.raises(MirrorInUseError):
            with MirrorLock(world.workdir, self.path):
                pass
        refused.append(self.path)

    monkeypatch.setattr(LocalMirror, "push", watched)
    world.to_plain().sync("org/repo")
    assert refused == [_mirror(world)]


def test_a_mirror_in_use_is_not_forgotten(world: World) -> None:
    mirror = world.to_plain()
    mirror.clone("org/repo")
    with held_elsewhere(world.workdir, _mirror(world)):
        with pytest.raises(MirrorInUseError):
            mirror.forget("org/repo")
        assert LocalMirror(_mirror(world), Git()).refs() == refs(world.shop.bare)
    mirror.forget("org/repo")
    assert not _mirror(world).exists()


def test_the_command_reports_a_mirror_which_this_process_uses(world: World) -> None:
    assert world.plain_repo
    command = [
        sys.executable, "-m", "pygitmirror", "clone", "--org", "org", "--repo", "repo",
        "--source-url", world.source.url, "--destination-url", world.plain.url,
        "--sync-path", str(world.workdir),
    ]  # fmt: skip
    with MirrorLock(world.workdir, _mirror(world)):
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        assert result.returncode == 1, result.stderr
        assert "in use by another operation" in result.stdout + result.stderr
    subprocess.run(command, check=True, capture_output=True)
    assert refs(world.plain_repo) == refs(world.shop.bare)
