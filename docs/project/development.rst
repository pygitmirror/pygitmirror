Development
===========

``pygitmirror`` is developed on
`GitHub <https://github.com/pygitmirror/pygitmirror>`_. Bug reports, feature
requests and pull requests are welcome, in particular for further hosts.

Setting up
----------

The project is managed with `uv <https://docs.astral.sh/uv/>`_, and the
common tasks are ``make`` targets. git 2.31 or newer is needed to run the
tests.

.. code-block:: bash

   git clone https://github.com/pygitmirror/pygitmirror.git
   cd pygitmirror
   make install

``make install`` creates a virtual environment in ``.venv`` with the package
and all development tools, exactly as pinned in ``uv.lock``. The tools
which build the documentation need Python 3.13 or newer; the package and
its tests run on 3.11 as well.

Make targets
------------

Run ``make`` without arguments to list the targets.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Target
     - Description
   * - ``make install``
     - create the virtual environment and install all dependencies
   * - ``make install-test``
     - install the package with what the tests need only
   * - ``make install-latest``
     - install what the tests need in its newest versions, ignoring
       ``uv.lock``
   * - ``make lint``
     - check the code style and formatting with ``ruff``
   * - ``make format``
     - format the code and apply the safe lint fixes
   * - ``make typecheck``
     - check the types with ``mypy``
   * - ``make test``
     - run the tests
   * - ``make coverage``
     - run the tests in parallel with a coverage report
   * - ``make check``
     - run every check that CI runs
   * - ``make docs``
     - build this documentation, treating warnings as errors
   * - ``make docs-live``
     - serve the documentation and rebuild it on changes
   * - ``make docs-images``
     - regenerate the diagrams shown in the documentation
   * - ``make version``
     - show the version derived from the git tags
   * - ``make build``
     - build the source distribution and the wheel
   * - ``make check-release TAG=v1.2.3``
     - check that the built distributions have the version of a tag
   * - ``make publish``
     - upload the built distributions to PyPI
   * - ``make serve``
     - serve the page on this machine, on port 47427 so that the default
       port stays free
   * - ``make check-gitea``
     - copy between two real Gitea servers in containers, with tokens
   * - ``make check-forgejo``
     - the same with two Forgejo servers
   * - ``make check-gitea-forgejo``
     - from a Gitea to a Forgejo server, and back
   * - ``make check-gogs``
     - from a Gogs to a Gitea server, and back
   * - ``make check-gitlab``
     - between the groups of a real GitLab server, and to Gitea and back;
       takes some minutes and 4 GB of memory
   * - ``make docker-build``
     - build the image of the page for this machine
   * - ``make docker-check``
     - check that the built image starts, is locked down, and copies over
       SSH from a server in a second container
   * - ``make docker-publish``
     - build the image for both architectures and push it
   * - ``make report-daily-run``
     - open, update or close the issue of a daily run; only the workflow
       ``Report daily runs`` calls it, since it writes to GitHub
   * - ``make clean``
     - remove build, test and cache artifacts

Layout
------

.. code-block:: text

   src/pygitmirror/
       git/        running git, the local mirror
       hosts/      one class per service, and the API client
       mirror/     the operations, their plan and result
       config/     settings from a file and from options
       cli/        the git-mirror command
       web/        the page: its server, its jobs, and static/ with its files
       errors.py   the exceptions
   tests/          the same layout, helpers.py, and workflows/ for the scripts of CI
   docs/           this documentation; scripts/ draws its diagrams

:doc:`design` explains how the parts work together and how to add a host,
:doc:`ui-design` how the page looks, and :doc:`security` what protects it.

Code style
----------

* American English in code, comments, documentation and commit messages.
* One public class per module, named after it in snake case. Modules of
  helper functions start with an underscore.
* No file has more than 300 lines, whatever it holds; a test checks every
  file which is written by hand.
* ``ruff`` for lint and format, ``mypy`` in strict mode.
* Every public module, class, method and function has a docstring with
  Sphinx field lists (``:param name:``, ``:returns:``, ``:raises Error:``).
  Types are in the hints, not in the docstrings.
* An overriding method is marked with ``override`` from
  ``pygitmirror._compat`` and inherits its docstring.

Tests
-----

The tests need no network and no account.

* **git is real.** Tests of ``git`` and ``mirror`` create repositories in
  a temporary folder and run the git executable on them; ``Workshop`` in
  ``tests/helpers.py`` makes a source with commits. Do not replace git
  with a stand-in: what git does is what is being tested.
* **The APIs are stand-ins.** ``FakeTransport`` answers the requests of a
  host from a table and records them. ``FolderHost`` is a host with an API
  whose repositories are folders, for testing the operations which create
  and archive.

* **The page's server is called directly.** ``Client`` in
  ``tests/web/conftest.py`` sends requests to ``WebApp.handle`` as the page
  does. Every protection has a test which shows it refusing.

* **One check uses real servers.** ``make check-gitea`` and the targets
  next to it start two servers in containers and run clone, sync and
  migrate between them with tokens. ``.github/scripts/check_gitea.py``
  takes any pair of ``gitea``, ``forgejo`` and ``gogs``. It needs Docker
  and is not part of ``make check``. ``make check-gitlab`` does the same
  with GitLab, in ``.github/scripts/check_gitlab.py``.

A change to a host should be tried against the real service as well; say
in the pull request what was tried, and record it in :doc:`host-notes`.
:doc:`maintenance` has a script for it.

Versions and releases
---------------------

The version is not written in any file. It is read from the git tag when
the package is built: the tag ``v0.2.0`` gives the version ``0.2.0``.

To release:

1. In a pull request, move the "Unreleased" section of the changelog to the
   page of its minor version in ``docs/project/changelog/``, under a
   heading with the version and its date.
2. After it is merged, create a GitHub release on ``master`` with the tag
   ``vX.Y.Z``.

Publishing the release runs the ``Publish`` workflow, which builds the
distributions, checks that their version is that of the tag, and uploads
them to PyPI through trusted publishing.

Continuous integration
----------------------

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Workflow
     - What it does
   * - ``Tests``
     - runs the tests on Linux and Windows with Python 3.11 to 3.14, on
       every pull request and daily; the daily run also tests with the
       newest versions of the tools
   * - ``Tests on macOS``
     - runs the tests with Python 3.11 and 3.14, on every pull request and
       daily; it is optional, since macOS runners are scarce, so look at its
       result when a change may behave differently there
   * - ``Quality``
     - runs ``ruff`` and ``mypy`` and builds the documentation
   * - ``CodeQL``
     - scans the Python code and the workflows for vulnerabilities
   * - ``Docker``
     - builds the image and checks that it runs, copies between real
       Gitea, Forgejo and Gogs servers, and pushes the image at a release
   * - ``GitLab``
     - copies between the groups of a real GitLab server, and to Gitea and
       back, every week and when started by hand
   * - ``Publish``
     - uploads a release to PyPI
   * - ``Report daily runs``
     - opens an issue when a daily run of another workflow fails, and
       closes it when a later one passes; see :doc:`maintenance`

The workflows call make targets only, so that what CI runs can be run
locally in the same way.
