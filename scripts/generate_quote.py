#!/usr/bin/env python3
"""Generate an illustrated, GitHub-native Daily Tech Quote & News SVG card.

Matches stats.svg and gitartwork.svg visually (823px width, 1px border,
GitHub system font stack, automatic light/dark mode via prefers-color-scheme).
- Always picks a strictly tech/engineering quote rotated daily by UTC date.
- Optionally fetches the current #1 tech story from the free, unauthenticated
  Hacker News API (falls back gracefully when offline).
"""

from __future__ import annotations

import html
import json
import os
import sys
import textwrap
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

OUTPUT_PATH = Path(os.environ.get("QUOTE_OUTPUT_PATH", "quote.svg"))

WIDTH = 823
ART_W = 148
CONTENT_X = ART_W + 28
CONTENT_W = WIDTH - CONTENT_X - 24

# Strictly software engineering, systems, and technology quotes.
TECH_QUOTES: List[Tuple[str, str]] = [
    ("Simplicity is prerequisite for reliability.", "Edsger W. Dijkstra"),
    ("Programs must be written for people to read, and only incidentally for machines to execute.", "Harold Abelson"),
    ("Make it work, make it right, make it fast.", "Kent Beck"),
    ("Premature optimization is the root of all evil.", "Donald Knuth"),
    ("First, solve the problem. Then, write the code.", "John Johnson"),
    ("The best code is no code at all.", "Jeff Atwood"),
    ("Controlling complexity is the essence of computer programming.", "Brian Kernighan"),
    ("A complex system that works is invariably found to have evolved from a simple system that worked.", "John Gall"),
    ("Talk is cheap. Show me the code.", "Linus Torvalds"),
    ("Bad programmers worry about the code. Good programmers worry about data structures and their relationships.", "Linus Torvalds"),
    ("Any fool can write code that a computer can understand. Good programmers write code that humans can understand.", "Martin Fowler"),
    ("Optimism is an occupational hazard of programming: feedback is the treatment.", "Kent Beck"),
    ("Deleted code is debugged code.", "Jeff Sickel"),
    ("Debugging is twice as hard as writing the code in the first place.", "Brian Kernighan"),
    ("Before software can be reusable it first has to be usable.", "Ralph Johnson"),
    ("Software is eating the world.", "Marc Andreessen"),
    ("Given enough eyeballs, all bugs are shallow.", "Eric S. Raymond"),
    ("Good software, like wine, takes time.", "Joel Spolsky"),
    ("Adding manpower to a late software project makes it later.", "Fred Brooks"),
    ("There are only two hard things in Computer Science: cache invalidation and naming things.", "Phil Karlton"),
    ("Move fast with stable infrastructure.", "Engineering Principle"),
    ("In theory, theory and practice are the same. In practice, they are not.", "Yogi Berra / CS Lore"),
    ("The most dangerous phrase in the language is: we've always done it this way.", "Grace Hopper"),
    ("Hardware eventually fails. Software eventually works.", "Michael Hartung"),
    ("Measuring programming progress by lines of code is like measuring aircraft building progress by weight.", "Bill Gates"),
    ("Fast, good, cheap: pick any two.", "Systems Engineering Maxim"),
    ("Everything fails, all the time.", "Werner Vogels"),
    ("You build it, you run it.", "Werner Vogels"),
    ("Design for failure and nothing fails.", "Distributed Systems Principle"),
    ("Clean code always looks like it was written by someone who cares.", "Robert C. Martin"),
    ("The computer was born to solve problems that did not exist before.", "Bill Gates"),
]


def pick_quote() -> Tuple[str, str]:
    day_index = datetime.now(timezone.utc).toordinal()
    return TECH_QUOTES[day_index % len(TECH_QUOTES)]


def fetch_top_tech_news(timeout: int = 8) -> Optional[Tuple[str, str]]:
    """Fetch the #1 story from Hacker News API. Returns (title, domain) or None."""
    try:
        req = urllib.request.Request(
            "https://hacker-news.firebaseio.com/v0/topstories.json",
            headers={"User-Agent": "github-profile-tech-card"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ids = json.loads(resp.read().decode("utf-8"))
        for story_id in ids[:8]:
            item_req = urllib.request.Request(
                f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json",
                headers={"User-Agent": "github-profile-tech-card"},
            )
            with urllib.request.urlopen(item_req, timeout=timeout) as item_resp:
                item = json.loads(item_resp.read().decode("utf-8"))
            if not item or item.get("type") != "story" or not item.get("title"):
                continue
            title = str(item["title"]).strip()
            raw_url = str(item.get("url", "")).strip()
            domain = urllib.parse.urlparse(raw_url).netloc.removeprefix("www.") if raw_url else "news.ycombinator.com"
            return title, domain
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"Info: skipping live tech news fetch ({exc}).", file=sys.stderr)
    return None


def truncate(text: str, max_chars: int) -> str:
    return text if len(text) <= max_chars else text[: max_chars - 1].rstrip() + "…"


def render_svg(quote: str, author: str, news: Optional[Tuple[str, str]]) -> str:
    q_lines = textwrap.wrap(f"\u201c{quote}\u201d", width=66)[:3]
    line_h = 22
    q_start_y = 54
    author_y = q_start_y + len(q_lines) * line_h + 6

    if news:
        news_title, news_domain = news
        divider_y = author_y + 18
        news_label_y = divider_y + 22
        news_text_y = news_label_y + 18
        height = max(148, news_text_y + 20)
        news_block = (
            f'<line class="line" x1="{CONTENT_X}" y1="{divider_y}" x2="{WIDTH - 24}" y2="{divider_y}"/>\n'
            f'  <text class="tag" x="{CONTENT_X}" y="{news_label_y}">TOP TECH NEWS · {html.escape(news_domain.upper())}</text>\n'
            f'  <text class="news" x="{CONTENT_X}" y="{news_text_y}">{html.escape(truncate(news_title, 78))}</text>'
        )
    else:
        height = max(136, author_y + 26)
        news_block = ""

    # Center illustration vertically inside left panel.
    art_cy = height / 2

    q_svg = "\n  ".join(
        f'<text class="quote" x="{CONTENT_X}" y="{q_start_y + i * line_h}">{html.escape(line)}</text>'
        for i, line in enumerate(q_lines)
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="Daily tech quote and news">
  <style>
    :root {{
      --bg-card: #ffffff;
      --art-bg: #f6f8fa;
      --border: #d0d7de;
      --divider: #e5e9ee;
      --text: #1f2328;
      --muted: #57606a;
      --accent: #1a7f37;
      --accent-soft: rgba(26, 127, 55, 0.14);
      --wire: rgba(26, 127, 55, 0.45);
      --dot: rgba(87, 96, 106, 0.18);
      --term-bg: #ffffff;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg-card: #0d1117;
        --art-bg: #161b22;
        --border: #30363d;
        --divider: #21262d;
        --text: #e6edf3;
        --muted: #8b949e;
        --accent: #39d353;
        --accent-soft: rgba(57, 211, 83, 0.14);
        --wire: rgba(57, 211, 83, 0.5);
        --dot: rgba(139, 148, 158, 0.18);
        --term-bg: #0d1117;
      }}
    }}
    .card {{ fill: var(--bg-card); stroke: var(--border); stroke-width: 1; }}
    .art-bg {{ fill: var(--art-bg); }}
    .line {{ stroke: var(--divider); stroke-width: 1; }}
    .wire {{ stroke: var(--wire); stroke-width: 1.5; fill: none; }}
    .node {{ fill: var(--accent); }}
    .node-ring {{ fill: var(--accent-soft); }}
    .dot {{ fill: var(--dot); }}
    .term {{ fill: var(--term-bg); stroke: var(--border); stroke-width: 1.2; }}
    .prompt {{ font: 700 13px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: var(--accent); }}
    .tag {{ font: 700 10px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; letter-spacing: 0.08em; fill: var(--accent); }}
    .quote {{ font: 500 15px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--text); }}
    .author {{ font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--muted); }}
    .news {{ font: 500 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: var(--text); }}
  </style>
  <defs>
    <clipPath id="artClip">
      <rect x="1" y="1" width="{ART_W - 1}" height="{height - 2}" rx="5" ry="5"/>
    </clipPath>
    <pattern id="dotGrid" width="14" height="14" patternUnits="userSpaceOnUse">
      <circle class="dot" cx="7" cy="7" r="1"/>
    </pattern>
  </defs>

  <rect class="card" x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="6" ry="6"/>

  <!-- Left illustrated tech graphic -->
  <g clip-path="url(#artClip)">
    <rect class="art-bg" x="1" y="1" width="{ART_W}" height="{height - 2}"/>
    <rect x="1" y="1" width="{ART_W}" height="{height - 2}" fill="url(#dotGrid)"/>
    <!-- Circuit wires -->
    <path class="wire" d="M 18 {art_cy - 34:.1f} L 44 {art_cy - 34:.1f} L 54 {art_cy - 18:.1f}"/>
    <path class="wire" d="M 94 {art_cy - 18:.1f} L 106 {art_cy - 34:.1f} L 130 {art_cy - 34:.1f}"/>
    <path class="wire" d="M 18 {art_cy + 34:.1f} L 44 {art_cy + 34:.1f} L 54 {art_cy + 18:.1f}"/>
    <path class="wire" d="M 94 {art_cy + 18:.1f} L 106 {art_cy + 34:.1f} L 130 {art_cy + 34:.1f}"/>
    <!-- Circuit nodes -->
    <circle class="node-ring" cx="18" cy="{art_cy - 34:.1f}" r="6"/><circle class="node" cx="18" cy="{art_cy - 34:.1f}" r="2.5"/>
    <circle class="node-ring" cx="130" cy="{art_cy - 34:.1f}" r="6"/><circle class="node" cx="130" cy="{art_cy - 34:.1f}" r="2.5"/>
    <circle class="node-ring" cx="18" cy="{art_cy + 34:.1f}" r="6"/><circle class="node" cx="18" cy="{art_cy + 34:.1f}" r="2.5"/>
    <circle class="node-ring" cx="130" cy="{art_cy + 34:.1f}" r="6"/><circle class="node" cx="130" cy="{art_cy + 34:.1f}" r="2.5"/>
    <!-- Center terminal tile -->
    <rect class="term" x="46" y="{art_cy - 24:.1f}" width="56" height="48" rx="8"/>
    <circle cx="56" cy="{art_cy - 15:.1f}" r="2" fill="#ff5f56"/>
    <circle cx="63" cy="{art_cy - 15:.1f}" r="2" fill="#ffbd2e"/>
    <circle cx="70" cy="{art_cy - 15:.1f}" r="2" fill="#27c93f"/>
    <line class="line" x1="46" y1="{art_cy - 9:.1f}" x2="102" y2="{art_cy - 9:.1f}"/>
    <text class="prompt" x="74" y="{art_cy + 13:.1f}" text-anchor="middle">&gt;_</text>
  </g>
  <line class="line" x1="{ART_W}" y1="1" x2="{ART_W}" y2="{height - 1}"/>

  <!-- Right tech quote & optional live tech news -->
  <text class="tag" x="{CONTENT_X}" y="28">DAILY TECH QUOTE</text>
  {q_svg}
  <text class="author" x="{CONTENT_X}" y="{author_y}">— {html.escape(author)}</text>
  {news_block}
</svg>
"""


def main() -> int:
    quote, author = pick_quote()
    news = fetch_top_tech_news()
    svg = render_svg(quote, author, news)
    OUTPUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} ({len(svg)} bytes) | quote: {author} | news: {'yes' if news else 'offline'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
