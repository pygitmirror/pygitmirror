Maintenance Notes
=================

What was learned while building the package, written down so that it does
not have to be learned again.

Trying a host
-------------

What is known about each host, and what was verified against the real
service, is in :doc:`host-notes`. To try a host, with or without a token:

.. code-block:: python

   from pygitmirror import Git, RepositoryRef, make_host
   from pygitmirror.git import default_branch, list_refs

   host = make_host("github", token=None)  # or a token
   repository = RepositoryRef("git", "git")
   print(host.get_repository(repository))
   print(len(host.list_repositories("git")))
   url = host.repository_url(repository)
   print(default_branch(Git(), url, host.git_config()))
   print(len(list_refs(Git(), url, host.git_config())))

Use a repository made for the purpose when trying what changes a host.

git
---

* **Configuration in the environment needs git 2.31.**
  ``GIT_CONFIG_COUNT`` is what carries the token; older versions ignore it
  and the push fails for lack of credentials.
* ``git ls-remote --refs`` leaves out ``HEAD`` and the second line which an
  annotated tag has, with ``^{}`` at the end, so that a listing has one line
  per branch and tag.
* **A fetch with a URL and refspecs prunes** what matches the refspecs,
  as it does for a configured remote. No remote is needed.
* **A push of** ``refs/tags/*`` **with no tags** succeeds and does nothing.
* ``merge-base --is-ancestor`` exits with 1 when the answer is no and
  with 128 when it does not know a commit. Both mean that a branch cannot
  simply be moved forward.
* ``GIT_ALLOW_PROTOCOL`` **applies to local paths**, as the ``file``
  protocol. The tests use local paths, so they need ``file`` allowed.
* **git translates its messages.** ``Git`` sets ``LANGUAGE=en`` and
  ``LC_MESSAGES=C``, since the advice for failures is chosen by what git
  says. What a server says comes as the server wrote it.
* **git marks its object files read-only**, and Windows refuses to delete
  a read-only file. ``remove_tree`` makes such a file writable first.
  Deleting with errors ignored left the local mirrors in place on
  Windows, which only the Windows jobs of CI showed.
* **A fetch starts maintenance in the background**, which still changes
  files after the command has returned. Deleting the local mirror then
  failed now and then, at a lock file which was already gone, and left the
  mirror in place. ``LocalMirror.fetch`` sets ``gc.autoDetach=false``, so
  that git finishes first.
* **A bare repository lets its default branch be deleted** unless
  ``receive.denyDeleteCurrent`` is set. The hosts refuse, which the test of
  a renamed default branch imitates with that setting.

GitLab in a container
---------------------

``make check-gitlab`` runs it. What the script had to take into account:

* **It answers 502 while it starts**, which takes minutes, so the script
  waits up to ten for the sign-in page. ``docker logs`` of the container
  shows what it is doing. The image is several GB.
* **The port in** ``external_url`` **is the one it listens on** inside the
  container, so the same number is published.
* **A token is created by** ``gitlab-rails runner -``, which reads the Ruby
  code from its standard input: no token appears in a command.
* **The default branch is protected after the push has finished**, in a
  queue. The script waits for it before it relies on it.
* **The data of both servers is in memory**, mounted so that the hooks can
  be run. On a busy machine with a slow disk Gitea did not answer within a
  minute. GitLab took five minutes there either way.
* **The image declares volumes**, which stay behind unless the container is
  removed with ``--volumes``.

The standard library
--------------------

* ``urllib`` **follows redirects and keeps the headers**, the
  ``Authorization`` header included. ``_SameOriginRedirects`` stops at the
  border of the server; the response then has the status of the redirect,
  which the client reports as an error.
* ``logging.basicConfig(force=True)`` removes the handlers of the test
  runner. The command does not use it.

The page
--------

* **The pictures of the page** in ``docs/_static`` (``page-*.png``) were
  taken by hand in this way, at a width of 1280 and a scale of 1.5, in both
  themes, after the preview of a sync from Gitea to Forgejo with a few
  repositories. One picture is one section of the page, or two. The
  addresses and the folder were replaced by examples and the version was
  left out before the capture. Take all of them again when the look of the
  page changes; the README shows the dark ones.
* **The recording in the README**, ``docs/_static/page-demo.gif``, was made
  with Playwright at a width of 1000 and a scale of 1.5, in the dark theme:
  a clone of four small repositories from Gitea to Forgejo, in containers
  started as ``check_gitea.py`` does. It is a series of screenshots, each
  with its own duration, not a video, which keeps it sharp and near 1 MB.
  Pillow joined them with one palette of 96 colors and no dithering;
  ImageMagick ran out of memory. The pointer was drawn by the recording
  script, since a headless browser has none, and the addresses, the folder
  and the disk space were replaced by examples. Record it again when the
  look of the page changes.
* **To look at the page without a screen**, run a headless browser in a
  container (``chromedp/headless-shell``, with its debugging port
  published) and drive it over its debugging protocol: set the width and
  the color scheme, open the page, and capture a screenshot. Its own
  ``--screenshot`` option never returned, in a container and on macOS
  alike. The browser reaches a page on the machine as
  ``host.docker.internal``, which the page must be told to allow with
  ``--allow-host``.
* **The pictures for GitHub** are captured in the same way from
  ``docs/scripts/social_preview.html``, opened as a file; its first lines
  say at which sizes. Take them again when the logo changes, and upload
  them: GitHub has no request for either.
* **Scripts and styles are served with** ``no-cache``. With a lifetime, a
  browser kept running the scripts of the version before.
* **Setting a style from a script is allowed** by the content policy;
  a ``style`` attribute in the markup is not.
* **The modules of the page import each other by relative name**, such as
  ``./dom.js``, which the server serves from ``/static/``. A file in a
  subfolder would not be served.
* **The access key in a test is fixed**; in use it is random at each
  start, which logs every browser out. ``GIT_MIRROR_KEY`` fixes it.

The image
---------

* **It is about 65 MB of files**, half of them Python; Docker reports
  about 100 MB.
* **The version is given to the build as an argument**, since the git
  tags are not in the build context.
* **A version between releases has a plus sign**, which a tag of an image
  cannot have. Only releases are pushed.
* **ssh ignores** ``HOME`` and takes the home folder from ``/etc/passwd``.
  The settings of the image are therefore in ``/etc/ssh/ssh_config.d``.
  A key file named there may be missing without a message.
* **ssh checks the mode of a key only if the user who runs it owns it.** An
  unreadable key gives ``Load key ...: Permission denied``, followed by the
  refusal of the server, as a key which the server does not know does.
* **Inside a container** ``localhost`` **is the container.** A server on
  the machine is ``host.docker.internal``.

The workflows
-------------

* The docs show "development version" unless they are built from a release
  tag, which needs the tags: the ``Quality`` workflow and Read the Docs
  fetch the full history.
* **A job which gets no macOS runner fails** after 15 minutes, with "The job
  was not acquired by Runner of type hosted", before any step has run. It
  says nothing about the code; run it again.
* On Windows the jobs run ``make`` in bash, which the runners have.
* **A daily run which fails opens an issue**, one for each workflow, with
  links to the run and its failed jobs. A further failure is a comment on
  it, and the next daily run which passes closes it; a run which was
  canceled changes nothing. The workflow ``Report daily runs`` starts when
  the others have ended, and is the only one which may write issues. The
  issue is found by its title and its author, so do not rename it. A
  workflow which gets a schedule is added to its list, which a test checks.
* **A workflow started by** ``workflow_run`` **runs from** ``master`` only,
  so a change to it takes effect, and can be tried, after it is merged.
