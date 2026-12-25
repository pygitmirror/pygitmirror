import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from pygitmirror.cli._main import cache_folder
from pygitmirror.cli._parser import build_parser
from pygitmirror.web import DEFAULT_PORT, WebApp, _server, make_server


@pytest.fixture
def address(tmp_path: Path) -> Iterator[str]:
    server = make_server(WebApp(tmp_path, key="k"), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_the_server_answers(address: str) -> None:
    with urllib.request.urlopen(f"{address}/healthz", timeout=5) as response:
        assert response.read() == b"ok\n"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["Server"].strip() == "git-mirror"
    request = urllib.request.Request(
        f"{address}/api/session",
        headers={"Cookie": f"git_mirror_key_{address.rsplit(':', 1)[1]}=k"},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        assert json.load(response)["providers"][0]["name"] == "gitea"


def test_the_server_refuses_without_the_key_and_large_bodies(address: str) -> None:
    with pytest.raises(urllib.error.HTTPError) as raised:
        urllib.request.urlopen(f"{address}/api/session", timeout=5)
    assert raised.value.code == 401
    request = urllib.request.Request(
        f"{address}/api/jobs", data=b"x" * 70_000, headers={"Content-Type": "application/json"}
    )
    with pytest.raises(urllib.error.HTTPError) as raised:
        urllib.request.urlopen(request, timeout=5)
    assert raised.value.code == 413


def test_the_default_port_is_not_a_common_one() -> None:
    assert DEFAULT_PORT not in (80, 443, 3000, 4000, 5000, 8000, 8080, 8443, 8888, 9000)
    options = build_parser().parse_args(["serve"])
    assert (options.host, options.port, options.allow_host) == ("127.0.0.1", DEFAULT_PORT, [])
    assert options.sync_path is None


def test_the_default_folder_is_in_the_cache_of_the_user(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert cache_folder() == tmp_path / "git-mirror"
    monkeypatch.delenv("XDG_CACHE_HOME")
    assert cache_folder() == Path.home() / ".cache" / "git-mirror"


@pytest.mark.skipif(os.name == "nt", reason="Windows has no such signals")
@pytest.mark.parametrize("name", ["SIGTERM", "SIGHUP"])
def test_a_signal_closes_the_application(tmp_path: Path, name: str) -> None:
    code = (
        "import sys\n"
        "from pygitmirror.web import WebApp, serve\n"
        "app = WebApp(sys.argv[1])\n"
        "app.close = lambda: print('closed', flush=True)\n"
        "serve(app, port=0)\n"
    )
    with subprocess.Popen(
        [sys.executable, "-c", code, str(tmp_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        assert process.stderr is not None
        assert "running" in process.stderr.readline()
        time.sleep(0.3)
        process.send_signal(getattr(signal, name))
        output, _ = process.communicate(timeout=20)
    assert output == "closed\n" and process.returncode == 0


def _exchange(address: str, sent: bytes) -> bytes:
    """Send bytes to the server and return all it says until it hangs up."""
    host, port = address.removeprefix("http://").split(":")
    with socket.create_connection((host, int(port)), timeout=10) as connection:
        connection.sendall(sent)
        return b"".join(iter(lambda: connection.recv(4096), b""))


def test_a_client_which_sends_no_body_is_dropped(
    address: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_server, "TIMEOUT", 0.3)
    server = make_server(WebApp(Path("unused"), key="k"), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    slow = b"POST /api/jobs HTTP/1.1\r\nHost: localhost\r\nContent-Length: 10\r\n\r\n"
    try:
        assert _exchange(f"http://127.0.0.1:{server.server_port}", slow) == b""
    finally:
        server.shutdown()
        server.server_close()


def test_a_body_in_chunks_is_refused_and_not_read_as_a_request(address: str) -> None:
    hidden = b"GET /healthz HTTP/1.1\r\nHost: localhost\r\n\r\n"
    head = b"GET /healthz HTTP/1.1\r\nHost: localhost\r\nTransfer-Encoding: chunked\r\n\r\n"
    answer = _exchange(address, head + hidden)
    assert answer.startswith(b"HTTP/1.1 411") and answer.count(b"HTTP/1.1") == 1
