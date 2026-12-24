"""Add the decisions saved on the website to data/reviews/origin.jsonl.

    VERCHOL_PASSPHRASE=... python scripts/pull_reviews.py https://<site>.netlify.app

Only adds what is missing. Netlify runs it before each build, with --if-deployed: the very first
build has no site to ask yet.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

LOG = Path(__file__).resolve().parents[1] / "data" / "reviews" / "origin.jsonl"


def add_missing(log: Path, records: list[dict[str, str]]) -> int:
    old = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()] if log.exists() else []
    left = list(old)
    new = []
    for r in records:
        if r in left:
            left.remove(r)  # the same decision may have been made twice
        else:
            new.append(r)
    if new:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in new)
    return len(new)


def main() -> None:
    site, first = sys.argv[1].rstrip("/"), "--if-deployed" in sys.argv
    passphrase = os.environ.get("VERCHOL_PASSPHRASE", "").strip()
    if not passphrase:
        if first:
            print("VERCHOL_PASSPHRASE is not set: no decisions from the site are used")
            return
        raise SystemExit("Set VERCHOL_PASSPHRASE")
    request = Request(f"{site}/api/reviews?full", headers={"x-passphrase": quote(passphrase), "user-agent": "verchol"})
    try:
        with urlopen(request, timeout=30) as r:
            records = json.load(r)
    except HTTPError as e:
        if first and e.code == 404:
            print("No site to ask yet")
            return
        if e.code == 401:
            raise SystemExit("The passphrase is not right") from e
        raise
    print(f"{add_missing(LOG, records)} new decisions of {len(records)}")


if __name__ == "__main__":
    main()
