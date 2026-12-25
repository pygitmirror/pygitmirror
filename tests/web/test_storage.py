from pathlib import Path

from pygitmirror.web import _storage
from tests.helpers import git
from tests.holder import held_elsewhere


def _mirror(path: Path) -> Path:
    path.mkdir(parents=True)
    git("init", "-q", "--bare", cwd=path)
    return path


def test_only_local_mirrors_are_counted_and_deleted(tmp_path: Path) -> None:
    _mirror(tmp_path / "org" / "one.git")
    _mirror(tmp_path / "group" / "sub" / "two.git")
    notes = tmp_path / "org" / "notes.txt"
    notes.write_text("keep me")
    fake = tmp_path / "other" / "folder.git"
    fake.mkdir(parents=True)
    (fake / "file").write_text("not a repository")

    usage = _storage.usage(tmp_path)
    assert usage["mirrors"] == 2 and usage["used"] > 0
    assert set(usage["copies"]) == {"org/one", "group/sub/two"}
    assert sum(usage["copies"].values()) == usage["used"]
    assert usage["total"] >= usage["free"] > 0 and usage["path"] == str(tmp_path)

    assert _storage.clear(tmp_path) == {"deleted": 2, "in_use": 0}
    assert notes.read_text() == "keep me" and (fake / "file").is_file()
    assert not (tmp_path / "group").exists()
    assert _storage.usage(tmp_path)["mirrors"] == 0


def test_a_folder_which_does_not_exist_yet(tmp_path: Path) -> None:
    usage = _storage.usage(tmp_path / "later")
    assert usage["mirrors"] == 0 and usage["free"] > 0
    assert _storage.clear(tmp_path / "later") == {"deleted": 0, "in_use": 0}


def test_a_mirror_which_another_process_uses_is_kept(tmp_path: Path) -> None:
    used = _mirror(tmp_path / "org" / "used.git")
    _mirror(tmp_path / "org" / "idle.git")
    with held_elsewhere(tmp_path, used):
        assert _storage.usage(tmp_path)["mirrors"] == 2
        assert _storage.clear(tmp_path) == {"deleted": 1, "in_use": 1}
        assert (used / "HEAD").is_file()
    assert _storage.clear(tmp_path) == {"deleted": 1, "in_use": 0}
    assert not (tmp_path / "org").exists()
