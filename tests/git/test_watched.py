import os
import threading
import time
from pathlib import Path

import pytest

from pygitmirror import Git, GitError, StoppedError, Watch
from pygitmirror.git import LocalMirror
from pygitmirror.git import _watched as watched
from tests.helpers import Workshop, git, refs


@pytest.fixture
def shop(tmp_path: Path) -> Workshop:
    shop = Workshop(tmp_path, tmp_path / "source")
    # git unpacks fewer than 100 objects without a word.
    for number in range(120):
        (shop.work / f"{number}.txt").write_text(f"{number}\n" * 50)
    git("add", ".", cwd=shop.work)
    shop.commit("files")
    return shop


def _wait_for(path: Path) -> None:
    for _ in range(200):
        if path.exists():
            return
        time.sleep(0.05)
    raise AssertionError(f"{path} did not appear")


def test_a_fetch_and_a_push_report_progress(shop: Workshop, tmp_path: Path) -> None:
    seen: list[tuple[str, int]] = []
    runner = Git().watched(Watch(lambda phase, percent: seen.append((phase, percent))))
    destination = tmp_path / "destination"
    git("init", "-q", "--bare", str(destination), cwd=tmp_path)
    mirror = LocalMirror(tmp_path / "mirror", runner)
    # A URL, since git copies a plain path without the usual transfer.
    mirror.fetch(shop.bare.as_uri())
    assert ("Receiving objects", 100) in seen
    seen.clear()
    mirror.push(destination.as_uri())
    assert ("Writing objects", 100) in seen
    assert refs(destination) == refs(shop.bare)


def test_errors_hold_no_progress_and_no_credentials(shop: Workshop, tmp_path: Path) -> None:
    destination = tmp_path / "destination"
    git("init", "-q", "--bare", str(destination), cwd=tmp_path)
    hook = destination / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\necho 'no: https://me:secret@example.com/x' >&2\nexit 1\n")
    hook.chmod(0o755)
    seen: list[str] = []
    runner = Git().watched(Watch(lambda phase, _: seen.append(phase)))
    mirror = LocalMirror(tmp_path / "mirror", runner)
    mirror.fetch(shop.bare.as_uri())
    with pytest.raises(GitError) as raised:
        mirror.push(destination.as_uri())
    output = raised.value.output
    assert "Writing objects" in seen
    assert "pre-receive hook declined" in output and "https://***@example.com/x" in output
    assert "objects" not in output and "%" not in output and "secret" not in output


@pytest.mark.skipif(os.name == "nt", reason="uses a shell script")
def test_stopping_ends_git_and_what_it_started(shop: Workshop, tmp_path: Path) -> None:
    started = tmp_path / "started"
    alias = f"alias.wait=!echo $$ > '{started}' && sleep 60"
    watch = Watch()
    errors: list[Exception] = []

    def run() -> None:
        try:
            Git().watched(watch).run("-c", alias, "wait", cwd=shop.work)
        except StoppedError as error:
            errors.append(error)

    thread = threading.Thread(target=run)
    begin = time.monotonic()
    thread.start()
    _wait_for(started)
    watch.stop()
    thread.join(20)
    assert len(errors) == 1 and time.monotonic() - begin < 20
    with pytest.raises(StoppedError):
        Git().watched(watch).run("--version")
    assert Git().run("--version")


def test_a_watched_command_has_the_same_limits(tmp_path: Path) -> None:
    with pytest.raises(GitError) as raised:
        Git("git-which-does-not-exist").watched(Watch()).run("--version")
    assert raised.value.returncode is None
    slow = Git(timeout=0.3).watched(Watch())
    with pytest.raises(GitError, match="no result after"):
        slow.run("-c", "alias.wait=!sleep 60", "wait", cwd=tmp_path)


def test_only_progress_is_taken_out_of_the_messages() -> None:
    lines = [
        "remote: Enumerating objects: 5, done.        \n",
        "remote: Counting objects:  45% (9/20)        \n",
        "Delta compression using up to 8 threads\n",
        "Total 3 (delta 0), reused 0 (delta 0), pack-reused 0\n",
        "From https://example.com/a/b\n",
        " * [new branch]      fix-403    -> fix-403\n",
        " ! [rejected]        main       -> main  (non-fast-forward)\n",
        "remote: error: 100% of the quota is used\n",
        "fatal: early EOF\n",
    ]
    seen: list[tuple[str, int]] = []
    messages: list[str] = []
    watch = Watch(lambda phase, percent: seen.append((phase, percent)))
    watched._read_messages(iter(lines), messages, watch)  # type: ignore[arg-type]
    assert messages == lines[-3:] and seen == [("Counting objects", 45)]


@pytest.mark.skipif(os.name == "nt", reason="uses a shell script")
def test_what_git_leaves_behind_does_not_hang_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(watched, "_GRACE", 0.5)
    begin = time.monotonic()
    runner = Git().watched(Watch())
    assert runner.run("-c", "alias.leave=!sleep 30 & echo done", "leave", cwd=tmp_path) == "done\n"
    assert time.monotonic() - begin < 10


def test_a_callback_which_fails_does_not_stop_the_reading() -> None:
    def fail(phase: str, percent: int) -> None:
        raise ValueError(phase)

    messages: list[str] = []
    lines = iter(["Counting objects:  45% (9/20)\n", "fatal: early EOF\n"])
    watched._read_messages(lines, messages, Watch(fail))  # type: ignore[arg-type]
    assert messages == ["fatal: early EOF\n"]
