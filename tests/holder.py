"""Another process which holds the lock of a local mirror."""

import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

_SCRIPT = """
import sys
from pathlib import Path
from pygitmirror.git import MirrorLock

with MirrorLock(Path(sys.argv[1]), Path(sys.argv[2])):
    print("held", flush=True)
    sys.stdin.read()
"""


@contextmanager
def held_elsewhere(workdir: Path, mirror: Path) -> Iterator["subprocess.Popen[str]"]:
    """Hold the lock of a mirror in another process, which is killed at the end."""
    with subprocess.Popen(
        [sys.executable, "-c", _SCRIPT, str(workdir), str(mirror)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
    ) as process:  # fmt: skip
        try:
            assert process.stdout is not None
            assert process.stdout.readline().strip() == "held"
            yield process
        finally:
            process.kill()
