"""Running a command which can be stopped and which reports progress."""

import contextlib
import os
import re
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import IO

from pygitmirror.errors import StoppedError
from pygitmirror.git.watch import Watch

# Such as "remote: Counting objects:  45% (9/20)", with more behind it.
_PERCENT = re.compile(r"(?:remote: )?([A-Z][a-z]+(?: [a-z]+)*): +(\d{1,3})% \(\d+/\d+\)")
# What git says along with its progress, and never about a failure.
_CHATTER = re.compile(
    r"(?:remote: )?(?:[A-Z][a-z]+ objects: +\d+(?:, done\.)?\s*$"
    r"|Delta compression using |Total \d+ \(delta )"
    # The list of what a fetch changed; what was rejected starts with "!".
    r"|From \S+$| [ *+t=-] .* -> "
)
_INTERVAL = 0.1
#: The seconds a command has to end by itself after it was asked to.
_GRACE = 5


def _signal(process: "subprocess.Popen[str]", *, kill: bool = False) -> None:
    """Ask a command and the ones it started to end, or make them."""
    if sys.platform == "win32":
        process.kill()
        return
    # macOS refuses a signal to a group of which only a finished process is left.
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL if kill else signal.SIGTERM)


def _end(process: "subprocess.Popen[str]") -> None:
    """End a command, giving it the time to remove its lock files."""
    _signal(process)
    try:
        process.wait(_GRACE)
    except subprocess.TimeoutExpired:
        _signal(process, kill=True)
        process.wait()


def _finish(process: "subprocess.Popen[str]", readers: Sequence[threading.Thread]) -> None:
    """Wait for the rest of the output, also when a command left others behind.

    What git started, such as a helper for credentials, can outlive it and
    keep the pipes open. It is ended after the time of grace.
    """
    deadline = time.monotonic() + _GRACE
    for reader in readers:
        reader.join(max(deadline - time.monotonic(), 0))
    if any(reader.is_alive() for reader in readers):
        _signal(process, kill=True)
    for reader, stream in zip(readers, (process.stdout, process.stderr), strict=True):
        reader.join(1)
        # Closing a pipe which is still read would wait for the reader. A
        # process which left the group can hold it; its thread ends with it.
        if stream is not None and not reader.is_alive():
            stream.close()


def _read_messages(stream: IO[str], messages: list[str], watch: Watch) -> None:
    """Report the progress in an error stream, and keep the rest of it."""
    # Text mode turns the carriage returns between updates into line ends.
    for line in stream:
        if found := _PERCENT.match(line):
            watch.report(found[1], int(found[2]))
        elif not _CHATTER.match(line):
            messages.append(line)


def run_watched(
    command: Sequence[str],
    watch: Watch,
    *,
    cwd: Path | None,
    env: Mapping[str, str],
    timeout: float | None,
) -> "subprocess.CompletedProcess[str]":
    """Run a command until it is finished or the watch stops it.

    :param command: the command and its arguments
    :param watch: stops the command and is told its progress
    :param cwd: the folder to run in
    :param env: the environment
    :param timeout: the number of seconds it may take, or ``None``
    :returns: the finished command, its error stream without the progress
    :raises StoppedError: if the watch stopped it
    :raises subprocess.TimeoutExpired: if it takes too long
    :raises OSError: if it cannot be run
    """
    ended = False
    deadline = None if timeout is None else time.monotonic() + timeout
    output: list[str] = []
    messages: list[str] = []
    process = subprocess.Popen(  # noqa: S603 - a list of arguments, without a shell
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        # A group of its own, so that what git starts can be ended with it.
        start_new_session=True,
    )
    assert process.stdout and process.stderr  # noqa: S101 - both are pipes
    readers = [
        threading.Thread(target=output.extend, args=(process.stdout,), daemon=True),
        threading.Thread(
            target=_read_messages, args=(process.stderr, messages, watch), daemon=True
        ),
    ]
    for reader in readers:
        reader.start()
    try:
        while True:
            try:
                process.wait(_INTERVAL)
                break
            except subprocess.TimeoutExpired:
                if watch.stopped:
                    _end(process)
                    ended = True
                    break
                if deadline is not None and time.monotonic() > deadline:
                    raise subprocess.TimeoutExpired(command, timeout or 0) from None
    except BaseException:
        _end(process)
        raise
    finally:
        _finish(process, readers)
    # A command which was done at that very moment has done its work.
    if ended and process.returncode != 0:
        raise StoppedError
    return subprocess.CompletedProcess(
        command, process.returncode, "".join(output), "".join(messages)
    )
