#!/usr/bin/env python3
"""Stamp crawler-visible affiliate chrome onto every public HTML page.

Impact and similar reviewers often fetch HTML without running JavaScript.
Legal links and FTC disclosure therefore have to live in the source, not
only in site.js. Safe to re-run.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path("/workspace")
spec = importlib.util.spec_from_file_location("seocommon", ROOT / "scripts" / "seo_common.py")
seo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seo)

SKIP_PARTS = {".git", "scripts", "node_modules", "discord-bot", "ballkeep"}
SKIP_FILES = {"shop/custom-leaders.html", "newsletter/index.html"}


def public_html() -> list[Path]:
    out = []
    for p in ROOT.rglob("*.html"):
        if any(part in p.parts for part in SKIP_PARTS):
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in SKIP_FILES:
            continue
        out.append(p)
    return out


def main() -> None:
    changed = 0
    for path in public_html():
        text = path.read_text(errors="replace")
        new = seo.stamp_affiliate_chrome(text)
        if new != text:
            path.write_text(new)
            changed += 1
    print("stamped", changed, "of", len(public_html()), "html files")


if __name__ == "__main__":
    main()
