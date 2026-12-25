import io
import re
import urllib.request
from pathlib import Path
from typing import Any

import pytest
import report_daily_run
from report_daily_run import AUTHOR, issue_title, report

WORKFLOWS = Path(__file__).parents[2] / ".github" / "workflows"
TITLE = issue_title("Tests")


class FakeApi:
    """Answers as the API does for one run, and records what is written."""

    def __init__(
        self,
        conclusion: str,
        issues: list[dict[str, Any]] | None = None,
        jobs: list[dict[str, Any]] | None = None,
        event: str = "schedule",
    ) -> None:
        self.run = {
            "name": "Tests",
            "event": event,
            "conclusion": conclusion,
            "run_number": 12,
            "html_url": "https://github.example/runs/7",
            "head_sha": "abc123",
        }
        self.issues = issues or []
        self.jobs = jobs or []
        self.written: list[tuple[str, str, dict[str, str] | None]] = []

    def __call__(self, method: str, path: str, body: dict[str, str] | None) -> Any:
        if method != "GET":
            self.written.append((method, path, body))
            return {"number": 5}
        if path == "actions/runs/7":
            return self.run
        page = re.search(r"&page=(\d+)$", path)
        assert page is not None
        end = int(page[1]) * 100
        if path.startswith("actions/runs/7/jobs?"):
            return {"jobs": self.jobs[end - 100 : end]}
        assert path.startswith("issues?state=open&")
        return self.issues[end - 100 : end]


def issue(number: int, title: str = TITLE, author: str = AUTHOR) -> dict[str, Any]:
    return {"number": number, "title": title, "user": {"login": author}}


def job(name: str, conclusion: str) -> dict[str, Any]:
    return {"name": name, "conclusion": conclusion, "html_url": f"https://github.example/{name}"}


@pytest.mark.parametrize("conclusion", ["failure", "timed_out", "startup_failure"])
def test_a_failure_opens_an_issue_with_the_run_and_the_failed_jobs(conclusion: str) -> None:
    api = FakeApi(conclusion, jobs=[job("linux", "success"), job("windows", "failure")])
    assert report(api, 7) == "Opened issue 5."
    [(method, path, body)] = api.written
    assert (method, path) == ("POST", "issues")
    assert body is not None
    assert body["title"] == TITLE
    assert "[run 12](https://github.example/runs/7)" in body["body"]
    assert "* [windows](https://github.example/windows)" in body["body"]
    assert "linux" not in body["body"]


def test_a_further_failure_is_a_comment_on_the_open_issue() -> None:
    api = FakeApi("failure", issues=[issue(3)], jobs=[job("windows", "timed_out")])
    assert report(api, 7) == "Commented on issue 3."
    [(method, path, body)] = api.written
    assert (method, path) == ("POST", "issues/3/comments")
    assert body is not None
    assert "[windows]" in body["body"]


def test_a_run_which_passes_comments_and_closes_the_issue() -> None:
    api = FakeApi("success", issues=[issue(3)])
    assert report(api, 7) == "Closed issue 3."
    assert [(method, path) for method, path, _ in api.written] == [
        ("POST", "issues/3/comments"),
        ("PATCH", "issues/3"),
    ]
    assert api.written[1][2] == {"state": "closed", "state_reason": "completed"}


def test_issues_which_are_not_its_own_are_left_alone() -> None:
    others = [
        issue(1, author="someone"),
        issue(2, title=issue_title("CodeQL")),
        issue(3) | {"pull_request": {}},
        issue(4) | {"user": None},
    ]
    api = FakeApi("success", issues=others)
    assert "no issue is open" in report(api, 7)
    assert api.written == []


def test_the_issue_and_the_jobs_are_found_on_later_pages() -> None:
    issues = [issue(n, author="someone") for n in range(100)] + [issue(200)]
    jobs = [job(f"job-{n}", "success") for n in range(100)] + [job("last", "failure")]
    api = FakeApi("failure", issues=issues, jobs=jobs)
    assert report(api, 7) == "Commented on issue 200."
    body = api.written[0][2]
    assert body is not None
    assert "[last]" in body["body"]


@pytest.mark.parametrize("event", ["pull_request", "push", "workflow_dispatch"])
def test_only_scheduled_runs_are_reported(event: str) -> None:
    api = FakeApi("failure", event=event)
    assert "not started by the schedule" in report(api, 7)
    assert api.written == []


def test_a_canceled_run_changes_nothing() -> None:
    api = FakeApi("cancelled", issues=[issue(3)])
    assert "ended as cancelled" in report(api, 7)
    assert api.written == []


def test_the_token_is_sent_in_a_header_which_no_redirect_repeats(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[urllib.request.Request] = []

    def answer(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        sent.append(request)
        return io.BytesIO(b'{"number": 5}')

    monkeypatch.setattr(urllib.request, "urlopen", answer)
    api = report_daily_run.github_api("https://api.example", "acme/api", "secret")
    assert api("POST", "issues", {"title": "a"}) == {"number": 5}
    [request] = sent
    assert request.full_url == "https://api.example/repos/acme/api/issues"
    assert request.get_method() == "POST"
    assert request.data == b'{"title": "a"}'
    assert request.unredirected_hdrs == {"Authorization": "Bearer secret"}
    assert "Authorization" not in request.headers


def test_a_missing_environment_is_an_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert report_daily_run.main() == 2
    assert "GITHUB_TOKEN" in capsys.readouterr().err


def test_every_workflow_with_a_schedule_is_reported() -> None:
    scheduled = set()
    for path in WORKFLOWS.glob("*.yml"):
        text = path.read_text(encoding="utf-8")
        if re.search(r"^  schedule:", text, re.MULTILINE):
            scheduled.add(text.splitlines()[0].removeprefix("name: "))
    reporting = (WORKFLOWS / "report-daily-runs.yml").read_text(encoding="utf-8")
    listed = re.search(r"workflows: \[(.*)\]", reporting)
    assert listed is not None
    assert set(listed[1].split(", ")) == scheduled
