"""The outcome of an operation on one repository."""

from dataclasses import dataclass, field
from typing import Any

from pygitmirror.errors import GitMirrorError, StoppedError
from pygitmirror.mirror._advice import advise
from pygitmirror.mirror.mirror_plan import MirrorPlan
from pygitmirror.mirror.operation import Operation
from pygitmirror.repository_ref import RepositoryRef


@dataclass(frozen=True)
class MirrorResult:
    """What an operation did, or would do, to one repository.

    :param operation: the operation
    :param source: the repository which was read
    :param destination: the repository which was written
    :param plan: how the destination differed from the source before the
        operation; without changes when it was up to date
    :param created: whether the destination repository was created, or
        would be in a dry run
    :param pruned: whether the branches and tags of ``plan.delete`` were
        deleted, or would be in a dry run
    :param archived: whether the source was archived
    :param dry_run: whether nothing was changed
    :param default_branch_to_set: the default branch of the source, when the
        destination has another one and its host cannot change it, so that
        the user has to; in a dry run also when that is not known yet
    :param error: why the operation failed, or ``None`` if it succeeded;
        set only by :meth:`~pygitmirror.mirror.mirror.Mirror.run`, as the
        other methods raise
    """

    operation: Operation
    source: RepositoryRef
    destination: RepositoryRef
    plan: MirrorPlan = field(default_factory=MirrorPlan)
    created: bool = False
    pruned: bool = False
    archived: bool = False
    dry_run: bool = False
    default_branch_to_set: str | None = None
    error: GitMirrorError | None = None

    @property
    def ok(self) -> bool:
        """Whether the operation succeeded."""
        return self.error is None

    @property
    def stopped(self) -> bool:
        """Whether the operation was stopped on request, which is no failure."""
        return isinstance(self.error, StoppedError)

    @property
    def changed(self) -> bool:
        """Whether anything was changed at the destination or the source."""
        if self.dry_run or not self.ok:
            return False
        return bool(self.created or self.archived or self.plan.changes(prune=self.pruned))

    @property
    def advice(self) -> str | None:
        """What went wrong and what to do, in plain words, for a failure.

        ``None`` for a success, and for an error whose own message already
        says it.
        """
        return None if self.error is None else advise(self.error)

    def to_dict(self) -> dict[str, Any]:
        """Return the result as plain data, for storing or sending it.

        :returns: the fields of the result, with the repositories as
            ``owner/name``, the error as its message with the advice for
            it, and the summary
        """
        return {
            "operation": self.operation.value,
            "source": self.source.path,
            "destination": self.destination.path,
            "plan": self.plan.to_dict(),
            "created": self.created,
            "pruned": self.pruned,
            "archived": self.archived,
            "dry_run": self.dry_run,
            "default_branch_to_set": self.default_branch_to_set,
            "ok": self.ok,
            "stopped": self.stopped,
            "changed": self.changed,
            "error": None if self.error is None else str(self.error),
            "advice": self.advice,
            "summary": self.summary(),
        }

    def summary(self) -> str:
        """Describe the outcome in one line.

        :returns: the operation, the two repositories and what happened
        """
        title = f"{self.operation} {self.source} -> {self.destination}"
        if self.error is not None:
            return f"{title}: {self.error}" if self.stopped else f"{title}: failed: {self.error}"
        plan = self.plan
        parts = []
        if self.created:
            parts.append("repository created")
        if plan.changes(prune=self.pruned):
            parts.append(f"{len(plan.create)} created, {len(plan.update)} updated")
            if self.pruned:
                parts[-1] += f", {len(plan.delete)} deleted"
        if self.archived:
            parts.append("source archived")
        outcome = ", ".join(parts) or "up to date"
        if self.dry_run and parts:
            outcome = f"would be: {outcome}"
        if self.default_branch_to_set is not None:
            # What a repository which does not exist yet will have is not known.
            verb = "may have" if self.dry_run and self.created else "has"
            outcome += (
                f"; the default branch {verb} to be set to {self.default_branch_to_set} "
                "by hand on the server"
            )
        return f"{title}: {outcome}"
