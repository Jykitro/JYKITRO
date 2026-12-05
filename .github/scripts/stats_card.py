"""Build the profile's GitHub stats card from GitHub's GraphQL API."""

import json
import subprocess
import sys
from html import escape
from pathlib import Path

from language_card import PLANDILLO, pages

STARS = """
query($login: String!, $endCursor: String) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100, after: $endCursor) {
      nodes { stargazerCount releases { totalCount } }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""
TOTALS = """
query($login: String!, $plandillo: ID!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions restrictedContributionsCount
      contributionCalendar { totalContributions }
    }
  }
  plandillo: node(id: $plandillo) { ... on Repository { stargazerCount releases { totalCount } } }
}
"""


def stats(login):
    repos = [
        repo
        for page in pages("graphql", "-f", f"query={STARS}", "-f", f"login={login}")
        for repo in page["data"]["user"]["repositories"]["nodes"]
    ]
    data = json.loads(subprocess.check_output(
        ["gh", "api", "graphql", "-f", f"query={TOTALS}", "-f", f"login={login}", "-f", f"plandillo={PLANDILLO}"],
        text=True,
    ))["data"]
    if not data["plandillo"]:
        raise ValueError("GitHub returned no data for Plandillo")
    repos.append(data["plandillo"])
    year = data["user"]["contributionsCollection"]
    # The workflow token sees public commits; private work arrives only as one opted-in total.
    return [
        ("Stars on public projects", sum(repo["stargazerCount"] for repo in repos)),
        ("Releases published", sum(repo["releases"]["totalCount"] for repo in repos)),
        ("All contributions (12 mo)", year["contributionCalendar"]["totalContributions"]),
        ("Public commits (12 mo)", year["totalCommitContributions"]),
        ("Private contributions (12 mo)", year["restrictedContributionsCount"]),
    ]


def render(rows):
    description = ", ".join(f"{label} {value:,}" for label, value in rows)
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="340" height="190" viewBox="0 0 340 190" '
        'role="img" aria-labelledby="title desc" font-family="Segoe UI,Arial,sans-serif">',
        '<title id="title">GitHub Stats</title>',
        f'<desc id="desc">{escape(description)}.</desc>',
        '<rect x=".5" y=".5" width="339" height="189" rx="5" fill="#0d1117" stroke="#30363d"/>',
        '<text x="22" y="31" font-size="18" font-weight="600" fill="#64ffda">GitHub Stats</text>',
        '<text x="22" y="51" font-size="11" fill="#a0acb8">Including Plandillo · updated daily</text>',
    ]
    for index, (label, value) in enumerate(rows):
        y = 82 + 22 * index
        svg.append(f'<circle cx="26" cy="{y - 4}" r="4.5" fill="#64ffda"/>')
        svg.append(f'<text x="36" y="{y}" fill="#c9d1d9" font-size="12">{escape(label)}</text>')
        svg.append(f'<text x="318" y="{y}" fill="#c9d1d9" font-size="12" font-weight="600" '
                   f'text-anchor="end">{value:,}</text>')
    return "\n".join([*svg, "</svg>", ""])


if __name__ == "__main__":
    login, destination = sys.argv[1:]
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(stats(login)), encoding="utf-8")
