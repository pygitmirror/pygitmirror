#!/usr/bin/env python3
"""Copy between two real servers of the Gitea family, with tokens, and check the result.

Starts two containers, creates a user and a token on each, and runs clone,
sync and migrate from the first to the second through the library::

    uv run python .github/scripts/check_gitea.py gitea gitea
    uv run python .github/scripts/check_gitea.py gogs forgejo

It needs Docker. The containers listen on ports 47303 and 47304 of this
machine only, and are removed at the end.
"""

import argparse
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from pygitmirror import Git, Host, Mirror, Operation, RepositoryRef, UnsupportedError, make_host
from pygitmirror.git import default_branch, list_refs

# Each image has a command of the same name as the server. Forgejo publishes
# no "latest", so its major version is raised here by hand.
IMAGES = {
    "gitea": "gitea/gitea:latest",
    "forgejo": "codeberg.org/forgejo/forgejo:17",
    "gogs": "gogs/gogs:latest",
}
SERVERS = {"git-mirror-check-source": 47303, "git-mirror-check-destination": 47304}
SETTINGS = {
    "security__INSTALL_LOCK": "true",
    "database__DB_TYPE": "sqlite3",
    "server__DISABLE_SSH": "true",
    "service__DISABLE_REGISTRATION": "true",
}
# Gogs reads its settings from a file only.
GOGS_SETTINGS = """RUN_USER = git
[server]
EXTERNAL_URL = {url}/
DISABLE_SSH = true
[database]
TYPE = sqlite3
PATH = data/gogs.db
[security]
INSTALL_LOCK = true
SECRET_KEY = check
[auth]
DISABLE_REGISTRATION = true
"""
PASSWORD = "Check-pass-12345"  # noqa: S105 - of a user which exists during the check only
API = RepositoryRef("acme", "api")
NOTES = RepositoryRef("tester", "notes")
DOCS = RepositoryRef("acme", "docs")

failures: list[str] = []


def check(name: str, passed: object) -> None:
    """Print a check and remember it if it failed."""
    print(f"{'ok  ' if passed else 'FAIL'} {name}")
    if not passed:
        failures.append(name)


def run(*command: str, cwd: Path | None = None) -> str:
    """Run a command and return what it printed."""
    result = subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def wait(url: str) -> bytes:
    """Wait until a server answers, and return what it says."""
    for _ in range(120):
        try:
            with urllib.request.urlopen(url, timeout=2) as answer:
                return bytes(answer.read())
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f"{url} does not answer")


def start_gogs(name: str, port: int, folder: Path) -> Host:
    """Start Gogs and return it as a host, with the token of a new user."""
    url = f"http://127.0.0.1:{port}"
    settings = folder / f"{name}.ini"
    settings.write_text(GOGS_SETTINGS.format(url=url))
    # The user of the container reads it, whoever that is on this machine.
    settings.chmod(0o644)
    volume = f"--volume={settings}:/data/gogs/conf/app.ini:z"
    publish = f"--publish=127.0.0.1:{port}:3000"
    run("docker", "run", "--detach", "--name", name, publish, volume, IMAGES["gogs"])
    wait(f"{url}/healthcheck")
    inside = ("docker", "exec", "--user", "git", "--env", "USER=git", name, "/app/gogs/gogs")
    print(f"{run(*inside, '--version')} at {url}")
    run(*inside, "admin", "create-user", "--admin", "--name", "tester", "--password", PASSWORD,
        "--email", "tester@example.com")  # fmt: skip
    login = base64.b64encode(f"tester:{PASSWORD}".encode()).decode()
    request = urllib.request.Request(
        f"{url}/api/v1/users/tester/tokens",
        data=b'{"name": "check"}',
        headers={"Authorization": f"Basic {login}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as answer:
        return make_host("gogs", url=url, token=json.load(answer)["sha1"])


def start(server: str, name: str, port: int, folder: Path, *options: str) -> Host:
    """Start a server and return it as a host, with the token of a new user.

    The options are those of ``docker run``; Gogs takes none.
    """
    subprocess.run(["docker", "rm", "--force", name], check=False, capture_output=True)
    if server == "gogs":
        return start_gogs(name, port, folder)
    settings = [f"--env={server.upper()}__{key}={value}" for key, value in SETTINGS.items()]
    url = f"http://127.0.0.1:{port}"
    publish = f"--publish=127.0.0.1:{port}:3000"
    run("docker", "run", "--detach", "--name", name, publish, *options, *settings, IMAGES[server])
    print(f"{server} {json.loads(wait(f'{url}/api/v1/version'))['version']} at {url}")
    admin = ("docker", "exec", "--user", "git", name, server, "admin", "user")
    run(*admin, "create", "--admin", "--username", "tester", "--password", PASSWORD,
        "--email", "tester@example.com", "--must-change-password=false")  # fmt: skip
    token = run(*admin, "generate-access-token", "--username", "tester", "--token-name", "check",
                "--scopes", "all", "--raw")  # fmt: skip
    return make_host("gitea", url=url, token=token.splitlines()[-1])


def organization(host: Host, name: str) -> None:
    """Create an organization, which the package itself never does."""
    path = "/user/orgs" if host.provider == "gogs" else "/orgs"
    host._api.request("POST", path, body={"username": name})  # noqa: SLF001


def checks(source: Host, destination: Host, work: Path) -> None:
    """Run the operations and check what they did."""
    git = Git()
    # A repository on a server which cannot change it has the default of Gogs.
    first = "main" if source.can_set_default_branch else "master"
    follows = destination.can_set_default_branch

    def commit(*args: str) -> None:
        run("git", "-c", "user.name=Check", "-c", "user.email=check@example.com", *args, cwd=work)

    def push(repository: RepositoryRef, *refspecs: str) -> None:
        url, config = source.repository_url(repository), source.git_config()
        git.run("push", "--quiet", "--force", url, *refspecs, cwd=work, config=config)

    def refs(host: Host, repository: RepositoryRef) -> dict[str, str]:
        return list_refs(git, host.repository_url(repository), host.git_config())

    organization(source, "acme")
    organization(destination, "acme-copy")
    created = source.create_repository(API, description="The API", private=False)
    check("create a repository in an organization", created.ref == API and not created.private)
    own = source.create_repository(NOTES, description="notes", private=True)
    check("create a private repository for the account", own.private)
    check("a missing repository is reported as missing",
          source.get_repository(RepositoryRef("acme", "missing")) is None)  # fmt: skip
    check("list an organization", [i.ref for i in source.list_repositories("acme")] == [API])
    listed = [(info.ref, info.private) for info in source.list_repositories("tester")]
    check("list the account, private repositories included", listed == [(NOTES, True)])

    commit("init", "--quiet", f"--initial-branch={first}")
    commit("commit", "--quiet", "--allow-empty", "--message=one")
    commit("tag", "--annotate", "v1", "--message=v1")
    commit("branch", "dev")
    push(API, "refs/heads/*:refs/heads/*", "refs/tags/*:refs/tags/*")
    check("push with a token", len(refs(source, API)) == 3)

    mirror = Mirror(source, destination, workdir=work / "mirrors", owners={"acme": "acme-copy"})
    copy = mirror.destination_of(API)
    preview = mirror.clone(API, dry_run=True)
    check("a preview creates nothing", preview.created and destination.get_repository(copy) is None)
    result = mirror.clone(API)
    info = destination.get_repository(copy)
    check("clone creates the repository", result.created and info is not None)
    check("the description and visibility are copied",
          info is not None and info.description == "The API" and not info.private)  # fmt: skip
    check("the branches and tags are equal", refs(destination, copy) == refs(source, API))
    check("a second clone changes nothing", not mirror.clone(API).changed)
    if not follows:
        wanted = None if first == "master" else first
        check("the default branch to set by hand is named", result.default_branch_to_set == wanted)

    # Servers prefer "main", and choose it themselves at the first push.
    other = "dev" if source.can_set_default_branch else "master"
    source.create_repository(DOCS, private=True)
    push(DOCS, f"{first}:refs/heads/main", f"{first}:refs/heads/{other}")
    if source.can_set_default_branch:
        source.set_default_branch(DOCS, other)
    result = mirror.clone(DOCS)
    copied = destination.repository_url(mirror.destination_of(DOCS))
    actual = default_branch(git, copied, destination.git_config())
    check("a new repository gets the default branch of the source, or the result names it",
          actual == other or (not follows and result.default_branch_to_set == other))  # fmt: skip

    # The source rewrites its history, renames its default branch and drops one.
    commit("commit", "--quiet", "--amend", "--allow-empty", "--message=rewritten")
    if source.can_set_default_branch:
        commit("branch", "--move", first, "stable")
        push(API, "refs/heads/stable:refs/heads/stable")
        source.set_default_branch(API, "stable")
        push(API, f":refs/heads/{first}", ":refs/heads/dev")
        first = "stable"
    else:
        push(API, f"refs/heads/{first}:refs/heads/{first}", ":refs/heads/dev")
    result = mirror.sync(API)
    check("sync deletes what the source dropped", refs(destination, copy) == refs(source, API))
    info = destination.get_repository(copy)
    check("the default branch is that of the source, or the result names it",
          (info and info.default_branch == first)
          or (not follows and result.default_branch_to_set == first))  # fmt: skip
    check("a second sync changes nothing", not mirror.sync(API).changed)

    if source.can_set_default_branch and not follows:
        # The copy has a "master", its default, which the source then drops.
        push(DOCS, f"{first}:refs/heads/master")
        mirror.sync(DOCS)
        push(DOCS, ":refs/heads/master")
        (failed,) = mirror.run(Operation.SYNC, [DOCS])
        check("a default branch which cannot be deleted is explained",
              failed.advice and "does not delete its default branch" in failed.advice)  # fmt: skip

    push(NOTES, f"refs/heads/{first}:refs/heads/{first}")
    plain = Mirror(source, destination, workdir=work / "mirrors")
    if not source.can_archive:
        (failed,) = plain.run(Operation.MIGRATE, [NOTES], archive_source=True)
        check("archiving is refused before anything is copied",
              isinstance(failed.error, UnsupportedError)
              and destination.get_repository(NOTES) is None)  # fmt: skip
    result = plain.migrate(NOTES, archive_source=source.can_archive)
    moved = destination.get_repository(NOTES)
    check("migrate keeps a private repository private", moved is not None and moved.private)
    if source.can_archive:
        archived = source.get_repository(NOTES)
        check("migrate archives the source", result.archived and archived and archived.archived)
    anonymous = make_host(destination.provider, url=destination.url)
    check("a private repository is hidden without a token",
          anonymous.get_repository(NOTES) is None)  # fmt: skip


def main() -> int:
    """Start the servers, run the checks, remove the servers."""
    parser = argparse.ArgumentParser(description="Copy between two real servers.")
    parser.add_argument("source", choices=IMAGES)
    parser.add_argument("destination", choices=IMAGES)
    options = parser.parse_args()
    kinds = (options.source, options.destination)
    try:
        with tempfile.TemporaryDirectory() as folder:
            source, destination = (
                start(kind, name, port, Path(folder))
                for kind, (name, port) in zip(kinds, SERVERS.items(), strict=True)
            )
            work = Path(folder) / "work"
            work.mkdir()
            checks(source, destination, work)
    finally:
        subprocess.run(["docker", "rm", "--force", *SERVERS], check=False, capture_output=True)
    print(f"{len(failures)} checks failed" if failures else "all checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
