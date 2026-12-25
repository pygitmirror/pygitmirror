"""What happens when the source changes between its listing and the fetch."""

import pytest

from pygitmirror import EmptySourceError, VerificationError
from pygitmirror.git import LocalMirror
from tests.helpers import git, refs
from tests.mirror.conftest import World


@pytest.mark.parametrize("lost", [["dev"], ["dev", "main"]])
def test_a_sync_deletes_only_what_the_listing_showed(
    world: World, monkeypatch: pytest.MonkeyPatch, lost: list[str]
) -> None:
    world.shop.commit("on dev", branch="dev")
    mirror = world.to_plain()
    mirror.sync("org/repo")
    world.shop.commit("more", branch="extra")
    before = refs(world.plain_repo)
    fetch = LocalMirror.fetch

    def late(self: LocalMirror, *args: object) -> None:
        for name in lost:
            git("update-ref", "-d", f"refs/heads/{name}", cwd=world.shop.bare)
        if len(lost) > 1:
            git("update-ref", "-d", "refs/heads/extra", cwd=world.shop.bare)
        fetch(self, *args)  # type: ignore[arg-type]

    monkeypatch.setattr(LocalMirror, "fetch", late)
    with pytest.raises((EmptySourceError, VerificationError)):
        mirror.sync("org/repo")
    assert refs(world.plain_repo) == before
