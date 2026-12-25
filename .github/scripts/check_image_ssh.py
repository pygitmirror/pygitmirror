#!/usr/bin/env python3
"""Check that the image reads and writes repositories over SSH.

Starts an SSH server in a second container, on a Docker network of its own,
and copies from one of its repositories to another with the image, set up as
the guide describes: a folder with a key and the known hosts, mounted
read-only. It also checks that an unknown host and a refused key fail::

    python .github/scripts/check_image_ssh.py git-mirror:dev

It needs Docker and the standard library only, publishes no port, and removes
the containers, the network and the image of the server at the end.
"""

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

#: The container, the network and the image of the server.
SERVER = "ssh-in-image-server"
URL = f"ssh://git@{SERVER}/srv"

#: The account has no password; "*" lets it log in with a key all the same.
SERVER_IMAGE = """
FROM alpine:3.22
RUN apk add --no-cache git openssh-server && ssh-keygen -A && adduser -D git \\
    && echo 'git:*' | chpasswd -e && mkdir -p /home/git/.ssh /srv/acme /srv/copy
RUN git init -q --bare -b main /srv/copy/api.git && git init -q -b main /tmp/work && cd /tmp/work \\
    && git -c user.name=a -c user.email=a@example.com commit -q --allow-empty -m first \\
    && git tag v1 && git clone -q --bare /tmp/work /srv/acme/api.git && chown -R git /srv
CMD ["/usr/sbin/sshd", "-D", "-e"]
"""

#: The same restrictions as in compose.yaml.
LOCKED = (
    "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
    "--security-opt", "no-new-privileges:true",
)  # fmt: skip


def docker(*args: str, text: str | None = None, check: bool = True) -> str:
    """Run a docker command and return what it printed, errors included."""
    result = subprocess.run(
        ["docker", *args],
        check=False,
        input=text,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if check and result.returncode != 0:
        raise SystemExit(f"docker {' '.join(args)} failed:\n{result.stdout}")
    return result.stdout.strip()


def prepare(image: str, folder: Path) -> None:
    """Make a key which only the user of the image can read, as the guide does."""
    folder.chmod(0o755)
    mount = f"{folder}:/ssh:z"
    key = "/ssh/id_ed25519"
    root = ("run", "--rm", "--user", "0", "--volume", mount, "--entrypoint")
    docker(*root, "ssh-keygen", image, "-q", "-t", "ed25519", "-N", "", "-f", key)
    docker(*root, "chown", image, "10001", key)


def clone(image: str, folder: Path) -> str:
    """Clone from one repository of the server to the other and return the output."""
    return docker(
        "run", "--rm", "--network", SERVER, *LOCKED, "--volume", f"{folder}:/ssh:ro,z", image,
        "clone", "--source-url", URL, "--destination-url", URL, "--org", "acme",
        "--destination-org", "copy", "--repo", "api.git", "--sync-path", "/data",
        check=False,
    )  # fmt: skip


def main() -> int:
    """Check the image and return the exit status."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("image", help="the name of the image, such as git-mirror:dev")
    image = parser.parse_args().image

    outputs: dict[str, str] = {}
    copied = ""
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        try:
            docker("build", "--quiet", "--tag", SERVER, "-", text=SERVER_IMAGE)
            docker("network", "create", SERVER)
            docker("run", "--detach", "--name", SERVER, "--network", SERVER, SERVER)
            time.sleep(1)
            prepare(image, folder)
            outputs["unknown"] = clone(image, folder)
            host_key = docker("exec", SERVER, "cat", "/etc/ssh/ssh_host_ed25519_key.pub")
            (folder / "known_hosts").write_text(f"{SERVER} {host_key}\n")
            outputs["refused"] = clone(image, folder)
            public = (folder / "id_ed25519.pub").read_text()
            accept = "umask 022; cat > /home/git/.ssh/authorized_keys"
            docker("exec", "--interactive", SERVER, "sh", "-c", accept, text=public)
            outputs["copied"] = clone(image, folder)
            copied = docker("exec", SERVER, "ls", "-R", "/srv/copy/api.git/refs")
            # Any other key of the same kind stands for a server which was replaced.
            (folder / "known_hosts").write_text(f"{SERVER} {public}")
            outputs["changed"] = clone(image, folder)
        finally:
            docker("rm", "--force", "--volumes", SERVER, check=False)
            docker("network", "rm", SERVER, check=False)
            docker("image", "rm", SERVER, check=False)

    checks = {
        "a server which is not in the known hosts is refused": (
            "Host key verification failed" in outputs["unknown"]
        ),
        "a key which the server does not know is refused": (
            "Permission denied (publickey" in outputs["refused"]
        ),
        "the key and the known hosts of the folder are used": ("main" in copied and "v1" in copied),
        "a server with another key is refused": (
            "REMOTE HOST IDENTIFICATION HAS CHANGED" in outputs["changed"]
        ),
    }
    for name, passed in checks.items():
        print(f"{'ok  ' if passed else 'FAIL'} {name}")
    if not all(checks.values()):
        print("\n".join(f"--- {name}\n{output}" for name, output in outputs.items()))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
