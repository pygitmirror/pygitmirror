Back up an organization every night
===================================

This keeps a copy of every repository of an organization on your own Gitea
or Forgejo server. ``git-mirror`` has no schedule of its own: ``cron`` or a
systemd timer starts it. The example reads an organization on Codeberg,
which runs Forgejo.

**It backs up branches and tags, and nothing else**: no issues, pull
requests, wikis, releases or Git LFS files.

1. Store the tokens
-------------------

Create the organization ``backup`` on your server. The token for the source
needs read access to ``repository``, ``organization`` and ``user`` only, so
the backup can never change the source. The token for your server needs write
access to ``repository`` and ``organization``, and read access to ``user``.
For another service, see :doc:`/guide/hosts`.

Put them in a file which only you can read:

.. code-block:: bash

   mkdir -p ~/.config/git-mirror
   install -m 600 /dev/null ~/.config/git-mirror/tokens
   "${EDITOR:-nano}" ~/.config/git-mirror/tokens

with one token on each line, without quotes or spaces:

.. code-block:: text

   GIT_MIRROR_SOURCE_TOKEN=...
   GIT_MIRROR_DESTINATION_TOKEN=...

2. Write the settings
---------------------

Save this as ``~/.config/git-mirror/backup.json``:

.. code-block:: text

   {
     "sync_path": "~/.cache/git-mirror-backup",
     "source": {
       "provider": "gitea",
       "url": "https://codeberg.org",
       "token_env": "GIT_MIRROR_SOURCE_TOKEN"
     },
     "destination": {
       "provider": "gitea",
       "url": "https://git.example.com",
       "token_env": "GIT_MIRROR_DESTINATION_TOKEN"
     },
     "repos": { "my-org": "*" },
     "owners": { "my-org": "backup" },
     // Keep branches and tags which were deleted at the source.
     "prune": false
   }

Keep both ``token_env`` lines, although they name the default variables: with
them a missing token is an error. Without them the source is read without a
token, which skips the private repositories and still reports success.

``"*"`` is read again in every run, so new repositories are included. The
folder of ``sync_path`` makes the next run fast, and can be deleted at any
time.

.. _what-a-backup-keeps:

What the backup keeps
---------------------

Without ``"prune": false``, or the option ``--no-prune``, a sync deletes
every branch and tag which is gone from the source, so a branch deleted by
mistake is gone from the backup the next night.

.. warning::

   Even with ``"prune": false`` a sync overwrites. When a branch is rewritten
   at the source with a forced push, the backup follows, and the old commits
   are lost there too.

To refuse that, run ``clone`` instead of ``sync`` below. It never overwrites:
a repository with a rewritten branch or a moved tag fails, is not updated any
further, and waits for you to decide.

A repository which is deleted at the source stays in the backup either way.

3. Try it
---------

.. code-block:: bash

   set -a; . ~/.config/git-mirror/tokens; set +a
   git-mirror sync --config ~/.config/git-mirror/backup.json --dry-run
   git-mirror sync --config ~/.config/git-mirror/backup.json

Check that private repositories are in the list.

4. Schedule it
--------------

``cron`` and systemd search few folders for commands. Use the path which
``command -v git-mirror`` prints instead of ``/home/me/.local/bin/git-mirror``
below.

With cron
~~~~~~~~~

Save this as ``~/.config/git-mirror/backup.sh``:

.. code-block:: sh

   #!/bin/sh
   set -a
   . "$HOME/.config/git-mirror/tokens"
   set +a
   exec /home/me/.local/bin/git-mirror sync --log ERROR \
       --config "$HOME/.config/git-mirror/backup.json"

and add it with ``crontab -e``:

.. code-block:: text

   MAILTO=me@example.com
   17 3 * * * /bin/sh $HOME/.config/git-mirror/backup.sh

With ``--log ERROR`` a run prints only failures, and cron mails what a
command prints, so a mail comes only when a run failed. This needs a machine
which can send mail.

With a systemd timer
~~~~~~~~~~~~~~~~~~~~

Save this as ``~/.config/systemd/user/git-mirror-backup.service``:

.. code-block:: ini

   [Unit]
   Description=Back up the repositories of my-org

   [Service]
   Type=oneshot
   EnvironmentFile=%h/.config/git-mirror/tokens
   ExecStart=/home/me/.local/bin/git-mirror sync --config %h/.config/git-mirror/backup.json

and this next to it as ``git-mirror-backup.timer``:

.. code-block:: ini

   [Unit]
   Description=Back up the repositories of my-org every night

   [Timer]
   OnCalendar=*-*-* 03:17:00
   Persistent=true

   [Install]
   WantedBy=timers.target

.. code-block:: bash

   systemctl --user daemon-reload
   systemctl --user enable --now git-mirror-backup.timer
   loginctl enable-linger            # run while you are not logged in
   systemctl --user start git-mirror-backup.service    # run it once now
   journalctl --user -u git-mirror-backup.service      # see what it did

5. Notice a failure
-------------------

The exit status is 0 when every repository succeeded, 1 when at least one
failed while the others were still copied, and 2 when nothing could be
started, for example because the source did not answer.

systemd marks the service as failed for 1 and 2:

.. code-block:: bash

   systemctl --user is-failed git-mirror-backup.service

To be told, name a unit which sends you a message with ``OnFailure=`` in the
``[Unit]`` section. Neither way notices a machine which was off, or a token
which can no longer see some of the repositories, so look at the backup from
time to time, and clone a repository from it to be sure.
