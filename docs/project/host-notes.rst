Host Notes
==========

What is known about each host: how it authenticates, what it limits, what
it refuses, and what has been tried against the real service. Read the
section of a host before working on it, and add to it what you learn.

Every statement here is marked by how it is known:

* **verified**: tried against the real service, with the date
* **documented**: taken from the documentation of the host, not tried
* **reported**: how other tools handle it, or common knowledge; to be
  checked when the host's turn comes

All hosts
---------

* Hosts keep references of their own which they refuse in a push:
  ``refs/pull/*`` on GitHub and Gitea, ``refs/merge-requests/*``,
  ``refs/keep-around/*`` and ``refs/pipelines/*`` on GitLab,
  ``refs/pull-requests/*`` on Bitbucket Data Center. This is why only
  ``refs/heads/*`` and ``refs/tags/*`` are copied. (reported)
* A host refuses to delete its default branch, so a sync sets the new
  default before it deletes the old one. (reported)
* A push to an archived repository is refused. (reported)
* **A renamed repository answers under its old name**, for the API and for
  git. The API gives the new name in its answer, so an operation refuses a
  destination whose name differs from the one which was asked for. A plain
  git server cannot be checked like this. (verified 2026-12-16 for reading
  on github.com and gitlab.com)
* **A limit on requests** is answered with 429, on GitHub also with 403.
  ``RateLimitPolicy`` reads ``Retry-After``, as seconds or as a date, and
  then the headers named below for each host. Nothing about it was tried
  against a real service: the tests use stand-ins.
* ``git ls-remote --symref`` gives the default branch on every server,
  without the API. (verified 2026-11-25 on github.com, gitlab.com,
  gitea.com and bitbucket.org)

Gitea and Forgejo
-----------------

Offered in the page. Forgejo shares the API.

* API at ``/api/v1``; the token is sent as ``Authorization: token …``.
  (documented)
* For git over HTTPS the token is the password, with any user name.
  (documented)
* Reading a repository and listing an organization, over two pages, work
  without a token. (verified 2026-11-25 on gitea.com)
* A page has at most 50 items unless the server is configured otherwise;
  the next page is named by the ``Link`` header. (verified 2026-11-25)
* Organizations and users are different owners: a repository is created
  below ``/orgs/{name}`` or below ``/user``. (documented)
* A server can be set to create a repository on the first push to it.
  This is not relied on. (reported)
* Gitea can mirror by itself: its migration API creates a repository
  which pulls from another server on a schedule, and it can carry issues
  and pull requests from some hosts. Tools which copy only into Gitea use
  it. It is not used here, since it works in one direction and for one
  kind of destination. Worth revisiting when issues are added. (reported)
* Neither project documents a limit on API requests in its list of settings
  (documented: https://docs.gitea.com/administration/config-cheat-sheet and
  https://forgejo.org/docs/latest/admin/config-cheat-sheet/). A proxy in
  front of a server can still answer 429.
* With a token, against two servers of version 28.4 in containers
  (verified 2026-11-25, and by ``make check-gitea`` on every pull
  request): creating a repository in an organization and for the account;
  listing both, private repositories included; pushing over HTTP; clone,
  sync and migrate between the servers, with the description, the
  visibility and the default branch carried over; following a renamed
  default branch; archiving the source; and that a private repository is
  hidden without a token.
* **Creating a repository needs more than the ``repository`` scope**: write
  access to ``organization``, and for a repository of the account also to
  ``user``, because the package asks for an organization of that name first.
  Reading, listing included, needs read access to the three, and archiving
  write access to ``repository``. (verified 2026-12-25 with Gitea 28.4 and
  Forgejo 17.0.3)
* The same between two Forgejo servers of version 17.0.3. (verified
  2026-12-16, and by ``make check-forgejo`` on every pull request)
* **A server notices a push after git has finished**, in a queue. At the
  first push to a repository it chooses the default branch itself:
  ``main`` if there is one. On Forgejo this replaces a default branch
  which was set through the API until then, although the API had accepted
  it. The repository is reported as ``empty`` until this is done, about a
  second, so ``GiteaHost`` waits for that before it sets the default
  branch. Gitea 28.4 kept the branch which was set. (verified 2026-12-16)
* Forgejo publishes its image on ``codeberg.org`` without a ``latest``
  tag, so the check names a major version. Raise it when a new one is
  released. (verified 2026-12-16)
* Between Gitea servers also through the page running in its image, with the servers
  reached by their container names. (verified 2026-11-25)
* An organization or user which does not exist is not created: the
  destination owner must exist. (verified 2026-11-25)
* ``size`` of a repository is in KiB: a push of 5 MB of random data to
  Gitea 28.4 gives 4908, about a second after git has finished; until then,
  and for an empty repository, it is 23. (verified 2026-12-25) The size
  includes the Git LFS files, which are not copied. Forgejo converts the
  size in the same way. (from the source code of both, not tried)
* From Gitea 28.4 to Forgejo 17.0.3 and back, with the same checks.
  (verified 2026-12-16, and by ``make check-gitea-forgejo`` on every pull
  request)
* **Codeberg** runs Forgejo, and **gitea.com** runs Gitea. Without a
  token, over HTTPS: reading and listing for organizations and users, and
  migrating a public repository of each to Gitea and to Gogs in
  containers, with equal branches and tags. (verified 2026-12-16)
* **Not verified:** git over SSH, a token sent over HTTPS, and writing to
  Codeberg or gitea.com, which needs an account there.

Gogs
----

Offered in the page. Gitea began as a copy of Gogs, and the two APIs have
grown apart since. Everything here is about version 0.14.4 in a container.

* API at ``/api/v1``; the token is sent as ``Authorization: token …``. For
  git over HTTP it is the password, with any user name. Tokens have no
  scopes. (verified 2026-12-16)
* A repository is created below ``/org/{name}/repos``, in the singular, or
  ``/user/repos``. For an owner which does not exist, and for a name which
  is taken, the answer is 500, so ``GogsHost`` asks for the owner first.
  (verified 2026-12-16)
* Lists need a token, have no pages, and the one of the account has the
  repositories shared with it too. (verified 2026-12-16) Of another user it
  has the public ones only. (from its source code, not tried)
* **No request changes a repository**: the default branch cannot be set,
  nor a repository archived. (verified 2026-12-16)
* **A new repository has the default branch of the server**, ``master``
  unless ``DEFAULT_BRANCH`` is set, whatever is pushed to it. If there is
  no such branch, ``HEAD`` names one which does not exist. Deleting the
  default branch is refused by git. (verified 2026-12-16)
* There is no request for the version. (verified 2026-12-16)
* ``size`` of a repository is in bytes, unlike in Gitea: 5013504 after a
  push of 5 MB of random data. (verified 2026-12-25)
* Clone, sync and migrate from Gogs to Gogs, Gitea and Forgejo, and from
  Gitea and Forgejo to Gogs, with tokens; from Gitea also through the
  page. (verified 2026-12-16; with Gitea, both ways, by ``make
  check-gogs`` on every pull request)
* **Not verified:** git over SSH, a server behind HTTPS, and versions
  before 0.14.

GitHub
------

In the library and the command; not offered in the page yet.

* API at ``api.github.com``, or ``/api/v3`` on GitHub Enterprise Server.
  (documented)
* For git over HTTPS the user name is ``x-access-token`` and the token is
  the password. (documented)
* Reading a repository, listing an organization and a user, and git over
  HTTPS work without a token. (verified 2026-11-25)
* Without a token the API allows 60 requests an hour; with one, 5,000.
  (documented)
* A push with a file over 100 MB is refused, and a single push is limited
  in size; tools push large repositories in several parts. (documented,
  and reported)
* A push which contains something that looks like a secret can be refused
  by push protection. (documented)
* A push over 2 GB is refused. (documented)
* Writing files below ``.github/workflows`` needs the ``workflow`` scope, or
  the "Workflows" permission of a fine-grained token. Creating, setting the
  default branch and archiving need "Administration", pushing "Contents",
  each with write access. (documented)
* A fine-grained token has one owner: it cannot reach an organization and
  the account at once, and an organization may have to approve it.
  (documented)
* Creating is limited to about 80 requests a minute and 500 an hour. A
  limit answers with 403 or 429. (documented)
* When ``x-ratelimit-remaining`` is 0, the limit ends at
  ``x-ratelimit-reset``, in seconds since 1970. A secondary limit says so
  in its message and may send ``retry-after`` in seconds; without either
  header, wait a minute, and longer each time. (documented:
  https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
* An Enterprise Server has no limit on requests by default. (documented)
* ``size`` of a repository is in kilobytes and calculated every hour.
  (documented) It is read as KiB, which is not checked.
* **Not verified:** anything with a token.

GitLab
------

Offered in the page.

* API at ``/api/v4``; a project is named by its path with the slashes
  encoded. (verified 2026-11-25 for reading)
* For git over HTTPS the user name is ``oauth2``. (documented)
* Owners are groups, which nest, or users; both are namespaces, and a
  project is created with the number of its namespace. (documented)
* The default branch of a new project is protected against forced pushes,
  so a sync of rewritten history is refused until that is allowed.
  (documented)
* The visibility "internal" has no counterpart elsewhere and is copied as
  private. (documented)
* A limit answers 429 with ``Retry-After`` in seconds and
  ``RateLimit-Reset`` in seconds since 1970. Limits of the application,
  such as on creating, are not counted by these headers, so a 429 can come
  while ``RateLimit-Remaining`` is above 0. (documented:
  https://docs.gitlab.com/administration/settings/user_and_ip_rate_limits/)
* The size is ``statistics.repository_size``, in bytes. It is given with
  ``statistics=true`` to a token with at least the Reporter role, for one
  project and for the projects of a user. The list of a group's projects
  has no such parameter, so the sizes of a group are unknown here.
  (documented, not tried)
* A deleted project may be kept for some days, during which its path is
  taken. (reported)
* With a token, against a self-managed server of the Community Edition
  in a container (verified 2026-11-25, by hand): creating a project in a
  nested group and for the user; listing a group, without the projects of
  its subgroups, and a user, private projects included; pushing over HTTP
  with ``oauth2`` as the user name; clone and sync to and from Gitea, and
  from group to group on one server; setting the default branch;
  migrating with the source archived; and "internal" read as private.
* A sync which rewrites the default branch of a GitLab destination is
  refused: "You are not allowed to force push code to a protected branch".
  (verified 2026-11-25) Until the package can lift that protection, allow
  forced pushes for the branch in the settings of the project.
* A group which does not exist is not created. (verified 2026-11-25)
* **Not verified:** gitlab.com itself with a token, group and project
  access tokens, the token of a user who is not an administrator, and git
  over SSH.
* ``make check-gitlab`` repeats the check in a container, and a workflow runs
  it every week. (verified 2026-12-25 with version 19.7.0)

Bitbucket Cloud
---------------

In the library and the command; not offered in the page yet.

* API at ``api.bitbucket.org/2.0``; owners are workspaces and names are
  slugs in lower case. (documented)
* Lists are objects with ``values`` and the address of the ``next`` page.
  (verified 2026-11-25 for the first page; the second timed out)
* Access tokens of a workspace, project or repository are sent as bearer
  tokens, with ``x-token-auth`` as the user name for git. API tokens and
  app passwords of a user need the user's name. (documented)
* A repository cannot be archived. (documented)
* Requests are limited over a rolling hour. The documentation names neither
  the status of a refusal nor a header with the time to wait, so a 429 is
  waited for a minute, then two. (documented:
  https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/)
* A repository has a ``size``, whose unit the description of the API does
  not give. (documented) It is read as bytes. (reported)
* Whether a ``PUT`` with only ``mainbranch`` changes the default branch
  and nothing else is not known. (to be tried)
* **Not verified:** anything with a token.

Plain git servers
-----------------

* Any server which git can reach, with nothing but git: no listing, no
  creating, no settings.
* The tests copy between bare repositories in folders, which is the same
  code with the ``file`` transport. (verified by the tests)
* A bare repository lets its default branch be deleted unless
  ``receive.denyDeleteCurrent`` is set.
