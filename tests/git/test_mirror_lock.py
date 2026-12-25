import sys
import time
from pathlib import Path

import pytest

from pygitmirror import ConfigError, MirrorInUseError
from pygitmirror.git import MirrorLock
from tests.holder import held_elsewhere


def _take_soon(lock: MirrorLock) -> None:
    """Take a lock whose process was killed, which Windows frees a moment later."""
    deadline = time.monotonic() + (10 if sys.platform == "win32" else 0)
    while True:
        try:
            with lock:
                return
        except MirrorInUseError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.1)


def test_another_process_is_refused_until_the_first_one_ends(tmp_path: Path) -> None:
    mirror = tmp_path / "org" / "repo.git"
    with held_elsewhere(tmp_path, mirror) as process:
        with pytest.raises(MirrorInUseError, match=r"repo\.git is in use"):
            with MirrorLock(tmp_path, mirror):
                pass
        # Another repository is not affected.
        with MirrorLock(tmp_path, tmp_path / "org" / "other.git"):
            pass
        # A process which is killed cannot release anything itself.
        process.kill()
        process.wait()
        _take_soon(MirrorLock(tmp_path, mirror))


def test_the_lock_holds_within_a_process_and_can_be_taken_again(tmp_path: Path) -> None:
    lock = MirrorLock(tmp_path, tmp_path / "org" / "repo.git")
    for _ in range(2):
        with lock, pytest.raises(MirrorInUseError):
            with MirrorLock(tmp_path, tmp_path / "org" / "repo.git"):
                pass
    # The mirror is not created by locking it.
    assert not (tmp_path / "org").exists()


def test_a_folder_which_cannot_be_written(tmp_path: Path) -> None:
    (tmp_path / ".locks").write_text("a file is in the way")
    with pytest.raises(ConfigError, match="cannot lock"):
        with MirrorLock(tmp_path, tmp_path / "org" / "repo.git"):
            pass
