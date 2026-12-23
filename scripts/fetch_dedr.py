"""Download DEDR pages from DSAL into data/raw/dedr/ (git-ignored).

Slow on purpose: one request every --delay seconds, and cached pages are never
fetched again. The site's robots.txt disallows /cgi-bin/ for crawlers; the
project owner decided on extraction (CLAUDE.md, "Data").
"""

from __future__ import annotations

import argparse
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://dsal.uchicago.edu/cgi-bin/app/burrow_query.py?page={}"
OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "dedr"


def fetch(page: int, tries: int = 4) -> str:
    for n in range(tries):
        try:
            with urllib.request.urlopen(URL.format(page), timeout=60) as r:
                return r.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
            time.sleep(5 * 2**n)
    raise AssertionError


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--first", type=int, default=1)
    p.add_argument("--last", type=int, default=514)  # 514 is the last page
    p.add_argument("--delay", type=float, default=2.0)
    a = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for page in range(a.first, a.last + 1):
        f = OUT / f"{page:04d}.html"
        if f.exists():
            continue
        html = fetch(page)
        if 'class="new_p"' not in html and 'class="p"' not in html and f"Page {page}" not in html:
            raise SystemExit(f"page {page}: unexpected content")
        f.write_text(html, encoding="utf-8")
        if page % 50 == 0:
            print(f"page {page}", flush=True)
        time.sleep(a.delay)


if __name__ == "__main__":
    main()
