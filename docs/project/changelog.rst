Changelog
=========

All notable changes to ``pygitmirror``, most recent first, with one page
per minor version.

Changes which are merged and not released yet are listed here, under a
heading "Unreleased". At a release they move to the page of their version.

Unreleased
----------

Fixed
~~~~~

* A local mirror is deleted reliably. git could still be tidying it up in
  the background after the fetch, and a part of it was then left on the
  disk.

Project
~~~~~~~

* The tests on macOS are in an optional workflow of their own, so that a
  missing runner no longer fails ``Tests``.

Versions
--------

.. toctree::
   :maxdepth: 1

   changelog/0.2
   changelog/0.1
   changelog/0.0
