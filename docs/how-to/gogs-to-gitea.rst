Move from Gogs to Gitea or Forgejo
==================================

This moves every repository of an organization or user from a Gogs server to
a Gitea or Forgejo server, over the network. Nothing changes on the Gogs
server.

**Branches and tags are all that is copied**, with the description and the
visibility of each repository. Issues, pull requests, wikis, releases, Git
LFS files, users, teams, webhooks and deploy keys are not.

1. Prepare the new server
-------------------------

Create the organization on the new server: an owner which does not exist is
not created for you.

Then create a token on each server, in the settings of your account:

* **Gogs**: its tokens have no scopes. Use an account which can see every
  repository to be moved.
* **Gitea or Forgejo**: write access to ``repository`` and ``organization``,
  and read access to ``user``. To move repositories into your own account
  instead of an organization, give write access to ``user`` as well.

.. code-block:: bash

   export GIT_MIRROR_SOURCE_TOKEN=...       # the Gogs token
   export GIT_MIRROR_DESTINATION_TOKEN=...  # the Gitea or Forgejo token

2. Preview
----------

Forgejo shares the API of Gitea, so the provider is ``gitea`` for both:

.. code-block:: bash

   git-mirror migrate --dry-run \
       --source gogs --source-url https://gogs.example.com \
       --destination gitea --destination-url https://git.example.com \
       --org my-org --all --sync-path ~/git-mirror

It reports one line for each repository and changes nothing on either
server::

   migrate my-org/api -> my-org/api: would be: repository created, 3 created, 0 updated

Check that no repository is missing from the list: Gogs shows only the
public repositories of another user. The preview does not notice a token
which may not write; that shows in the next step.

Add ``--destination-org new-name`` if the owner is named differently on the
new server.

3. Migrate
----------

Ask everyone to stop pushing, then run the same command without
``--dry-run``:

.. code-block:: bash

   git-mirror migrate \
       --source gogs --source-url https://gogs.example.com \
       --destination gitea --destination-url https://git.example.com \
       --org my-org --all --sync-path ~/git-mirror

A repository which fails does not stop the others, and the line after it
says what to do. Run the command again once that is done; what was already
moved is reported as ``up to date``.

Repeat it with another ``--org`` for each organization or user.

4. Check the result
-------------------

``migrate`` has already compared every branch and tag of the copy with the
source, and fails if one differs. What is left to look at:

* **The last line** says ``0 of N repositories failed``, where N is the
  number of repositories you expected.
* **The default branch** is copied. The exception is a repository on Gogs
  whose default branch does not exist, which is common: Gogs keeps
  ``master`` even if only ``main`` was ever pushed. The new server then
  chooses one itself, so look at those repositories.

5. Switch over
--------------

Gogs cannot archive a repository through its API, so ``--archive-source`` is
refused. Make the old repositories read-only by hand, or turn the server
off.

Everyone points their existing clones at the new address:

.. code-block:: bash

   git remote set-url origin https://git.example.com/my-org/api.git

The folder ``~/git-mirror`` can be deleted afterwards.
