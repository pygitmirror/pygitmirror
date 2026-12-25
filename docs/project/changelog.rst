Changelog
=========

All notable changes to ``pygitmirror``, most recent first, with one page
per minor version.

Changes which are merged and not released yet are listed here, under a
heading "Unreleased". At a release they move to the page of their version.

Unreleased
----------

Added
~~~~~

* The README shows the page at work, and says when another tool is the
  better choice.
* The package is found on PyPI under Forgejo, Codeberg, backup and
  self-hosted as well.
* **The page can stop a running job.** The git command in work is ended, and
  the repositories which were not completed are shown as stopped, not failed.
* **The page shows progress**: the step of git and its percentage, for the
  repository in work.
* **The page remembers the servers** and the two owners in the browser. A
  token is never kept, nor an address with credentials in it. "Forget the
  servers" deletes them and empties the forms.
* **The page shows the size** of the chosen repositories, and warns when they
  need more space than is free.
* **The command and the page can share a folder of local copies.** A copy is
  locked while an operation uses it; another one on the same repository fails
  at once and says to run it again.
* **Git over SSH in the image**: mount a folder with a key and the known
  hosts at ``/ssh``. A server which is not in the known hosts is refused.
* A request which a host refuses because of a limit is sent again after the
  time the host asks for, up to three times and within five minutes. Stopping
  a job ends the wait, and the request is not sent.
* A failed SSH connection says what to do.
* **The command warns about a missing token**, once for each host with an
  API: it reads anonymously and sees public repositories only.
* How-to guides: moving from Gogs, from Gitea and from GitHub, and a nightly
  backup.
* In the library: ``Watch`` with ``Git.watched()``, ``StoppedError``,
  ``MirrorResult.stopped``, ``MirrorInUseError``, ``RateLimitPolicy``,
  ``RepositoryInfo.size`` and ``ArchiveError``.
* ``make check-gitlab`` copies between the groups of a real GitLab server, and
  to Gitea and back. A workflow runs it every week.
* A daily run of a workflow which fails opens an issue, and a later one which
  passes closes it.

Changed
~~~~~~~

* The tools which build the documentation need Python 3.13 or newer, so that
  the lock file holds no docutils with a known vulnerability. The package
  still needs 3.11.
* Interrupting or terminating ``git-mirror serve`` stops its running job.

Fixed
~~~~~

* The command says what to do when the repositories of an owner cannot be
  listed, and when the token may not archive the source.
* **A token could reach the log.** Forgejo repeats a token which it refuses,
  and the error message passed that on. It is now hidden in what a server
  or git says.
* **A sync could delete too much.** When the source lost branches or tags
  between its listing and the download, they were deleted at the destination
  as well, although the source still had them when it was listed. The sync
  now fails and changes nothing.
* Two pages on one machine no longer lock each other out: the cookie of the
  access key has the port in its name. Open the link of the server again.
* The page drops a client which does not finish its request, and refuses a
  body in chunks.
* A token which stands in a URL in place of a user name is hidden as well.
* The name of an owner is checked before it becomes part of a URL.
* A token with a line end, as from a file, works; it was refused with an
  error which showed it.
* The error of a git command which took too long no longer carries the
  password of a URL in its cause.
* The documentation of the token scopes for Gitea and Forgejo: creating a
  repository needs write access to ``organization``, and for one of the
  account to ``user`` as well.
* Measuring the local copies no longer fails when git deletes a file in them
  meanwhile.

Versions
--------

.. toctree::
   :maxdepth: 1

   changelog/0.2
   changelog/0.1
   changelog/0.0
