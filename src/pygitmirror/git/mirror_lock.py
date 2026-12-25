"""Keeping two processes from using one local mirror at the same time."""

import errno
import os
import sys
from pathlib import Path
from types import TracebackType

from pygitmirror.errors import ConfigError, MirrorInUseError

#: The folder of the lock files in a work folder.
LOCKS = ".locks"

# What the system answers when another one holds the lock.
_HELD = {errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK}

if sys.platform == "win32":
    import msvcrt

    def _acquire(descriptor: int) -> None:
        """Lock the first byte of a file, or fail at once."""
        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)

    def _release(descriptor: int) -> None:
        """Unlock the first byte of a file."""
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _acquire(descriptor: int) -> None:
        """Lock a file, or fail at once."""
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _release(descriptor: int) -> None:
        """Unlock a file."""
        fcntl.flock(descriptor, fcntl.LOCK_UN)


class MirrorLock:
    """The exclusive use of one local mirror, as a context manager.

    The operating system holds the lock on an open file and releases it when
    the process ends, however it ends: a lock is never left behind. Windows
    may take a moment to release that of a killed process. It also keeps two
    threads of one process apart.

    The lock files are in a folder of their own in the work folder, outside
    the mirrors, and stay there: a file which is deleted while another
    process opens it would be locked by both.

    :param workdir: the folder of the local mirrors
    :param mirror: the folder of the mirror, below ``workdir``
    """

    def __init__(self, workdir: Path, mirror: Path) -> None:
        self._mirror = mirror
        relative = mirror.relative_to(workdir)
        self._path = workdir / LOCKS / relative.with_name(f"{relative.name}.lock")
        self._descriptor: int | None = None

    def __enter__(self) -> None:
        """Take the lock without waiting for it.

        :raises MirrorInUseError: if another operation has it
        :raises ConfigError: if the folder does not allow a lock
        """
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            descriptor = os.open(self._path, os.O_RDWR | os.O_CREAT, 0o600)
        except OSError as error:
            raise ConfigError(f"cannot lock {self._mirror}: {error}") from error
        try:
            _acquire(descriptor)
        except OSError as error:
            os.close(descriptor)
            if error.errno in _HELD:
                raise MirrorInUseError(
                    f"the local mirror {self._mirror} is in use by another operation"
                ) from error
            raise ConfigError(f"cannot lock {self._mirror}: {error}") from error
        self._descriptor = descriptor

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Release the lock."""
        descriptor, self._descriptor = self._descriptor, None
        if descriptor is not None:
            try:
                _release(descriptor)
            finally:
                os.close(descriptor)
