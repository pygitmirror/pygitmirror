Move from GitHub to Gitea or Forgejo
====================================

.. note::

   Copying from GitHub with a token has not been verified against the real
   service yet, only reading public repositories without one: run the
   preview first, and look at the result before you rely on it.

**Branches and tags are all that is copied**, with the description, the
visibility and the default branch of each repository. Issues, pull requests,
wikis, releases and Git LFS files are not. If you need those, look at the
migration which Gitea and Forgejo have built in: it is started on the new
server, for one repository at a time.

1. Create the tokens
--------------------

Create the organization on the new server first. Then:

* **GitHub**: a fine-grained token of the organization with read access to
  "Contents" and "Metadata", for all repositories. An organization may have
  to approve it.
* **Gitea or Forgejo**: write access to ``repository`` and ``organization``,
  and read access to ``user``.

.. code-block:: bash

   export GIT_MIRROR_SOURCE_TOKEN=...       # the GitHub token
   export GIT_MIRROR_DESTINATION_TOKEN=...  # the Gitea or Forgejo token

2. Preview
----------

.. code-block:: bash

   git-mirror migrate --dry-run \
       --source github \
       --destination gitea --destination-url https://git.example.com \
       --org my-org --all --sync-path ~/git-mirror

Compare the list with the repositories you see on GitHub. A private
repository which is missing means that the token may not read it.

3. Migrate one, then all
------------------------

Start with a single repository and look at it on the new server:

.. code-block:: bash

   git-mirror migrate \
       --source github \
       --destination gitea --destination-url https://git.example.com \
       --org my-org --repo api --sync-path ~/git-mirror

Then run it with ``--all`` instead of ``--repo api``. ``migrate`` compares
every branch and tag of the copy with the source, never overwrites anything,
and can be run again after a failure.

``--archive-source`` makes the repositories on GitHub read-only once their
copy was checked. The token then needs write access to "Administration" as
well. Use it last, when you are content with the copies.

To keep using GitHub and only hold a copy, see :doc:`nightly-backup`.
