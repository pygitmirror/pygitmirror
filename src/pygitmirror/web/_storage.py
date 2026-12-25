"""The disk space of the local mirrors."""

import os
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pygitmirror.errors import MirrorInUseError
from pygitmirror.git import LocalMirror, MirrorLock
from pygitmirror.git._remove import remove_tree


def _mirrors(workdir: Path) -> Iterator[Path]:
    """Yield the folders below a work folder which are local mirrors."""
    # os.walk passes over a folder which another process deletes meanwhile.
    for folder, names, _ in os.walk(workdir):
        for name in [name for name in names if name.endswith(".git")]:
            names.remove(name)
            if LocalMirror.is_mirror(path := Path(folder, name)):
                yield path


def _size(folder: Path) -> int:
    """Return the number of bytes of the files below a folder."""
    size = 0
    for parent, _, names in os.walk(folder):
        for name in names:
            try:
                size += Path(parent, name).stat().st_size
            except OSError:
                continue  # git, run by another process, deleted it meanwhile
    return size


def usage(workdir: Path) -> dict[str, Any]:
    """Measure the local mirrors and the disk they are on.

    :param workdir: the folder of the local mirrors
    :returns: the folder, the number of mirrors, the bytes they use, the
        bytes of each by the path of its repository, and the free and total
        bytes of the disk
    """
    copies = {
        mirror.relative_to(workdir).with_suffix("").as_posix(): _size(mirror)
        for mirror in _mirrors(workdir)
    }
    disk = shutil.disk_usage(workdir if workdir.is_dir() else workdir.parent)
    return {
        "path": str(workdir),
        "mirrors": len(copies),
        "used": sum(copies.values()),
        "copies": copies,
        "free": disk.free,
        "total": disk.total,
    }


def clear(workdir: Path) -> dict[str, int]:
    """Delete the local mirrors, and nothing else, below a work folder.

    A mirror which an operation is using, such as one of the command, is
    left alone.

    :param workdir: the folder of the local mirrors
    :returns: the number of mirrors which were deleted, and of those which
        are in use
    """
    deleted = in_use = 0
    for mirror in list(_mirrors(workdir)):
        try:
            with MirrorLock(workdir, mirror):
                remove_tree(mirror)
        except MirrorInUseError:
            in_use += 1
            continue
        deleted += 1
        # The folders of the owners, once they are empty.
        for parent in mirror.parents:
            if parent == workdir or workdir not in parent.parents:
                break
            try:
                parent.rmdir()
            except OSError:
                break
    return {"deleted": deleted, "in_use": in_use}
