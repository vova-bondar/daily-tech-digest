import os
from datetime import datetime

import httpx

from digest.models import Item

API_URL = "https://api.github.com/repos/{repo}/releases"


def auth_headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def first_paragraph(body: str | None, limit: int = 500) -> str:
    paragraph = (body or "").strip().split("\n\n", 1)[0]
    return paragraph[:limit]


class GitHubReleasesSource:
    def __init__(self, name: str, repos: list[str], client: httpx.Client) -> None:
        self.name = name
        self.repos = repos
        self.client = client

    def fetch(self, since: datetime) -> list[Item]:
        items = []
        for repo in self.repos:
            items.extend(self.fetch_repo(repo, since))
        return items

    def fetch_repo(self, repo: str, since: datetime) -> list[Item]:
        response = self.client.get(
            API_URL.format(repo=repo), params={"per_page": 10}, headers=auth_headers()
        )
        response.raise_for_status()
        items = []
        for release in response.json():
            if release["draft"] or release["prerelease"] or not release["published_at"]:
                continue
            published_at = datetime.fromisoformat(release["published_at"])
            if published_at < since:
                continue
            title = release["name"] or release["tag_name"]
            items.append(
                Item(
                    source=self.name,
                    title=f"{repo}: {title}",
                    url=release["html_url"],
                    published_at=published_at,
                    summary=first_paragraph(release["body"]),
                    tags=("release", repo.split("/")[1].lower()),
                )
            )
        return items
