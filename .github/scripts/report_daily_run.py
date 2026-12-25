#!/usr/bin/env python3
"""Open an issue when a daily run of a workflow failed, and close it when one passes.

Each workflow has at most one open issue: a further failure is a comment on
it. The workflow ``Report daily runs`` calls it after a scheduled run::

    make report-daily-run

It reads ``GITHUB_TOKEN``, ``GITHUB_REPOSITORY`` and ``RUN_ID`` from the
environment, and needs the standard library only.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

#: Sends a request to the API: the method, the path in the repository and the body.
Api = Callable[[str, str, dict[str, str] | None], Any]

#: The author of the issues. An issue of anyone else is never touched.
AUTHOR = "github-actions[bot]"
#: How a run or a job ends when it failed. A canceled one says nothing.
FAILED = frozenset({"failure", "timed_out", "startup_failure"})
PER_PAGE = 100


def github_api(server: str, repository: str, token: str) -> Api:
    """Return a function which sends requests to the API of GitHub.

    :param server: the address of the API
    :param repository: the repository, as owner and name
    :param token: the token of the workflow
    :returns: the function, which returns the decoded answer
    """

    def call(method: str, path: str, body: dict[str, str] | None) -> Any:
        request = urllib.request.Request(
            f"{server}/repos/{repository}/{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers={
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            method=method,
        )
        # Unlike the other headers, this one is not sent on after a redirect.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)

    return call


def issue_title(workflow: str) -> str:
    """Return the title by which the issue of a workflow is found again.

    :param workflow: the name of the workflow
    :returns: the title
    """
    return f"The daily run of {workflow} fails"


def find_issue(api: Api, title: str) -> int | None:
    """Find the open issue which an earlier report opened.

    :param api: sends the requests
    :param title: the title of the issue
    :returns: the number of the issue, None if there is none
    """
    page = 1
    while True:
        issues = api("GET", f"issues?state=open&per_page={PER_PAGE}&page={page}", None)
        for issue in issues:
            # The API lists pull requests as issues.
            if (
                issue["title"] == title
                and (issue["user"] or {}).get("login") == AUTHOR
                and "pull_request" not in issue
            ):
                return int(issue["number"])
        if len(issues) < PER_PAGE:
            return None
        page += 1


def failed_jobs(api: Api, run_id: int) -> list[str]:
    """List the failed jobs of the latest attempt of a run.

    :param api: sends the requests
    :param run_id: the number of the run
    :returns: one line of Markdown per job, with a link to it
    """
    lines: list[str] = []
    page = 1
    while True:
        path = f"actions/runs/{run_id}/jobs?filter=latest&per_page={PER_PAGE}&page={page}"
        jobs = api("GET", path, None)["jobs"]
        lines += [
            f"* [{job['name']}]({job['html_url']})" for job in jobs if job["conclusion"] in FAILED
        ]
        if len(jobs) < PER_PAGE:
            return lines
        page += 1


def report(api: Api, run_id: int) -> str:
    """Open, comment on or close the issue of the workflow of a run.

    :param api: sends the requests
    :param run_id: the number of the run
    :returns: what was done, in a sentence
    """
    run = api("GET", f"actions/runs/{run_id}", None)
    if run["event"] != "schedule":
        return "Nothing to report: the run was not started by the schedule."
    conclusion = run["conclusion"]
    if conclusion != "success" and conclusion not in FAILED:
        return f"Nothing to report: the run ended as {conclusion}."

    title = issue_title(run["name"])
    link = f"[run {run['run_number']}]({run['html_url']})"
    number = find_issue(api, title)
    if conclusion == "success":
        if number is None:
            return "Nothing to report: the run passed and no issue is open."
        api("POST", f"issues/{number}/comments", {"body": f"The daily {link} passed."})
        api("PATCH", f"issues/{number}", {"state": "closed", "state_reason": "completed"})
        return f"Closed issue {number}."

    jobs = failed_jobs(api, run_id) or ["No job is marked as failed; see the run."]
    body = "\n".join([f"The daily {link} failed at commit {run['head_sha']}.", "", *jobs])
    if number is None:
        body += "\n\nThis issue is closed when a later daily run passes."
        created = api("POST", "issues", {"title": title, "body": body})
        return f"Opened issue {created['number']}."
    api("POST", f"issues/{number}/comments", {"body": body})
    return f"Commented on issue {number}."


def main() -> int:
    """Report the run which the environment names and return the exit status."""
    try:
        token = os.environ["GITHUB_TOKEN"]
        repository = os.environ["GITHUB_REPOSITORY"]
        run_id = int(os.environ["RUN_ID"])
    except (KeyError, ValueError) as error:
        print(f"error: missing or wrong in the environment: {error}", file=sys.stderr)
        return 2
    server = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    try:
        print(report(github_api(server, repository, token), run_id))
    except urllib.error.URLError as error:
        print(f"error: the API did not accept a request: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
