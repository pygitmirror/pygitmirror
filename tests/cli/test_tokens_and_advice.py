"""What the command says about a missing token and about a failed listing."""

import logging
from pathlib import Path
from typing import Any

import pytest

from pygitmirror.cli import main
from pygitmirror.hosts import ApiResponse, Host, make_host
from tests.helpers import FakeTransport

SERVER = "https://git.example.com"
WARNING = "it is read anonymously"


@pytest.fixture
def options(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """A Gitea source which refuses every listing, and a plain destination."""
    monkeypatch.delenv("GIT_MIRROR_SOURCE_TOKEN", raising=False)
    monkeypatch.delenv("GIT_MIRROR_DESTINATION_TOKEN", raising=False)

    def refuse(*_: Any) -> ApiResponse:
        return ApiResponse(403, {}, {"message": "Forbidden"})

    def make(provider: str, **settings: Any) -> Host:
        return make_host(provider, transport=refuse, **settings)

    monkeypatch.setattr("pygitmirror.config.host_settings.make_host", make)
    return [
        "--source", "gitea", "--source-url", SERVER,
        "--destination-url", str(tmp_path / "destination"),
        "--sync-path", str(tmp_path / "mirrors"),
        "--org", "org",
    ]  # fmt: skip


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno == logging.WARNING and WARNING in record.getMessage()
    ]


def test_a_missing_token_is_told_once_for_a_host_with_an_api(
    options: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    main(["sync", *options, "--all"])
    (warning,) = _warnings(caplog)
    assert f"the source {SERVER}" in warning
    assert "public repositories only" in warning and "GIT_MIRROR_SOURCE_TOKEN" in warning


def test_each_host_names_its_own_variable(
    options: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    main(["sync", *options, "--all", "--destination", "gitea"])
    source, destination = _warnings(caplog)
    assert "GIT_MIRROR_SOURCE_TOKEN" in source
    assert "GIT_MIRROR_DESTINATION_TOKEN" in destination


@pytest.mark.parametrize("extra", [[], ["--source-token-env", "MY_TOKEN"]])
def test_a_token_ends_the_warning(
    options: list[str],
    extra: list[str],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MY_TOKEN" if extra else "GIT_MIRROR_SOURCE_TOKEN", "secret")
    main(["sync", *options, *extra, "--all"])
    assert _warnings(caplog) == []


def test_the_warning_leaves_the_exit_status(
    options: list[str], caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = FakeTransport({})

    def make(provider: str, **settings: Any) -> Host:
        host = make_host(provider, transport=transport, **settings)
        monkeypatch.setattr(host, "list_repositories", lambda owner: [])
        return host

    monkeypatch.setattr("pygitmirror.config.host_settings.make_host", make)
    assert main(["sync", *options, "--all"]) == 0
    assert len(_warnings(caplog)) == 1


def test_a_failed_listing_says_what_to_do(
    options: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    assert main(["sync", *options, "--all"]) == 2
    assert "answered 403" in caplog.text
    assert "It needs to read the source" in caplog.text
