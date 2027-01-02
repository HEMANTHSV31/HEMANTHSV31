#!/usr/bin/env python3
"""Generate an animated GitHub contribution graph SVG with pixel-text artwork.

Replaces jasineri/gitartwork@v1 with a zero-dependency script that supports
light/dark themes, real contribution data via the GitHub GraphQL API (when
GITHUB_TOKEN is provided), and produces no external watermark links.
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
from typing import Dict, List, Tuple

USERNAME = os.environ.get("GITHUB_USERNAME", "HEMANTHSV31")
TEXT = os.environ.get("ARTWORK_TEXT", "HEMANTH").upper()
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
OUTPUT_PATH = Path(os.environ.get("OUTPUT_PATH", "gitartwork.svg"))

COLS = 53
ROWS = 7
CELL_SIZE = 11
CELL_GAP = 4
STEP = CELL_SIZE + CELL_GAP
PAD_X = 16
PAD_TOP = 26
PAD_BOTTOM = 16

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

# Crisp 5-row-tall bitmap font (rows 1..5 in the 7-row contribution grid).
FONT_5: Dict[str, List[str]] = {
    "A": ["0110", "1001", "1111", "1001", "1001"],
    "B": ["1110", "1001", "1110", "1001", "1110"],
    "C": ["0111", "1000", "1000", "1000", "0111"],
    "D": ["1110", "1001", "1001", "1001", "1110"],
    "E": ["1111", "1000", "1110", "1000", "1111"],
    "F": ["1111", "1000", "1110", "1000", "1000"],
    "G": ["0111", "1000", "1011", "1001", "0111"],
    "H": ["1001", "1001", "1111", "1001", "1001"],
    "I": ["111", "010", "010", "010", "111"],
    "J": ["0011", "0001", "0001", "1001", "0110"],
    "K": ["1001", "1010", "1100", "1010", "1001"],
    "L": ["1000", "1000", "1000", "1000", "1111"],
    "M": ["10001", "11011", "10101", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001"],
    "O": ["0110", "1001", "1001", "1001", "0110"],
    "P": ["1110", "1001", "1110", "1000", "1000"],
    "Q": ["0110", "1001", "1001", "1011", "0111"],
    "R": ["1110", "1001", "1110", "1010", "1001"],
    "S": ["0111", "1000", "0110", "0001", "1110"],
    "T": ["11111", "00100", "00100", "00100", "00100"],
    "U": ["1001", "1001", "1001", "1001", "0110"],
    "V": ["10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10101", "11011", "10001"],
    "X": ["10001", "01010", "00100", "01010", "10001"],
    "Y": ["10001", "01010", "00100", "00100", "00100"],
    "Z": ["1111", "0010", "0100", "1000", "1111"],
    "0": ["0110", "1011", "1001", "1101", "0110"],
    "1": ["010", "110", "010", "010", "111"],
    "2": ["1110", "0001", "0110", "1000", "1111"],
    "3": ["1110", "0001", "0110", "0001", "1110"],
    "4": ["1001", "1001", "1111", "0001", "0001"],
    "5": ["1111", "1000", "1110", "0001", "1110"],
    "6": ["0111", "1000", "1110", "1001", "0110"],
    "7": ["1111", "0001", "0010", "0100", "0100"],
    "8": ["0110", "1001", "0110", "1001", "0110"],
    "9": ["0110", "1001", "0111", "0001", "1110"],
    " ": ["00", "00", "00", "00", "00"],
    "-": ["000", "000", "111", "000", "000"],
}

# Wide 5-row-tall glyphs tuned so "HEMANTH" fills columns 3..51 (0-indexed 2..50)
# across a 53-column contribution grid with 2-column letter spacing.
FONT_WIDE: Dict[str, List[str]] = {
    "H": ["10001", "10001", "11111", "10001", "10001"],
    "E": ["11111", "10000", "11110", "10000", "11111"],
    "M": ["1000001", "1100011", "1010101", "1001001", "1000001"],
    "A": ["01110", "10001", "11111", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001"],
    "T": ["11111", "00100", "00100", "00100", "00100"],
}

GRAPHQL_QUERY = """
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


def fetch_contributions(username: str, token: str) -> Tuple[List[List[Tuple[str, int, int]]], int]:
    """Fetch contribution calendar via GitHub GraphQL API.

    Returns (weeks, total_contributions), where each week is a list of
    (iso_date, count, level) tuples.
    """
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{username}-gitartwork-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    if body.get("errors"):
        raise RuntimeError(f"GraphQL errors: {body['errors']}")

    calendar = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(calendar["totalContributions"])
    weeks: List[List[Tuple[str, int, int]]] = []
    for week in calendar["weeks"][-COLS:]:
        days = []
        for day in week["contributionDays"]:
            level = LEVEL_MAP.get(day["contributionLevel"], 0)
            days.append((day["date"], int(day["contributionCount"]), level))
        weeks.append(days)
    return weeks, total


def fallback_calendar() -> Tuple[List[List[Tuple[str, int, int]]], int]:
    """Return a decorative 53x7 green-shaded grid when no GITHUB_TOKEN is available."""
    today = date.today()
    start = today - timedelta(days=((today.weekday() + 1) % 7) + (COLS - 1) * 7)
    weeks: List[List[Tuple[str, int, int]]] = []
    for w in range(COLS):
        week = []
        for d in range(ROWS):
            cur = start + timedelta(days=w * 7 + d)
            level = (w * 7 + d * 13 + (w * d) % 5) % 4
            week.append((cur.isoformat(), 0, level))
        weeks.append(week)
    return weeks, 0


def build_text_mask(text: str, cols: int = COLS, rows: int = ROWS) -> Dict[Tuple[int, int], int]:
    """Return a dict mapping (col, row) -> glyph index for pixels spelling text.

    When all characters exist in FONT_WIDE and fit within cols - 4 (leaving a
    2-column margin on both left and right, i.e. 3rd column to 3rd-from-last),
    use FONT_WIDE with 2-column spacing. Otherwise fall back to FONT_5.
    """
    margin = 2
    gap = 1
    if text and all(ch in FONT_WIDE for ch in text):
        wide_glyphs = [FONT_WIDE[ch] for ch in text]
        wide_w = sum(len(g[0]) for g in wide_glyphs) + (len(wide_glyphs) - 1) * 2
        if wide_w <= cols - margin * 2:
            glyphs = wide_glyphs
            gap = 2
            total_width = wide_w
            start_col = (cols - total_width) // 2
        else:
            glyphs = [FONT_5[ch] for ch in text if ch in FONT_5]
            total_width = sum(len(g[0]) for g in glyphs) + (len(glyphs) - 1)
            start_col = max(0, (cols - total_width) // 2)
    else:
        glyphs = [FONT_5[ch] for ch in text if ch in FONT_5]
        if not glyphs:
            return {}
        total_width = sum(len(g[0]) for g in glyphs) + (len(glyphs) - 1)
        start_col = max(0, (cols - total_width) // 2)

    start_row = max(0, (rows - 5) // 2)

    mask: Dict[Tuple[int, int], int] = {}
    cursor = start_col
    for idx, glyph in enumerate(glyphs):
        gw = len(glyph[0])
        for r, row_bits in enumerate(glyph):
            for c, bit in enumerate(row_bits):
                if bit == "1":
                    col = cursor + c
                    row = start_row + r
                    if 0 <= col < cols and 0 <= row < rows:
                        mask[(col, row)] = idx
        cursor += gw + gap
    return mask


def render_svg(
    weeks: List[List[Tuple[str, int, int]]],
    total: int,
    text: str,
    username: str,
) -> str:
    cols = len(weeks)
    width = PAD_X * 2 + cols * STEP - CELL_GAP
    height = PAD_TOP + ROWS * STEP - CELL_GAP + PAD_BOTTOM
    mask = build_text_mask(text, cols=cols, rows=ROWS)

    header_right = (
        f"{total:,} contributions in the last year"
        if total > 0
        else html.escape(username)
    )

    rects: List[str] = []
    for col_idx, week in enumerate(weeks):
        x = PAD_X + col_idx * STEP
        for row_idx, (iso_date, count, level) in enumerate(week):
            y = PAD_TOP + row_idx * STEP
            title = html.escape(
                f"{count} contribution{'s' if count != 1 else ''} on {iso_date}"
                if total > 0
                else f"{iso_date}"
            )
            if (col_idx, row_idx) in mask:
                delay = round(((col_idx + row_idx) % cols) * 0.06, 2)
                rects.append(
                    f'<rect class="px" x="{x}" y="{y}" width="{CELL_SIZE}" height="{CELL_SIZE}" '
                    f'rx="2" ry="2" style="animation-delay:{delay}s">'
                    f"<title>{title}</title></rect>"
                )
            else:
                rects.append(
                    f'<rect class="bg l{level}" x="{x}" y="{y}" width="{CELL_SIZE}" height="{CELL_SIZE}" '
                    f'rx="2" ry="2"><title>{title}</title></rect>'
                )

    safe_user = html.escape(username)
    safe_text = html.escape(text)
    rects_str = "\n  ".join(rects)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{safe_user} contribution artwork: {safe_text}">
  <style>
    :root {{
      --bg-card: #ffffff;
      --border: #d0d7de;
      --text: #57606a;
      --c0: #d8f8de;
      --c1: #c2f2cb;
      --c2: #a7e9b4;
      --c3: #8ce09c;
      --c4: #72d486;
      --px-a: #1a7f37;
      --px-b: #116329;
      --px-c: #216e39;
      --stroke: rgba(27, 31, 35, 0.06);
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg-card: #0d1117;
        --border: #30363d;
        --text: #8b949e;
        --c0: #062115;
        --c1: #0a2e1d;
        --c2: #0e4429;
        --c3: #135834;
        --c4: #1a6f42;
        --px-a: #56d364;
        --px-b: #7ee787;
        --px-c: #39d353;
        --stroke: rgba(255, 255, 255, 0.04);
      }}
    }}
    .card {{ fill: var(--bg-card); stroke: var(--border); stroke-width: 1; }}
    .label {{ font: 600 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--text); }}
    .bg {{ stroke: var(--stroke); stroke-width: 1; }}
    .l0 {{ fill: var(--c0); }}
    .l1 {{ fill: var(--c1); }}
    .l2 {{ fill: var(--c2); }}
    .l3 {{ fill: var(--c3); }}
    .l4 {{ fill: var(--c4); }}
    .px {{
      fill: var(--px-a);
      stroke: var(--stroke);
      stroke-width: 1;
      animation: wave 3.2s ease-in-out infinite;
    }}
    @keyframes wave {{
      0%, 100% {{ fill: var(--px-c); opacity: 0.96; }}
      50% {{ fill: var(--px-b); opacity: 1; }}
    }}
  </style>
  <rect class="card" x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" ry="6"/>
  <text class="label" x="{PAD_X}" y="17">@{safe_user}</text>
  <text class="label" x="{width - PAD_X}" y="17" text-anchor="end">{header_right}</text>
  {rects_str}
</svg>
"""


def main() -> int:
    weeks: List[List[Tuple[str, int, int]]]
    total: int
    if TOKEN:
        try:
            weeks, total = fetch_contributions(USERNAME, TOKEN)
            print(f"Fetched {total} contributions across {len(weeks)} weeks for {USERNAME}.")
        except (urllib.error.URLError, KeyError, RuntimeError, json.JSONDecodeError) as exc:
            print(f"Warning: failed to fetch live contributions ({exc}); using fallback grid.", file=sys.stderr)
            weeks, total = fallback_calendar()
    else:
        print("GITHUB_TOKEN not set; generating fallback artwork grid.")
        weeks, total = fallback_calendar()

    svg = render_svg(weeks, total, TEXT, USERNAME)
    OUTPUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} ({len(svg)} bytes).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
