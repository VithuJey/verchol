"""Download a dictionary's pages from DSAL into data/raw/<source>/ (git-ignored).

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

URL = "https://dsal.uchicago.edu/cgi-bin/app/{}_query.py?page={}"
SOURCES = {"dedr": ("burrow", 514), "mtl": ("tamil-lex", 4351)}  # app name, last page
MTL_MAIN = 3928  # the Lexicon's supplement follows, printed as S001-S423
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def printed(source: str, page: int) -> str:
    """The number the page itself carries."""
    return f"S{page - MTL_MAIN:03d}" if source == "mtl" and page > MTL_MAIN else str(page)


def fetch(app: str, page: int, tries: int = 4) -> str:
    for n in range(tries):
        try:
            with urllib.request.urlopen(URL.format(app, page), timeout=60) as r:
                return r.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
            time.sleep(5 * 2**n)
    raise AssertionError


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("source", choices=SOURCES)
    p.add_argument("--first", type=int, default=1)
    p.add_argument("--last", type=int)
    p.add_argument("--delay", type=float, default=2.0)
    a = p.parse_args()
    app, last = SOURCES[a.source]
    out = RAW / a.source
    out.mkdir(parents=True, exist_ok=True)
    for page in range(a.first, (a.last or last) + 1):
        f = out / f"{page:04d}.html"
        if f.exists():
            continue
        html = fetch(app, page)
        if f"Page {printed(a.source, page)}" not in html:
            raise SystemExit(f"page {page}: unexpected content")
        f.write_text(html, encoding="utf-8")
        if page % 50 == 0:
            print(f"page {page}", flush=True)
        time.sleep(a.delay)


if __name__ == "__main__":
    main()
