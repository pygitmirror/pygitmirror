pygitmirror
===========

|tests| |docs| |pypi| |pyversions| |weekly| |monthly| |total| |license|

.. |tests| image:: https://github.com/pygitmirror/pygitmirror/actions/workflows/tests.yml/badge.svg
    :target: https://github.com/pygitmirror/pygitmirror/actions/workflows/tests.yml
    :alt: Tests

.. |docs| image:: https://readthedocs.org/projects/pygitmirror/badge/?version=latest
    :target: https://pygitmirror.readthedocs.io/
    :alt: Documentation

.. |pypi| image:: https://img.shields.io/pypi/v/pygitmirror
    :target: https://pypi.org/project/pygitmirror/
    :alt: PyPI version

.. |pyversions| image:: https://img.shields.io/pypi/pyversions/pygitmirror
    :target: https://pypi.org/project/pygitmirror/
    :alt: Python versions

.. |weekly| image:: https://img.shields.io/pypi/dw/pygitmirror?label=downloads%2Fweek
    :target: https://pypistats.org/packages/pygitmirror
    :alt: Weekly downloads

.. |monthly| image:: https://img.shields.io/pypi/dm/pygitmirror?label=downloads%2Fmonth
    :target: https://pypistats.org/packages/pygitmirror
    :alt: Monthly downloads

.. |total| image:: https://img.shields.io/pepy/dt/pygitmirror?label=total%20downloads
    :target: https://pepy.tech/projects/pygitmirror
    :alt: Total downloads

.. |license| image:: https://img.shields.io/pypi/l/pygitmirror
    :target: https://github.com/pygitmirror/pygitmirror/blob/master/LICENSE
    :alt: License

``pygitmirror`` copies git repositories from one host to another: GitHub,
GitLab, Gitea, Gogs, Bitbucket, or any git server. It is a command, ``git-mirror``,
a :doc:`page <guide/web>` which runs on your own machine, and a Python
library with the same abilities.

.. code-block:: bash

   export GIT_MIRROR_SOURCE_TOKEN=...       # a GitHub token
   export GIT_MIRROR_DESTINATION_TOKEN=...  # a Gitea token

   git-mirror sync --source github \
       --destination gitea --destination-url https://git.example.com \
       --org my-org --all

.. image:: /_static/overview-light.svg
   :class: only-light
   :width: 100%
   :alt: The source is fetched into a local mirror, which is pushed to the destination; the APIs of the two hosts read and create the repositories

.. image:: /_static/overview-dark.svg
   :class: only-dark
   :width: 100%
   :alt: The source is fetched into a local mirror, which is pushed to the destination; the APIs of the two hosts read and create the repositories

It does three things, which differ in what they may change at the
destination:

* **clone** copies the branches and tags which the destination does not
  have, and never overwrites or deletes anything there
* **sync** makes the destination equal to the source, run after run
* **migrate** clones, checks that the copy is complete, and can archive the
  source

All three create the destination repository when it is missing, with the
description and the visibility of the source. See :doc:`guide/operations`.

Only branches and tags are copied. Issues, pull requests, wikis and Git LFS
files are not; the :doc:`project/roadmap` says when they come.

``git-mirror serve`` serves the same operations as a page on your own machine;
:doc:`guide/web` shows it step by step.

.. image:: /_static/page-hero-light.png
   :class: only-light
   :width: 100%
   :alt: The top of the page: a headline, and commits traveling from the source through the local mirror to the destination

.. image:: /_static/page-hero-dark.png
   :class: only-dark
   :width: 100%
   :alt: The top of the page: a headline, and commits traveling from the source through the local mirror to the destination

The package has no dependencies: it runs the ``git`` executable and uses the
standard library for the APIs of the hosts. Tokens are read from the
environment and are never written to a file, a URL or a command line.

``pygitmirror`` is maintained by `Bassem Girgis <https://girgis.me>`_.

.. toctree::
   :maxdepth: 2
   :caption: Getting started

   getting-started/installation
   getting-started/quickstart

.. toctree::
   :maxdepth: 2
   :caption: User guide

   guide/operations
   guide/hosts
   guide/command-line
   guide/web
   guide/web-docker
   guide/library

.. toctree::
   :maxdepth: 2
   :caption: How-to guides

   how-to/index

.. toctree::
   :maxdepth: 2
   :caption: Reference

   reference/index

.. toctree::
   :maxdepth: 2
   :caption: Project

   project/design
   project/ui-design
   project/security
   project/host-notes
   project/decisions
   project/roadmap
   project/changelog
   project/development
   project/maintenance
   project/license

Indices
-------

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
