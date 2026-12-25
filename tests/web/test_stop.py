import time
from pathlib import Path
from typing import Any

import pytest

from pygitmirror import PlainHost, RepositoryRef, Watch
from pygitmirror.web import _forms
from pygitmirror.web.job import Job
from tests.helpers import Workshop, git, refs
from tests.web.conftest import Client, body

DATA = {"operation": "sync", "owner": "org", "names": ["first", "second", "third"]}


@pytest.fixture
def folders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Three repositories; the push of the second one waits in a hook."""
    for name in DATA["names"]:
        Workshop(tmp_path / f"work-{name}", tmp_path / "source" / "org" / name)
        destination = tmp_path / "destination" / "org" / name
        destination.mkdir(parents=True)
        git("init", "-q", "--bare", cwd=destination)
    hook = tmp_path / "destination" / "org" / "second" / "hooks" / "pre-receive"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\ntouch '{tmp_path}/pushing'\nsleep 60\n")
    hook.chmod(0o755)
    monkeypatch.setattr(_forms, "host", lambda data, role: PlainHost(url=str(tmp_path / role)))
    return tmp_path


def _until(condition: Any) -> None:
    for _ in range(300):
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError("it did not happen in time")


def test_a_stopped_job_leaves_a_state_which_can_be_completed(client: Client, folders: Path) -> None:
    job = f"/api/jobs/{body(client.post('/api/jobs', DATA))['id']}"
    _until((folders / "pushing").exists)
    answer = client.post(f"{job}/stop", {})
    assert answer.status == 202 and body(answer)["repositories"][0] == "org/first"
    _until(lambda: body(client.get(job))["state"] == "done")
    state = body(client.get(job))
    assert [result["ok"] for result in state["results"]] == [True, False, False]
    assert [result["stopped"] for result in state["results"]] == [False, True, True]
    assert "failed" not in state["results"][2]["summary"] and state["error"] is None
    assert state["progress"] is None and state["stopping"] is False
    copies = folders / "destination" / "org"
    assert refs(copies / "first") and not refs(copies / "second") and not refs(copies / "third")

    (copies / "second" / "hooks" / "pre-receive").unlink()
    job = f"/api/jobs/{body(client.post('/api/jobs', DATA))['id']}"
    _until(lambda: body(client.get(job))["state"] == "done")
    assert all(result["ok"] for result in body(client.get(job))["results"])
    assert refs(copies / "third") == refs(folders / "source" / "org" / "third")


def test_closing_the_application_stops_its_job(client: Client, folders: Path) -> None:
    job = f"/api/jobs/{body(client.post('/api/jobs', DATA))['id']}"
    _until((folders / "pushing").exists)
    client.app.close()
    assert body(client.get(job))["state"] == "done"


def test_stopping_needs_the_key_and_a_job(client: Client) -> None:
    assert client.post("/api/jobs/any/stop", {}, cookie=None).status == 401
    assert client.post("/api/jobs/unknown/stop", {}).status == 404
    assert client.get("/api/jobs/unknown/stop").status == 404


def test_a_job_shows_the_progress_of_git() -> None:
    watch = Watch()
    job = Job("x", [RepositoryRef("org", "repo")], iter(()), watch)
    assert job.to_dict()["progress"] is None
    watch.report("Receiving objects", 40)
    assert job.to_dict()["progress"] == {"phase": "Receiving objects", "percent": 40}
    job.start()
    job.wait(5)
    assert job.to_dict()["progress"] is None


def test_stopping_keeps_the_copies_which_the_job_did_not_use(client: Client, folders: Path) -> None:
    job = f"/api/jobs/{body(client.post('/api/jobs', {**DATA, 'keep_copies': True}))['id']}"
    _until((folders / "pushing").exists)
    client.post(f"{job}/stop", {})
    _until(lambda: body(client.get(job))["state"] == "done")
    copies = body(client.get("/api/storage"))["copies"]
    assert copies
    (folders / "pushing").unlink()
    git("branch", "more", cwd=folders / "source" / "org" / "first")
    job = f"/api/jobs/{body(client.post('/api/jobs', {**DATA, 'keep_copies': False}))['id']}"
    _until((folders / "pushing").exists)
    client.post(f"{job}/stop", {})
    _until(lambda: body(client.get(job))["state"] == "done")
    # The first is done and its copy deleted; the second was stopped.
    assert set(body(client.get("/api/storage"))["copies"]) == {"org/second"}
