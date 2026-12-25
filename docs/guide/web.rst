The Page
========

``git-mirror serve`` serves a page which does in a browser what the command
does in a terminal: choose two servers, name the repositories, preview, and
run. It is for one person on their own machine.

.. image:: /_static/page-hero-light.png
   :class: only-light
   :width: 100%
   :alt: The top of the page: a headline, and commits traveling from the source through the local mirror to the destination

.. image:: /_static/page-hero-dark.png
   :class: only-dark
   :width: 100%
   :alt: The top of the page: a headline, and commits traveling from the source through the local mirror to the destination

.. note::

   The page offers Gitea and Forgejo, Gogs, GitLab, and plain git servers. The
   other hosts of the library are added to it one by one, as each is
   verified; see the :doc:`/project/roadmap`. The command has all of them.

Running it
----------

.. code-block:: bash

   git-mirror serve

It prints a link which ends in ``?key=…``. Open the link once: the browser
keeps the key in a cookie, and the page works until the server is
restarted, which makes a new key.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Meaning
   * - ``--port PORT``
     - the port to listen on; 47417 by default
   * - ``--host ADDRESS``
     - the address to listen on; ``127.0.0.1`` by default, which only this
       machine can reach
   * - ``--allow-host NAME``
     - a host name the page may be reached under, besides ``localhost``;
       needed when it is opened under another name
   * - ``--sync-path FOLDER``
     - where the local copies are kept; by default ``git-mirror`` in the
       cache folder of the user, which is ``~/.cache/git-mirror`` unless
       ``XDG_CACHE_HOME`` or, on Windows, ``LOCALAPPDATA`` says otherwise.
       The page shows the folder, and the server logs it when it starts.

Set the environment variable ``GIT_MIRROR_KEY`` to choose the key yourself,
so that the link stays the same from one start to the next.

To run it in a container, see :doc:`web-docker`.

Disk space
----------

A repository does not go from server to server directly. It passes through
a copy on the machine which runs the page, so **the largest repository you
can copy is limited by the free space of that folder or volume**.

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * -
     - Copies kept (the default)
     - Copies deleted after each repository
   * - Space needed
     - the sum of all repositories
     - the largest repository
   * - The next sync
     - downloads only what is new
     - downloads everything again
   * - Use it for
     - keeping servers in sync
     - a migration which is done once

A local copy is about as large as the repository is on its server: the
history, compressed, without checked-out files. The page shows how much the
copies use and how much is free, and warns when less than 1 GB is free.

After "List repositories" the page also shows the size of the chosen
repositories, as the source reports it, and warns when they need more than
is free. What a local copy holds already is subtracted. The warning does not
stop you: the size is an estimate, and on Gitea and Forgejo it includes Git
LFS files, which are not copied. A repository whose size is not known is
named as such and not counted: one you typed without listing, or one of a
GitLab group, whose list has no sizes.

"Delete the local copies" frees the space; nothing but speed is lost.

The command and several pages can share the folder. A copy which one of
them is using is locked: the others report the repository as in use, and
"Delete the local copies" keeps it. The locks are empty files in the folder
``.locks``.

A copy which ran out of space fails with the message of git, and leaves
both servers as they were. Free some space and run it again.

Using it
--------

1. **Servers.** Choose the kind of each server and enter its address and
   an access token; :doc:`hosts` says what a token must be allowed to do.
   At the next visit the servers are filled in again, the tokens are not; see
   `What the browser remembers`_.
2. **Repositories.** Enter the owner at the source. "List repositories"
   fills in every repository of the owner; remove the lines you do not
   want, or type the names. Enter another owner for the destination when
   it is not named the same there; it must exist, as it is not created. On
   GitLab an owner is a group, which may be nested: ``group/subgroup``.

   .. image:: /_static/page-servers-light.png
      :class: only-light
      :width: 100%
      :alt: The forms for the source and the destination, each with its kind, address and token, and the list of repositories to copy

   .. image:: /_static/page-servers-dark.png
      :class: only-dark
      :width: 100%
      :alt: The forms for the source and the destination, each with its kind, address and token, and the list of repositories to copy

3. **Operation.** Choose clone, sync or migrate; :doc:`operations` explains
   the difference.

   .. image:: /_static/page-operation-light.png
      :class: only-light
      :width: 100%
      :alt: The choice between clone, sync and migrate, the local copies with the space they use, and the buttons Preview and Run

   .. image:: /_static/page-operation-dark.png
      :class: only-dark
      :width: 100%
      :alt: The choice between clone, sync and migrate, the local copies with the space they use, and the buttons Preview and Run

4. **Preview** reads both servers and shows what would be created, updated
   and deleted, without changing anything. **Run** does it.

Results appear per repository as they finish. A repository which fails does
not stop the others. One job runs at a time. While a large repository is
copied, its row shows what git is doing and how far it is, such as
"receiving objects 45%" for the download and "writing objects 45%" for the
upload.

**Stop** ends a running job. The repository in work and those after it are
shown as stopped, and what was copied before stays. A sync which is stopped
may have written some branches of the repository in work already; run the
job again to complete it. Ending the server stops its job as well.
A request to the API of a server which is under way is finished first; when
that server limits requests, this takes up to five minutes, and the change
which waits is still made.

.. image:: /_static/page-results-light.png
   :class: only-light
   :width: 100%
   :alt: The results of a preview: how many branches and tags would be created, updated and deleted, and one row per repository

.. image:: /_static/page-results-dark.png
   :class: only-dark
   :width: 100%
   :alt: The results of a preview: how many branches and tags would be created, updated and deleted, and one row per repository

What the browser remembers
--------------------------

The page keeps the kind, the address and the address for git of both
servers, and the two owners, in the storage of your browser. **A token is
never kept**: enter it again at each visit. An address with a user name or
password in it, such as ``https://user:token@host``, is not kept either;
the user name of an SSH address, as in ``ssh://git@host``, is fine.

"Forget the servers", below the two forms, deletes what is kept and empties
the forms. The browser keeps the servers separately for each address of the
page: with another ``--port``, or with ``localhost`` instead of
``127.0.0.1``, the forms start empty.

When something fails
--------------------

A repository which fails says what went wrong and what to do, with what
git or the server said behind "What the server said".

.. list-table::
   :header-rows: 1
   :widths: 36 64

   * - It says
     - What to do
   * - There is no repository at this address, or the token cannot see it
     - check the owner and the name; a private repository needs a token
       which may read it
   * - The server did not accept the token
     - check that the token is complete, has not expired, and was made on
       this server
   * - The token is not allowed to do this
     - give it read access to the source and write access to the
       destination; :doc:`hosts` lists what each host calls that
   * - The SSH server is not in the known hosts, or its key is another one
     - compare the key with what the server publishes, then add it to
       ``known_hosts``
   * - The SSH server did not accept a key
     - add the public key to your account there; with Docker, see :doc:`web-docker`
   * - The owner does not exist
     - create the user, organization or group at the destination; owners
       are not created
   * - The server protects this branch
     - allow forced pushes for the branch at the destination, then sync
       again; GitLab protects the default branch of new projects
   * - The destination does not delete its default branch
     - the source has another default branch now. On Gogs, choose the same
       one in the settings of the repository, then sync again
   * - The destination differs from the source
     - the destination has commits the source does not have. Use sync to
       overwrite them, or keep them and do not copy this repository
   * - The disk of the local copies is full
     - delete the local copies or free some space; see `Disk space`_
   * - Another git-mirror is copying this repository
     - it uses the same folder of local copies; wait until it is
       finished, then run it again
   * - The server cannot be reached
     - check the address; inside a container a server on your machine is
       ``host.docker.internal``

Nothing is half done by a failure before the push. A push which a server
refuses part of the way can leave some branches copied; run it again once
the cause is removed.

What it protects, and what it does not
--------------------------------------

Tokens are typed into the page, sent to the program on your machine, used
for the two servers, and forgotten when the job ends. They are not written
to disk, not logged, and not kept by the browser, which remembers only the
servers and the owners.

The page is not built to be put on the internet or shared between people:
it has one key and no accounts, and it is served over plain HTTP. Keep it
on ``127.0.0.1``. :doc:`/project/security` describes the protections.
