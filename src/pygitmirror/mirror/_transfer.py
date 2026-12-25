"""The steps of an operation on one repository."""

import logging
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from typing import NamedTuple

from pygitmirror.errors import (
    ApiError,
    ArchiveError,
    ConfigError,
    DivergedError,
    EmptySourceError,
    UnsupportedError,
    VerificationError,
)
from pygitmirror.git import Git, LocalMirror, default_branch, list_refs
from pygitmirror.git._redact import redact
from pygitmirror.hosts import Host, RepositoryInfo
from pygitmirror.mirror.mirror_plan import MirrorPlan
from pygitmirror.mirror.mirror_result import MirrorResult
from pygitmirror.mirror.operation import Operation
from pygitmirror.repository_ref import RepositoryRef

_logger = logging.getLogger(__name__)

_BRANCHES = "refs/heads/"
_TAGS = "refs/tags/"


class Endpoint(NamedTuple):
    """A repository on a host: one end of an operation."""

    host: Host
    ref: RepositoryRef

    @property
    def url(self) -> str:
        """The URL which git reads and writes the repository at."""
        return self.host.repository_url(self.ref)

    @property
    def shown(self) -> str:
        """The URL for messages and the log, without credentials."""
        return redact(self.url)

    @property
    def config(self) -> dict[str, str]:
        """The git configuration which authenticates."""
        return self.host.git_config()


def _refuse_another_name(destination: Endpoint, info: RepositoryInfo) -> None:
    """Refuse a destination which the host knows under another name.

    After a rename a host answers under the old name too, and so does git:
    the operation would change a repository which the user did not name.
    """
    if info.ref.path.lower() != destination.ref.path.lower():
        raise ConfigError(
            f"{destination.ref} at {destination.host.url} was renamed to {info.ref}; "
            "name that one as the destination to write to it, or choose another name"
        )


def _ensure_exists(
    git: Git, source: Endpoint, destination: Endpoint, dry_run: bool
) -> tuple[RepositoryInfo | None, bool]:
    """Create the destination when it is missing; return it and whether it was."""
    if not destination.host.has_api:
        return None, False
    info = destination.host.get_repository(destination.ref)
    if info is not None:
        _refuse_another_name(destination, info)
        return info, False
    if dry_run:
        return None, True
    # Private unless the source is known to be public.
    settings = source.host.get_repository(source.ref) if source.host.has_api else None
    git.refuse_if_stopped()
    _logger.info("creating %s at %s", destination.ref, destination.host.url)
    info = destination.host.create_repository(
        destination.ref,
        description=settings.description if settings else "",
        private=settings.private if settings else True,
    )
    return info, True


def _default_of_source(git: Git, source: Endpoint, source_refs: Mapping[str, str]) -> str | None:
    """Return the default branch of the source, unless the branch does not exist."""
    branch = default_branch(git, source.url, source.config)
    return branch if f"{_BRANCHES}{branch}" in source_refs else None


def _default_branch_to_set(
    git: Git,
    source: Endpoint,
    destination: Endpoint,
    source_refs: Mapping[str, str],
    exists: bool,
) -> str | None:
    """Return the default branch which the user has to set, if the host cannot."""
    if not destination.host.has_api or destination.host.can_set_default_branch:
        return None
    branch = _default_of_source(git, source, source_refs)
    info = destination.host.get_repository(destination.ref) if exists else None
    return None if info is not None and info.default_branch == branch else branch


def _copy_default_branch(
    git: Git,
    source: Endpoint,
    destination: Endpoint,
    info: RepositoryInfo | None,
    source_refs: Mapping[str, str],
) -> None:
    """Make the default branch of the source the one of the destination."""
    if not destination.host.can_set_default_branch:
        return
    branch = _default_of_source(git, source, source_refs)
    if branch is None:
        return
    if info is not None and info.default_branch == branch:
        return
    git.refuse_if_stopped()
    _logger.info("setting the default branch of %s to %s", destination.ref, branch)
    destination.host.set_default_branch(destination.ref, branch)


def _refuse_more_deletions(source: Endpoint, listed: MirrorPlan, plan: MirrorPlan) -> None:
    """Refuse to delete what the source still had when it was listed.

    It lost branches or tags meanwhile, or the local mirror could not hold
    them all, as on a file system which takes ``Fix`` and ``fix`` for one.
    """
    if missing := sorted(set(plan.delete) - set(listed.delete)):
        raise VerificationError(
            f"{source.shown} was listed with {missing[0]}, which is missing from what was "
            "fetched; nothing was changed. Run it again"
        )


def _diverged(
    mirror: LocalMirror, plan: MirrorPlan, source_refs: Mapping[str, str], refs: Mapping[str, str]
) -> list[str]:
    """Return the references which cannot be updated without losing something."""
    return [
        name
        for name in plan.update
        if name.startswith(_TAGS) or not mirror.is_ancestor(refs[name], source_refs[name])
    ]


def transfer(
    operation: Operation,
    source: Endpoint,
    destination: Endpoint,
    git: Git,
    local_mirror: Callable[[], AbstractContextManager[LocalMirror]],
    *,
    prune: bool = False,
    archive_source: bool = False,
    dry_run: bool = False,
) -> MirrorResult:
    """Run one operation on one repository.

    The references of both ends are compared first, so that a destination
    which is up to date costs two listings and nothing is downloaded.

    :param operation: the operation
    :param source: the repository to read
    :param destination: the repository to write
    :param git: the runner of git commands
    :param local_mirror: gives the local mirror of the source when data has
        to be moved
    :param prune: delete what only the destination has; for a sync only
    :param archive_source: make the source read-only at the end
    :param dry_run: change nothing
    :returns: what was done, or would be
    :raises GitMirrorError: if the operation cannot be completed
    """
    force = operation is Operation.SYNC
    prune = prune and force
    if archive_source and not (source.host.has_api and source.host.can_archive):
        raise UnsupportedError(f"{source.host.url} cannot archive a repository")
    if source.url == destination.url:
        raise ConfigError(f"the source and the destination are both {source.shown}")

    _logger.info("%s %s -> %s", operation, source.shown, destination.shown)
    source_refs = list_refs(git, source.url, source.config)
    info, created = _ensure_exists(git, source, destination, dry_run)
    # A repository which a dry run would create does not exist to be read.
    refs = {} if created and dry_run else list_refs(git, destination.url, destination.config)
    plan = MirrorPlan.compare(source_refs, refs)
    if prune and refs and not source_refs:
        raise EmptySourceError(
            f"{source.shown} has no branches or tags; not deleting those of {destination.shown}"
        )
    if operation is Operation.MIGRATE and plan.delete:
        raise VerificationError(
            f"{destination.shown} has branches or tags which the source does not have, "
            f"such as {plan.delete[0]}"
        )
    set_default = created or operation is not Operation.CLONE
    # A host may choose another default branch at the first push.
    known = None if created else info

    if plan.changes(prune=prune):
        with local_mirror() as mirror:
            mirror.fetch(source.url, source.config)
            # What was fetched is what is pushed, should the source have moved.
            source_refs = mirror.refs()
            listed, plan = plan, MirrorPlan.compare(source_refs, refs)
            if prune:
                _refuse_more_deletions(source, listed, plan)
            if not force and (diverged := _diverged(mirror, plan, source_refs, refs)):
                raise DivergedError(diverged)
            if not dry_run:
                if plan.create or plan.update:
                    mirror.push(destination.url, destination.config, force=force)
                # A host refuses to delete its default branch: when the
                # source renamed its own, the new one is made the default
                # before the old one is deleted.
                if set_default:
                    _copy_default_branch(git, source, destination, known, source_refs)
                if prune and plan.delete:
                    mirror.push(destination.url, destination.config, force=True, prune=True)
    elif set_default and not dry_run:
        _copy_default_branch(git, source, destination, known, source_refs)

    to_set = None
    if set_default:
        exists = not (created and dry_run)
        to_set = _default_branch_to_set(git, source, destination, source_refs, exists)

    if operation is Operation.MIGRATE and not dry_run:
        if list_refs(git, destination.url, destination.config) != source_refs:
            raise VerificationError(
                f"{destination.shown} does not match {source.shown} after the push"
            )
    if archive_source and not dry_run:
        git.refuse_if_stopped()
        _logger.info("archiving %s", source.shown)
        try:
            source.host.archive_repository(source.ref)
        except ApiError as error:
            raise ArchiveError(str(error), error.status) from error
    return MirrorResult(
        operation,
        source.ref,
        destination.ref,
        plan=plan,
        created=created,
        pruned=prune and bool(plan.delete),
        archived=archive_source and not dry_run,
        dry_run=dry_run,
        default_branch_to_set=to_set,
    )
