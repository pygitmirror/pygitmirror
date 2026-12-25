"""Saying what went wrong, and what to do, in words a person can act on."""

import re

from pygitmirror.errors import ApiError, ArchiveError, GitError, GitMirrorError, MirrorInUseError

_URL = re.compile(r"(?:https?|ssh)://[^\s'\"]+")

#: What git or a server says, in lower case, and what it means. The first
#: match wins, so the more specific phrases come first. ``{url}`` stands for
#: the repository the command was about.
_GIT = (
    (
        (".lock': file exists",),
        "An operation which was killed left a lock of git behind. Delete the local copies, "
        "then run it again; only the download is repeated.",
    ),
    (
        ("remote host identification has changed",),
        "The SSH key of the server at {url} is not the one in the known hosts. Either the "
        "server has a new key, or something else answers in its place. Ask whoever runs "
        "the server before you replace the key in the known hosts.",
    ),
    (
        ("host key verification failed",),
        "The SSH server at {url} is not in the known hosts, so it is not trusted. Add its "
        "key to the known_hosts file, after comparing it with what the server publishes.",
    ),
    (
        ("permission denied (",),
        "The SSH server at {url} did not accept a key. Add the public key to your account "
        "there, and check that the private key can be read, belongs to it, and has no "
        "passphrase unless an agent holds it.",
    ),
    (
        ("refusing to delete the current branch", "deletion of the current branch prohibited"),
        "The destination does not delete its default branch, which the source no longer "
        "has. Choose the default branch of the source in the settings of the repository "
        "at the destination, then sync again; everything else was copied.",
    ),
    (
        # Comes with a 403 on some servers.
        ("is archived", "was archived"),
        "The repository at {url} is archived, which makes it read-only. Unarchive it to "
        "write to it.",
    ),
    (
        ("without `workflow` scope", "without `workflows` permission"),
        "The repository has GitHub Actions workflows, which the token may not write. Give "
        'it the "workflow" scope, or for a fine-grained token the "Workflows" permission '
        "with write access, then run it again.",
    ),
    (
        ("saml sso",),
        "The organization at {url} requires single sign-on. Authorize the token for it in "
        "the token settings of your GitHub account, then run it again.",
    ),
    (
        ("push cannot contain secrets", "github push protection"),
        "GitHub found what looks like a secret in the history and refuses it. Its message "
        "in the details names the place and how to allow it.",
    ),
    (
        ("repository rule violations",),
        "A rule of the repository or its organization at the destination refuses the push. "
        "The details name the rule; change it, or allow your account to bypass it, then "
        "run it again.",
    ),
    (
        ("pack exceeds maximum allowed size",),
        "The repository is larger than the destination takes in one push, which is 2 GB on "
        "GitHub. It cannot be copied there as it is.",
    ),
    (
        ("protected branch",),
        "The server protects this branch against being overwritten. Allow forced pushes "
        "for it in the settings of the repository at the destination, then sync again. "
        "GitLab protects the default branch of every new project.",
    ),
    (
        ("no space left on device", "disk quota exceeded"),
        "The disk of the local copies is full. Delete the local copies or free some "
        "space, then run it again; nothing was changed at the destination.",
    ),
    (
        ("file size limit", "large files detected"),
        "The destination refuses a file of this size. The repository cannot be copied "
        "there as it is.",
    ),
    (
        (
            "authentication failed",
            "could not read username",
            "could not read password",
            "invalid username",
            "http basic: access denied",
            "terminal prompts disabled",
        ),
        "The server did not accept the token for {url}. Check that the token is "
        "complete, has not expired, and belongs to this server.",
    ),  # fmt: skip
    (
        ("permission denied", "access denied", "not allowed to push", "403"),
        "The token is not allowed to do this at {url}. It needs to read the source and "
        "to write the destination.",
    ),
    (
        (
            "repository not found",
            "not found",
            "does not appear to be a git repository",
            "does not exist",
        ),
        "There is no repository at {url}, or the token cannot see it. Check the owner "
        "and the name.",
    ),  # fmt: skip
    (
        (
            "could not resolve host",
            "connection refused",
            "failed to connect",
            "connection timed out",
            "network is unreachable",
            "ssl",
            "certificate",
        ),
        "The server of {url} cannot be reached. Check the address. Inside a container, "
        "a server on this machine is host.docker.internal, not localhost.",
    ),  # fmt: skip
    (
        ("remote rejected", "pre-receive hook declined", "hook declined"),
        "The destination refused the push to {url}. Its message is in the details.",
    ),
)

_SSO = (
    "The organization requires single sign-on. Authorize the token for it in the token "
    "settings of your GitHub account, then run it again."
)

_IN_USE = (
    "Another git-mirror, or another page, is copying this repository with the same folder "
    "of local copies. Wait until it is finished, then run it again; nothing was copied."
)

_ARCHIVE = (
    "The repository was copied and checked, but the token may not archive the source. Give "
    "it write access to the settings of the source and run it again, or archive the source "
    "by hand."
)

#: What an API answers, by HTTP status.
_API = {
    0: "The server cannot be reached. Check the address. Inside a container, a server on "
    "this machine is host.docker.internal, not localhost.",
    401: "The server did not accept the token. Check that it is complete, has not "
    "expired, and belongs to this server.",
    403: "The token is not allowed to do this. It needs to read the source, and to create "
    "repositories it needs write access to the owner at the destination.",
    404: "The owner does not exist on the server, or the token cannot see it. An owner "
    "is not created: create the user, organization or group first.",
    409: "The server says a repository of this name exists already but cannot be used.",
    422: "The server refused the request. A repository of this name may exist already, "
    "or the name is not allowed there.",
    429: "The server limits how many requests it takes. Wait a while and run it again; "
    "the details say when the limit ends, if the server told.",
}


def _of_git(error: GitError) -> str | None:
    """Explain a failed git command."""
    said = error.output.lower()
    found = _URL.search(error.command)
    url = found.group(0) if found else "the server"
    for phrases, advice in _GIT:
        if any(phrase in said for phrase in phrases):
            return advice.format(url=url)
    if error.returncode is None:
        return "git could not be run, or took too long. Is git installed?"
    return None


def advise(error: GitMirrorError) -> str | None:
    """Say what an error means and what to do about it.

    :param error: an error of an operation
    :returns: a sentence or two for the person who ran the operation, or
        ``None`` when the message of the error is the best there is
    """
    if isinstance(error, MirrorInUseError):
        return _IN_USE
    if isinstance(error, GitError):
        return _of_git(error)
    if isinstance(error, ApiError):
        if error.status >= 500:
            return "The server failed while answering. Try again later."
        said = str(error).lower()
        if error.status == 403 and "rate limit" in said:
            return _API[429]
        if error.status == 403 and "saml" in said:
            return _SSO
        # The source was read before, so a 404 hides a missing permission too.
        if isinstance(error, ArchiveError) and error.status in (403, 404):
            return _ARCHIVE
        return _API.get(error.status)
    return None
