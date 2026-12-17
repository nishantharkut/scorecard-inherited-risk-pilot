import os

from .http import Fetch
from .io import RepoRow

BASE = "https://api.securityscorecards.dev/projects/"


def scorecard(fetch: Fetch, repo: str) -> RepoRow:
    if not repo:
        return RepoRow(repo, "no_repo", None, "", "", {})

    code, data = fetch(BASE + repo)
    status = "scored"
    if code == 404:
        code, data = fetch(BASE + repo + "/")
        status = "scored_via_slash"
    if code == 404:
        path = repo.removeprefix("github.com/")
        headers = {"Accept": "application/vnd.github+json"}
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        github_code, github = fetch(
            f"https://api.github.com/repos/{path}", headers=headers
        )
        if github_code == 404:
            return RepoRow(repo, "no_repo", None, "", "", {})
        full_name = github.get("full_name") if isinstance(github, dict) else None
        if github_code != 200 or not isinstance(full_name, str) or not full_name:
            return RepoRow(repo, "error", None, "", "", {})
        if full_name != path:
            canonical = BASE + "github.com/" + full_name
            code, data = fetch(canonical)
            if code == 404:
                code, data = fetch(canonical + "/")
            status = "scored_via_canonical_name"

    if code == 200 and isinstance(data, dict) and data.get("score") is not None:
        return RepoRow(
            repo,
            status,
            data["score"],
            data.get("date", ""),
            (data.get("scorecard") or {}).get("version", ""),
            {check["name"]: check["score"] for check in data.get("checks", [])},
        )
    return RepoRow(repo, "no_result" if code == 404 else "error", None, "", "", {})
