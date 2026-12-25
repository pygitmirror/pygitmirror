#!/usr/bin/env python3
"""Copy between the groups of a real GitLab server, and to Gitea and back.

Starts GitLab and Gitea in containers, creates a token on each, and runs
clone, sync and migrate through the library::

    uv run python .github/scripts/check_gitlab.py

It needs Docker, about 4 GB of memory, and some minutes until GitLab has
started. The containers listen on ports 47441 and 47442 of this machine
only, and are removed at the end.
"""

import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

from check_gitea import check, failures, organization, run, start

from pygitmirror import Git, Host, Mirror, Operation, RepositoryRef, make_host
from pygitmirror.git import list_refs

IMAGE = "gitlab/gitlab-ce:latest"
GITLAB, GITLAB_PORT = "check-gitlab-server", 47441
GITEA, GITEA_PORT = "check-gitlab-gitea", 47442
START_MINUTES = 10
# The data is kept in memory: on a slow disk Gitea took more than a minute.
# The servers run hooks from there.
IN_MEMORY = "--tmpfs={}:exec"
# One process of everything, and none of the services which only observe.
SETTINGS = f"""
external_url 'http://127.0.0.1:{GITLAB_PORT}'
puma['worker_processes'] = 0
sidekiq['concurrency'] = 5
postgresql['shared_buffers'] = '128MB'
prometheus_monitoring['enable'] = false
gitlab_kas['enable'] = false
"""
# Read from the standard input, so that the token is in no command.
ADD_ACCESS = """
token = User.find_by_username('root').personal_access_tokens.build(
  name: 'check', scopes: ['api'], expires_at: 2.days.from_now)
token.set_token('{token}')
token.save!
"""
API = RepositoryRef("acme/tools", "api")
NOTES = RepositoryRef("acme/tools", "notes")
OWN = RepositoryRef("root", "own")


def wait_until(what: str, ready: Callable[[], bool], seconds: float) -> None:
    """Wait until something is true, and give up after a time."""
    deadline = time.monotonic() + seconds
    while not ready():
        if time.monotonic() > deadline:
            raise SystemExit(f"gave up after {seconds:.0f} seconds: {what}")
        time.sleep(1)


def answers(url: str) -> bool:
    """Say whether a page is served; GitLab answers 502 while it starts."""
    try:
        with urllib.request.urlopen(url, timeout=10) as answer:
            return bool(answer.status == 200)
    except OSError:
        return False


def start_gitlab() -> Host:
    """Start GitLab and return it as a host, with a token of its administrator."""
    subprocess.run(["docker", "rm", "--force", "--volumes", GITLAB], check=False,
                   capture_output=True)  # fmt: skip
    # Docker takes the values from the environment, not from the command.
    environment = os.environ | {
        "GITLAB_OMNIBUS_CONFIG": SETTINGS,
        "GITLAB_ROOT_PASSWORD": secrets.token_urlsafe(24),
    }
    subprocess.run(
        ["docker", "run", "--detach", "--name", GITLAB, "--shm-size=256m",
         IN_MEMORY.format("/var/opt/gitlab"),
         f"--publish=127.0.0.1:{GITLAB_PORT}:{GITLAB_PORT}",
         "--env=GITLAB_OMNIBUS_CONFIG", "--env=GITLAB_ROOT_PASSWORD", IMAGE],
        env=environment, check=True, stdout=subprocess.DEVNULL,
    )  # fmt: skip
    url = f"http://127.0.0.1:{GITLAB_PORT}"
    began = time.monotonic()
    wait_until("GitLab starts", lambda: answers(f"{url}/users/sign_in"), START_MINUTES * 60)
    print(f"GitLab at {url}, started in {time.monotonic() - began:.0f} seconds", flush=True)
    token = f"glpat-{secrets.token_hex(16)}"
    subprocess.run(
        ["docker", "exec", "--interactive", GITLAB, "gitlab-rails", "runner", "-"],
        input=ADD_ACCESS.format(token=token), check=True, text=True,
    )  # fmt: skip
    host = make_host("gitlab", url=url, token=token)
    print(f"version {host._api.request('GET', '/version').body['version']}")  # noqa: SLF001
    return host


def group(host: Host, path: str) -> None:
    """Create a public group, below its parent, which the package never does."""
    parent, _, name = path.rpartition("/")
    body: dict[str, object] = {"name": name, "path": name, "visibility": "public"}
    if parent:
        found = host._api.request("GET", f"/groups/{quote(parent, safe='')}")  # noqa: SLF001
        body["parent_id"] = found.body["id"]
    host._api.request("POST", "/groups", body=body)  # noqa: SLF001


def allow_force_push(host: Host, repository: RepositoryRef) -> None:
    """Allow forced pushes to "main", as the advice of a refused sync says."""
    branches = f"/projects/{quote(repository.path, safe='')}/protected_branches"

    def protected() -> bool:
        found = host._api.request("GET", branches).body  # noqa: SLF001
        return any(branch["name"] == "main" for branch in found)

    # GitLab protects the branch in a queue, after the push has finished.
    wait_until(f"{repository.path} protects its default branch", protected, 60)
    host._api.request("PATCH", f"{branches}/main", body={"allow_force_push": True})  # noqa: SLF001


def checks(gitlab: Host, gitea: Host, work: Path) -> None:
    """Run the operations and check what they did."""
    git = Git()

    def commit(*args: str) -> None:
        run("git", "-c", "user.name=Check", "-c", "user.email=check@example.com", *args, cwd=work)

    def push(repository: RepositoryRef, *refspecs: str) -> None:
        url, config = gitlab.repository_url(repository), gitlab.git_config()
        git.run("push", "--quiet", "--force", url, *refspecs, cwd=work, config=config)

    def refs(host: Host, repository: RepositoryRef) -> dict[str, str]:
        return list_refs(git, host.repository_url(repository), host.git_config())

    for path in ("acme", "acme/tools", "copy", "copy/tools"):
        group(gitlab, path)
    organization(gitea, "acme-copy")
    created = gitlab.create_repository(API, description="The API", private=False)
    check("create a project in a nested group", created.ref == API and not created.private)
    check("create a private project", gitlab.create_repository(NOTES, private=True).private)
    check("create a private project for the user", gitlab.create_repository(OWN).private)
    listed = {info.ref: info.private for info in gitlab.list_repositories("acme/tools")}
    check("list a nested group", listed == {API: False, NOTES: True})
    check("a group is listed without its subgroups", gitlab.list_repositories("acme") == [])
    check("list the user", [info.ref for info in gitlab.list_repositories("root")] == [OWN])
    check("a missing project is reported as missing",
          gitlab.get_repository(RepositoryRef("acme", "missing")) is None)  # fmt: skip

    commit("init", "--quiet", "--initial-branch=main")
    commit("commit", "--quiet", "--allow-empty", "--message=one")
    commit("tag", "--annotate", "v1", "--message=v1")
    commit("branch", "dev")
    push(API, "refs/heads/*:refs/heads/*", "refs/tags/*:refs/tags/*")
    push(NOTES, "main")
    check("push with a token", len(refs(gitlab, API)) == 3)

    mirror = Mirror(gitlab, gitlab, workdir=work / "same", owners={"acme/tools": "copy/tools"})
    copy = mirror.destination_of(API)
    preview = mirror.clone(API, dry_run=True)
    check("a preview creates nothing", preview.created and gitlab.get_repository(copy) is None)
    result = mirror.clone(API)
    info = gitlab.get_repository(copy)
    check("clone creates the project in a nested group", result.created and info is not None)
    check("the description, visibility and default branch are copied",
          info is not None and info.description == "The API" and not info.private
          and info.default_branch == "main")  # fmt: skip
    check("the branches and tags are equal", refs(gitlab, copy) == refs(gitlab, API))
    check("a second clone changes nothing", not mirror.clone(API).changed)

    commit("commit", "--quiet", "--allow-empty", "--message=two")
    push(API, "main", ":refs/heads/dev")
    mirror.sync(API)
    check("sync adds a commit and deletes what the source dropped",
          refs(gitlab, copy) == refs(gitlab, API))  # fmt: skip

    # The source rewrites its default branch, which GitLab protects on both sides.
    allow_force_push(gitlab, API)
    commit("commit", "--quiet", "--amend", "--allow-empty", "--message=rewritten")
    push(API, "main")
    before = refs(gitlab, copy)
    (failed,) = mirror.run(Operation.SYNC, [API])
    check("a sync which rewrites the protected default branch fails with the advice",
          failed.error and failed.advice and "Allow forced pushes" in failed.advice)  # fmt: skip
    check("the refused sync changes nothing", refs(gitlab, copy) == before)
    allow_force_push(gitlab, copy)
    mirror.sync(API)
    check("after following the advice the sync succeeds", refs(gitlab, copy) == refs(gitlab, API))

    away = Mirror(gitlab, gitea, workdir=work / "away", owners={"acme/tools": "acme-copy"})
    away.clone(API)
    there = away.destination_of(API)
    check("clone from GitLab to Gitea", refs(gitea, there) == refs(gitlab, API))
    back = Mirror(gitea, gitlab, workdir=work / "back", owners={"acme-copy": "copy"})
    back.clone(there)
    check("clone from Gitea to GitLab",
          refs(gitlab, back.destination_of(there)) == refs(gitea, there))  # fmt: skip

    result = mirror.migrate(NOTES, archive_source=True)
    moved, archived = (gitlab.get_repository(ref) for ref in (mirror.destination_of(NOTES), NOTES))
    check("migrate keeps a private project private", moved is not None and moved.private)
    check("migrate archives the source", result.archived and archived and archived.archived)
    anonymous = make_host("gitlab", url=gitlab.url)
    check("a private project is hidden without a token", anonymous.get_repository(NOTES) is None)


def main() -> int:
    """Start the servers, run the checks, remove the servers."""
    try:
        with tempfile.TemporaryDirectory() as folder:
            # First the one which is quick, while the machine is not busy yet.
            gitea = start("gitea", GITEA, GITEA_PORT, Path(folder),
                          IN_MEMORY.format("/data"))  # fmt: skip
            gitlab = start_gitlab()
            work = Path(folder) / "work"
            work.mkdir()
            checks(gitlab, gitea, work)
    finally:
        subprocess.run(["docker", "rm", "--force", "--volumes", GITLAB, GITEA], check=False,
                       capture_output=True)  # fmt: skip
    print(f"{len(failures)} checks failed" if failures else "all checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
