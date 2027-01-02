#!/usr/bin/env python3
"""Generate a clean, GitHub-native SVG stats & top-languages card.

Designed to match gitartwork.svg visually (same 823px width, border radius,
font stack, and automatic light/dark palette via prefers-color-scheme).
Uses only the Python standard library and GitHub's GraphQL API.
"""

from __future__ import annotations

import html
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

USERNAME = os.environ.get("GITHUB_USERNAME", "HEMANTHSV31")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
OUTPUT_PATH = Path(os.environ.get("STATS_OUTPUT_PATH", "stats.svg"))

WIDTH = 823
HEIGHT = 198
PAD_X = 20

STATS_QUERY = """
query($login: String!) {
  user(login: $login) {
    pullRequests { totalCount }
    issues { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 8, orderBy: { field: SIZE, direction: DESC }) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def compute_streaks(days: List[Tuple[str, int]]) -> Tuple[int, int]:
    """Return (current_streak, longest_streak) from sorted (iso_date, count) pairs."""
    if not days:
        return 0, 0

    by_date: Dict[date, int] = {date.fromisoformat(d): c for d, c in days}
    min_d = min(by_date)
    max_d = max(by_date)

    # Longest streak across the whole calendar window.
    longest = 0
    running = 0
    cur = min_d
    while cur <= max_d:
        if by_date.get(cur, 0) > 0:
            running += 1
            if running > longest:
                longest = running
        else:
            running = 0
        cur += timedelta(days=1)

    # Current streak ending today (or yesterday if today has 0 commits yet).
    today = max_d
    anchor = today if by_date.get(today, 0) > 0 else today - timedelta(days=1)
    current = 0
    cur = anchor
    while cur >= min_d and by_date.get(cur, 0) > 0:
        current += 1
        cur -= timedelta(days=1)

    return current, longest


def fetch_stats(username: str, token: str) -> Dict[str, object]:
    payload = json.dumps({"query": STATS_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{username}-stats-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    if body.get("errors"):
        raise RuntimeError(f"GraphQL errors: {body['errors']}")

    user = body["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    days: List[Tuple[str, int]] = []
    for week in cal["weeks"]:
        for d in week["contributionDays"]:
            days.append((d["date"], int(d["contributionCount"])))
    days.sort(key=lambda item: item[0])
    current_streak, longest_streak = compute_streaks(days)

    repos = user["repositories"]
    stars = sum(int(node["stargazerCount"]) for node in repos["nodes"])

    lang_sizes: Dict[str, int] = {}
    lang_colors: Dict[str, str] = {}
    for node in repos["nodes"]:
        for edge in node["languages"]["edges"]:
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#8b949e"
            lang_sizes[name] = lang_sizes.get(name, 0) + int(edge["size"])
            lang_colors[name] = color

    total_bytes = sum(lang_sizes.values())
    top_langs: List[Tuple[str, str, float]] = []
    if total_bytes > 0:
        sorted_langs = sorted(lang_sizes.items(), key=lambda kv: kv[1], reverse=True)[:6]
        for name, size in sorted_langs:
            pct = (size / total_bytes) * 100.0
            top_langs.append((name, lang_colors[name], pct))

    return {
        "live": True,
        "contributions": int(cal["totalContributions"]),
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "repos": int(repos["totalCount"]),
        "stars": stars,
        "prs_issues": int(user["pullRequests"]["totalCount"]) + int(user["issues"]["totalCount"]),
        "top_langs": top_langs,
    }


def fmt_metric(val: Optional[int]) -> str:
    return f"{val:,}" if val is not None else "—"


def render_svg(stats: Optional[Dict[str, object]], username: str) -> str:
    safe_user = html.escape(username)
    live = bool(stats and stats.get("live"))

    metrics = [
        ("Contributions (1y)", fmt_metric(stats["contributions"] if live else None), 0, 0),
        ("Current Streak", f"{stats['current_streak']}d" if live else "—", 1, 0),
        ("Longest Streak", f"{stats['longest_streak']}d" if live else "—", 2, 0),
        ("Public Repos", fmt_metric(stats["repos"] if live else None), 0, 1),
        ("Stars Earned", fmt_metric(stats["stars"] if live else None), 1, 1),
        ("PRs & Issues", fmt_metric(stats["prs_issues"] if live else None), 2, 1),
    ]

    metric_svg: List[str] = []
    col_w = 156
    row_h = 66
    grid_x = PAD_X
    grid_y = 64
    for label, value, col, row in metrics:
        x = grid_x + col * col_w
        y = grid_y + row * row_h
        metric_svg.append(
            f'<text class="val" x="{x}" y="{y + 22}">{html.escape(str(value))}</text>'
            f'<text class="lbl" x="{x}" y="{y + 42}">{html.escape(label)}</text>'
        )

    # Right panel: Top Languages bar + 2-col legend
    lang_x = 516
    bar_w = WIDTH - PAD_X - lang_x
    bar_y = 78
    bar_h = 10

    top_langs: List[Tuple[str, str, float]] = list(stats["top_langs"]) if live else []
    bar_parts: List[str] = []
    legend_parts: List[str] = []

    if top_langs:
        total_pct = sum(p for _, _, p in top_langs) or 100.0
        cursor_x = float(lang_x)
        for idx, (name, color, pct) in enumerate(top_langs):
            seg_w = (pct / total_pct) * bar_w
            if idx == len(top_langs) - 1:
                seg_w = max(0.0, (lang_x + bar_w) - cursor_x)
            bar_parts.append(
                f'<rect x="{cursor_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{html.escape(color)}">'
                f"<title>{html.escape(name)}: {pct:.1f}%</title></rect>"
            )
            cursor_x += seg_w

        for idx, (name, color, pct) in enumerate(top_langs):
            lx = lang_x + (idx % 2) * 148
            ly = 116 + (idx // 2) * 24
            short_name = name if len(name) <= 13 else name[:12] + "…"
            legend_parts.append(
                f'<circle cx="{lx + 4}" cy="{ly - 4}" r="4" fill="{html.escape(color)}"/>'
                f'<text class="lang" x="{lx + 14}" y="{ly}">{html.escape(short_name)}</text>'
                f'<text class="pct" x="{lx + 134}" y="{ly}" text-anchor="end">{pct:.1f}%</text>'
            )
    else:
        bar_parts.append(
            f'<rect class="bar-empty" x="{lang_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}"/>'
        )
        legend_parts.append(
            f'<text class="lbl" x="{lang_x}" y="118">Run the GitHub Actions workflow</text>'
            f'<text class="lbl" x="{lang_x}" y="136">to populate live stats &amp; languages.</text>'
        )

    status_text = "Public GitHub Stats" if live else "Awaiting first Actions sync"
    bar_svg = "\n    ".join(bar_parts)
    legend_svg = "\n  ".join(legend_parts)
    metrics_str = "\n  ".join(metric_svg)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="{safe_user} GitHub stats overview">
  <style>
    :root {{
      --bg-card: #ffffff;
      --border: #d0d7de;
      --divider: #e5e9ee;
      --title: #1f2328;
      --text: #57606a;
      --muted: #6e7781;
      --accent: #1a7f37;
      --bar-empty: #eaeef2;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg-card: #0d1117;
        --border: #30363d;
        --divider: #21262d;
        --title: #e6edf3;
        --text: #c9d1d9;
        --muted: #8b949e;
        --accent: #39d353;
        --bar-empty: #21262d;
      }}
    }}
    .card {{ fill: var(--bg-card); stroke: var(--border); stroke-width: 1; }}
    .line {{ stroke: var(--divider); stroke-width: 1; }}
    .hdr {{ font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--title); }}
    .sub {{ font: 500 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--muted); }}
    .val {{ font: 700 22px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--accent); }}
    .lbl {{ font: 500 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--muted); }}
    .lang {{ font: 600 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--text); }}
    .pct {{ font: 500 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--muted); }}
    .bar-empty {{ fill: var(--bar-empty); }}
  </style>
  <defs>
    <clipPath id="langBarClip">
      <rect x="{lang_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" ry="5"/>
    </clipPath>
  </defs>
  <rect class="card" x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="6" ry="6"/>
  <text class="hdr" x="{PAD_X}" y="27">@{safe_user}</text>
  <text class="sub" x="{WIDTH - PAD_X}" y="27" text-anchor="end">{status_text}</text>
  <line class="line" x1="{PAD_X}" y1="40" x2="{WIDTH - PAD_X}" y2="40"/>
  <line class="line" x1="494" y1="54" x2="494" y2="{HEIGHT - 18}"/>
  {metrics_str}
  <text class="hdr" x="{lang_x}" y="66">Top Languages</text>
  <g clip-path="url(#langBarClip)">
    {bar_svg}
  </g>
  {legend_svg}
</svg>
"""


def main() -> int:
    stats: Optional[Dict[str, object]] = None
    if TOKEN:
        try:
            stats = fetch_stats(USERNAME, TOKEN)
            print(f"Fetched live stats for {USERNAME}: {stats['contributions']} contributions, {stats['repos']} repos, {stats['stars']} stars.")
        except (urllib.error.URLError, KeyError, RuntimeError, json.JSONDecodeError) as exc:
            print(f"Warning: failed to fetch live stats ({exc}); writing placeholder card.", file=sys.stderr)
    else:
        print("GITHUB_TOKEN not set; writing placeholder stats card.")

    svg = render_svg(stats, USERNAME)
    OUTPUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} ({len(svg)} bytes).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
