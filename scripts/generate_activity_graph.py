#!/usr/bin/env python3
"""Generate a self-hosted SVG contribution calendar for the profile README."""

from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape

USERNAME = os.environ.get("GITHUB_USERNAME", "Amrit-04")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUTPUT = Path("assets/github-activity.svg")

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

COLORS = {
    "NONE": "#1A1B26",
    "FIRST_QUARTILE": "#28334D",
    "SECOND_QUARTILE": "#3B4D73",
    "THIRD_QUARTILE": "#526FA5",
    "FOURTH_QUARTILE": "#7AA2F7",
}


def fetch_calendar() -> dict:
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is not set.")
    payload = json.dumps(
        {"query": QUERY, "variables": {"login": USERNAME}}
    ).encode("utf-8")
    request = Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
            "User-Agent": "amrit-04-profile-activity-graph",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError) as exc:
        raise RuntimeError(f"GitHub GraphQL request failed: {exc}") from exc

    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL returned errors: {result['errors']}")
    user = (result.get("data") or {}).get("user")
    if not user:
        raise RuntimeError(f"GitHub user {USERNAME!r} was not found.")
    return user["contributionsCollection"]["contributionCalendar"]


def render_svg(calendar: dict) -> str:
    weeks = calendar["weeks"]
    if not weeks:
        raise RuntimeError("GitHub returned an empty contribution calendar.")

    cell = 11
    gap = 4
    step = cell + gap
    left = 54
    top = 55
    week_count = len(weeks)
    width = left + week_count * step + 20
    height = 176
    grid_bottom = top + 7 * step - gap
    total = f"{calendar['totalContributions']:,}"

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">',
        '<title id="title">GitHub contribution activity</title>',
        f'<desc id="description">{escape(total)} contributions over the last year for {escape(USERNAME)}.</desc>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}.muted{fill:#9AA5CE}.main{fill:#C0CAF5}</style>',
        f'<text class="main" x="{left}" y="25" font-size="20" font-weight="700">{escape(total)}</text>',
        f'<text class="muted" x="{left + 78}" y="25" font-size="12">contributions in the last year</text>',
    ]

    previous_month = None
    for week_index, week in enumerate(weeks):
        days = week["contributionDays"]
        if not days:
            continue
        first_date = days[0]["date"]
        month_key = first_date[:7]
        if month_key != previous_month:
            month_label = first_date[5:7]
            month_num = int(month_label)
            month_name = [
                "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
            ][month_num - 1]
            parts.append(
                f'<text class="muted" x="{left + week_index * step}" y="44" font-size="10">{month_name}</text>'
            )
            previous_month = month_key

        for day in days:
            # GitHub's calendar starts each week on Sunday.
            from datetime import date
            weekday = (date.fromisoformat(day["date"]).weekday() + 1) % 7
            x = left + week_index * step
            y = top + weekday * step
            level = day.get("contributionLevel", "NONE")
            color = COLORS.get(level, COLORS["NONE"])
            count = int(day.get("contributionCount", 0))
            label = f"{count} contributions on {day['date']}"
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.5" fill="{color}">'
                f'<title>{escape(label)}</title></rect>'
            )

    for label, row in (("Mon", 1), ("Wed", 3), ("Fri", 5)):
        parts.append(
            f'<text class="muted" x="8" y="{top + row * step + 9}" font-size="9">{label}</text>'
        )

    legend_y = grid_bottom + 25
    parts.append(f'<text class="muted" x="{left}" y="{legend_y + 2}" font-size="10">Less</text>')
    legend_x = left + 31
    for index, color in enumerate(COLORS.values()):
        parts.append(
            f'<rect x="{legend_x + index * 16}" y="{legend_y - 8}" width="{cell}" height="{cell}" rx="2.5" fill="{color}" />'
        )
    parts.append(
        f'<text class="muted" x="{legend_x + 5 * 16 + 2}" y="{legend_y + 2}" font-size="10">More</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    calendar = fetch_calendar()
    svg = render_svg(calendar)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUTPUT} for {USERNAME}.")


if __name__ == "__main__":
    main()
