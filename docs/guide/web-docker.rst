The Page with Docker
====================

The image serves :doc:`the page <web>` from a container.

Starting it
-----------

.. code-block:: bash

   docker run -d --name git-mirror \
       -p 127.0.0.1:47417:47417 \
       -v git-mirror-data:/data \
       --add-host host.docker.internal:host-gateway \
       ghcr.io/pygitmirror/pygitmirror

   docker logs git-mirror    # shows the link to open

Each part matters:

``-p 127.0.0.1:47417:47417``
   Publishes the page to this machine only. Without ``127.0.0.1`` everyone
   on your network can reach the port.

``-v git-mirror-data:/data``
   Keeps the local copies in a volume. Without it they are in the
   container and are lost when it is removed, and every sync downloads
   everything again. "Disk space" in :doc:`web` says how
   large it must be.

``--add-host host.docker.internal:host-gateway``
   Lets the container reach servers which run on your machine. Inside a
   container ``localhost`` is the container itself: a server at
   ``http://localhost:3000`` is entered in the page as
   ``http://host.docker.internal:3000``. A server in another container is
   reached by its name when both are on the same Docker network.

The repository has a ``compose.yaml`` which does the same and also makes
the file system of the container read-only and drops its privileges:

.. code-block:: bash

   docker compose up -d && docker compose logs git-mirror

The image holds Alpine Linux, Python, git, the SSH client and the package.
It runs as a user which is not root. HTTP and HTTPS addresses with tokens
work as they are; SSH needs the folder which the next section describes.

Git over SSH
------------

The image has no key and trusts no SSH server. Give it both in a folder
made for this purpose, not your own ``~/.ssh``:

.. code-block:: bash

   mkdir ssh
   ssh-keygen -t ed25519 -N "" -C git-mirror -f ssh/id_ed25519
   ssh-keyscan git.example.com > ssh/known_hosts    # -p 2222 for another port
   ssh-keygen -l -f ssh/known_hosts                 # compare with the server's

   # Let the user of the image, and nobody else, read the key.
   docker run --rm --user 0 --entrypoint chown -v "$PWD/ssh:/ssh:z" \
       ghcr.io/pygitmirror/pygitmirror 10001 /ssh/id_ed25519

Add ``ssh/id_ed25519.pub`` to your account on the servers. Then start the
page with one more option, ``-v "$PWD/ssh:/ssh:ro,z"``, or remove the ``#``
before the same line in ``compose.yaml``. In the page, enter an address such
as ``ssh://git@git.example.com`` as the address for git; the token is then
used for the API only.

* The key is called ``id_ed25519``, ``id_ecdsa`` or ``id_rsa``, and has no
  passphrase, since nobody is there to type it. Remove it from the servers
  when you no longer need it.
* ``ssh-keyscan`` believes whatever answers. Compare the fingerprints with
  those which the server or its administrator publishes. A server which is
  not in ``known_hosts``, or has another key, is refused.
* The ``chown`` is needed because the image runs as user 10001, and SSH
  wants a key which others cannot read. After it, you cannot read the key
  either, but you can delete it.
* ``z`` lets the container read the folder on systems with SELinux, by
  giving the folder a new label, and changes nothing on others.
* The SSH agent of your machine cannot be used: it answers its own user
  only.
