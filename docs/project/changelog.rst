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

* A push which GitHub refuses because of a workflow file, a secret, a rule,
  its size or single sign-on says what to do, as does a limit on requests.

Fixed
~~~~~

* A destination which was renamed on its server is refused. GitHub and
  GitLab answer under the old name too, so a sync to it would have
  overwritten a repository which the user did not name.

Versions
--------

.. toctree::
   :maxdepth: 1

   changelog/0.2
   changelog/0.1
   changelog/0.0
