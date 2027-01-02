#!/usr/bin/env python3
"""Update the Daily Tech Meme section in README.md using meme-api.com.

Fetches SFW, non-spoiler memes from r/ProgrammerHumor, picks the highest-upvoted
direct image candidate, and updates only the block between:
    <!-- DAILY-MEME:START -->
    <!-- DAILY-MEME:END -->
If the API is unreachable, README.md is left untouched.
"""

from __future__ import annotations

import html
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

README_PATH = Path("README.md")
START_MARKER = "<!-- DAILY-MEME:START -->"
END_MARKER = "<!-- DAILY-MEME:END -->"
API_URL = "https://meme-api.com/gimme/ProgrammerHumor/10"

ALLOWED_IMAGE_HOSTS = {"i.redd.it", "i.imgur.com"}
ALLOWED_POST_HOSTS = {"redd.it", "reddit.com", "www.reddit.com"}
ALLOWED_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def is_valid_image_url(raw_url: str) -> bool:
    parsed = urllib.parse.urlparse(raw_url)
    host = parsed.netloc.lower().removeprefix("www.")
    return (
        parsed.scheme == "https"
        and host in ALLOWED_IMAGE_HOSTS
        and parsed.path.lower().endswith(ALLOWED_EXTS)
    )


def is_valid_post_url(raw_url: str) -> bool:
    parsed = urllib.parse.urlparse(raw_url)
    host = parsed.netloc.lower()
    return parsed.scheme == "https" and host in ALLOWED_POST_HOSTS


def fetch_best_meme(timeout: int = 12) -> Optional[Dict[str, object]]:
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "HEMANTHSV31-profile-daily-meme"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    raw_memes: List[Dict[str, object]] = payload.get("memes") or ([payload] if payload.get("url") else [])
    candidates = [
        m
        for m in raw_memes
        if m.get("nsfw") is False
        and m.get("spoiler") is False
        and isinstance(m.get("url"), str)
        and is_valid_image_url(m["url"])
        and isinstance(m.get("title"), str)
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda m: int(m.get("ups") or 0), reverse=True)
    return candidates[0]


def format_block(meme: Dict[str, object]) -> str:
    title = html.escape(str(meme["title"]).strip(), quote=True)
    img_url = html.escape(str(meme["url"]).strip(), quote=True)
    post_url = str(meme.get("postLink") or "").strip()
    subreddit = html.escape(str(meme.get("subreddit") or "ProgrammerHumor"), quote=True)

    img_tag = f'<img src="{img_url}" alt="{title}" width="420" />'
    if is_valid_post_url(post_url):
        safe_post = html.escape(post_url, quote=True)
        body = f'<a href="{safe_post}">{img_tag}</a>'
        caption = f'<sub>{title} · via <a href="{safe_post}">r/{subreddit}</a></sub>'
    else:
        body = img_tag
        caption = f"<sub>{title} · r/{subreddit}</sub>"

    return (
        f"{START_MARKER}\n"
        f'<p align="center">\n'
        f"  {body}<br/>\n"
        f"  {caption}\n"
        f"</p>\n"
        f"{END_MARKER}"
    )


def update_readme(readme_path: Path, new_block: str) -> bool:
    content = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        flags=re.DOTALL,
    )
    if not pattern.search(content):
        print(f"Markers not found in {readme_path}; skipping update.", file=sys.stderr)
        return False

    updated = pattern.sub(lambda _: new_block, content, count=1)
    if updated == content:
        print("README.md meme block unchanged.")
        return False
    readme_path.write_text(updated, encoding="utf-8")
    print(f"Updated {readme_path} with new daily tech meme.")
    return True


def main() -> int:
    try:
        meme = fetch_best_meme()
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        print(f"Warning: could not fetch daily meme ({exc}); leaving README.md unchanged.", file=sys.stderr)
        return 0

    if not meme:
        print("No valid SFW meme found; leaving README.md unchanged.", file=sys.stderr)
        return 0

    block = format_block(meme)
    update_readme(README_PATH, block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
