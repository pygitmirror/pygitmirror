Move an organization from Gitea to Forgejo
==========================================

This moves all repositories of an organization between two servers, and
makes the old ones read-only at the end. It works the same in the other
direction, and between two servers of the same kind: Forgejo shares the API
of Gitea, so the provider is ``gitea`` for both.

**Branches and tags are all that is copied**, with the description, the
visibility and the default branch of each repository. Issues, pull requests,
wikis, releases, Git LFS files, teams and webhooks are not.

1. Prepare
----------

Create the organization on the new server, and a token on each server:

* **The old server**: write access to ``repository``, which archiving needs,
  and read access to ``organization`` and ``user``.
* **The new server**: write access to ``repository`` and ``organization``,
  and read access to ``user``.

.. code-block:: bash

   export GIT_MIRROR_SOURCE_TOKEN=...       # of the old server
   export GIT_MIRROR_DESTINATION_TOKEN=...  # of the new server

2. Preview, then copy ahead of time
-----------------------------------

.. code-block:: bash

   git-mirror sync --dry-run \
       --source gitea --source-url https://old.example.com \
       --destination gitea --destination-url https://new.example.com \
       --org my-org --all --sync-path ~/git-mirror

Run it again without ``--dry-run`` to copy, while everyone keeps working on
the old server. Repeat it as often as you like: only what is new is
transferred, so the last step is short.

.. warning::

   ``sync`` makes the new server equal to the old one: it overwrites and
   deletes what differs there. Nobody should push to the new server yet.

3. Switch over
--------------

Ask everyone to stop pushing. Run the ``sync`` a last time, then let
``migrate`` check every branch and tag and archive the old repositories:

.. code-block:: bash

   git-mirror sync \
       --source gitea --source-url https://old.example.com \
       --destination gitea --destination-url https://new.example.com \
       --org my-org --all --sync-path ~/git-mirror

   git-mirror migrate --archive-source \
       --source gitea --source-url https://old.example.com \
       --destination gitea --destination-url https://new.example.com \
       --org my-org --all --sync-path ~/git-mirror

A repository is archived only after its copy was found to be equal::

   migrate my-org/api -> my-org/api: source archived

Without the last ``sync``, ``migrate`` refuses a repository in which a
branch was deleted or rewritten since the first copy, because it never
overwrites or deletes.

An archived repository can still be read, and can be unarchived in its
settings. Leave ``--archive-source`` out to keep the old ones writable.

4. Afterwards
-------------

Everyone points their existing clones at the new address:

.. code-block:: bash

   git remote set-url origin https://new.example.com/my-org/api.git

Variations
----------

* **Another name on the new server**: add ``--destination-org new-name``.
* **Your own account instead of an organization**: give its name to
  ``--org``. The token of the new server then needs write access to
  ``user`` as well.
* **A few repositories only**: ``--repo api web`` instead of ``--all``.
