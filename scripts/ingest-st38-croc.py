#!/usr/bin/env python3
"""Host more ST-38 Crocodile lists from public 50-card dumps.

OPTCG.GG, Limitless, TCG PORTAL, OnePieceDB. Only 1 hosted leader + 50 cards,
no bans. Does not invent cards. Does not wipe existing pages.
"""

from __future__ import annotations

import importlib.util
import json
import re
import time
from datetime import date
from pathlib import Path

ROOT = Path("/workspace")
SITE = "https://onepiecedecklists.com"
LID = "ST38-001"
SINCE = "2026-12-14"
UNTIL = date.today().isoformat()
TODAY = UNTIL
TARGET = 80
OPTCG_PAGES = 24
PORTAL_GUIDES = ("クロコダイル", "ミスター・0", "ミスター0", "Mr.0", "Crocodile", "ST38")


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def in_window(day: str) -> bool:
    return bool(day) and SINCE <= day[:10] <= UNTIL


def croc_html() -> list[Path]:
    folder = ROOT / "decklists/st38-crocodile"
    if not folder.exists():
        return []
    return [p for p in folder.glob("*.html") if p.stem not in {"index"}]


def list_rels(found: list[dict], gen, before_n: int, index: dict) -> list[str]:
    leader = next(L for L in gen.LEADERS if L["id"] == LID)
    rels: list[str] = []
    seen: set[str] = set()

    def add(rel: str) -> None:
        if rel in seen:
            return
        if (ROOT / rel).exists():
            seen.add(rel)
            rels.append(rel)

    for item in found:
        slug = item.get("slug")
        if item.get("leader") == LID and slug:
            add(f"{leader['dir']}/{slug}.html")
    for row in (index.get(LID) or [])[before_n:]:
        slug = row.get("slug")
        if slug:
            add(f"{leader['dir']}/{slug}.html")
    return rels


def update_sitemaps(new_rels: list[str]) -> None:
    lists_path = ROOT / "sitemap-lists.xml"
    text = lists_path.read_text()
    existing = set(re.findall(r"<loc>([^<]+)</loc>", text))
    rows = []
    for rel in new_rels:
        loc = f"{SITE}/{rel.lstrip('/')}"
        if loc not in existing:
            rows.append(f"  <url><loc>{loc}</loc><lastmod>{TODAY}</lastmod></url>\n")
    if rows:
        text = text.replace("</urlset>", "".join(rows) + "</urlset>")
        lists_path.write_text(text if text.endswith("\n") else text + "\n")
    print("sitemap-lists added", len(rows), flush=True)
    core = (ROOT / "sitemap-core.xml").read_text()
    for loc in (
        f"{SITE}/",
        f"{SITE}/tier-list.html",
        f"{SITE}/recent.html",
        f"{SITE}/st37-st38-lists.html",
        f"{SITE}/decklists/st38-crocodile.html",
    ):
        if loc in core:
            core = re.sub(
                rf"(<url><loc>{re.escape(loc)}</loc><lastmod>)[^<]+",
                rf"\g<1>{TODAY}",
                core,
            )
    (ROOT / "sitemap-core.xml").write_text(core)


def try_optcg_row(gen, optcggg, commsrc, hosted, seen_keys, seen_urls, found, seen, row) -> bool:
    day = (row.get("event_date") or "")[:10]
    if day and not in_window(day):
        return False
    blob = " ".join(str(row.get(k) or "") for k in ("leader", "leader_id", "leaderId"))
    if LID not in blob.upper():
        return False
    event = row.get("event_name") or "OPTCG.GG event"
    if optcggg.SKIP_EVENT_RE.search(event):
        return False
    did = row.get("id") or ""
    if not did:
        return False
    source_url = f"{optcggg.SITE}/{did}".rstrip("/")
    if source_url in seen_urls:
        return False
    try:
        deck = optcggg.get_json(f"{optcggg.API}/{did}")
    except Exception as exc:  # noqa: BLE001
        print("fail", did, exc, flush=True)
        time.sleep(0.1)
        return False
    counts = optcggg.counts_from_deck(deck)
    lid = optcggg.leader_id(row, counts, hosted)
    main_n = sum(n for cid, n in counts.items() if cid != lid) if lid else 0
    banned = [cid for cid in counts if cid in gen.BANNED_CARDS]
    player = (row.get("player") or "Unknown").strip() or "Unknown"
    print("optcg croc", player, lid or "-", "cards", main_n, event[:40], day, flush=True)
    if lid != LID or counts.get(lid) != 1 or main_n != 50 or banned:
        time.sleep(0.08)
        return False
    if not gen.counts_are_legal(counts, lid):
        time.sleep(0.08)
        return False
    key = (lid, gen.slugify(player), day)
    if key in seen_keys:
        time.sleep(0.08)
        return False
    place = row.get("placement")
    place_bit = gen.ordinal(place) if isinstance(place, int) and place else "list"
    item = {
        "leader": lid,
        "kind": "web",
        "player": player,
        "title": f"{player} - {event}",
        "subtitle": f"Public OPTCG.GG list · {event} · {day}",
        "source_url": source_url,
        "slug": gen.slugify(f"optcggg-{place_bit}-{player}-{event}")[:70],
        "raw": " ".join(f"{n}x{cid}" for cid, n in counts.items()),
        "cards": main_n,
        "date": day,
    }
    before = len(found)
    commsrc.record(found, item, seen)
    if len(found) > before:
        seen_keys.add(key)
        seen_urls.add(source_url)
        time.sleep(0.08)
        return True
    time.sleep(0.08)
    return False


def collect_optcg(gen, commsrc, optcggg) -> list[dict]:
    hosted = {L["id"] for L in gen.LEADERS}
    seen_keys, seen_urls = optcggg.existing_index(gen)
    found: list[dict] = []
    seen: set[str] = set()
    print("=== OPTCG.GG ST38-001", SINCE, "to", UNTIL, "===", flush=True)
    data = optcggg.get_json(f"{optcggg.API}/paginated?page=1&page_size=20&search={LID}")
    batch = data.get("decklists") or []
    print("optcg search batch", len(batch), "total", data.get("total"), flush=True)
    for row in batch:
        try_optcg_row(gen, optcggg, commsrc, hosted, seen_keys, seen_urls, found, seen, row)
        if len(found) >= TARGET:
            break
    if len(found) < TARGET:
        for page in range(1, OPTCG_PAGES + 1):
            if len(found) >= TARGET:
                break
            data = optcggg.get_json(f"{optcggg.API}/paginated?page={page}&page_size=20")
            batch = data.get("decklists") or []
            if not batch:
                break
            print("optcg page", page, "batch", len(batch), "kept", len(found), flush=True)
            older = 0
            for row in batch:
                day = (row.get("event_date") or "")[:10]
                if day and day < SINCE:
                    older += 1
                    continue
                try_optcg_row(
                    gen, optcggg, commsrc, hosted, seen_keys, seen_urls, found, seen, row
                )
                if len(found) >= TARGET:
                    break
            if older and older == len(batch):
                break
            time.sleep(0.08)
    print("optcg croc candidates", len(found), flush=True)
    return found


def collect_portal(gen, commsrc, portal) -> list[dict]:
    hosted = {L["id"] for L in gen.LEADERS}
    known = portal.existing_urls()
    found: list[dict] = []
    seen: set[str] = set()
    print("=== TCG PORTAL ST38 Croc since", SINCE, "===", flush=True)
    rows = []
    page = 1
    while page <= 16:
        data = portal.get_json(f"{portal.API}?page={page}&limit=50")
        batch = data.get("tournamentDecks") or []
        if not batch:
            break
        stop = False
        for row in batch:
            day = (row.get("date") or "")[:10]
            guide = (row.get("deckGuide") or {}).get("name") or ""
            blob = " ".join(
                [
                    guide,
                    str(row.get("tournamentName") or ""),
                    str((row.get("deck") or {}).get("name") or ""),
                ]
            )
            if any(token in blob for token in PORTAL_GUIDES):
                rows.append(row)
            if day and day < SINCE:
                stop = True
                break
        print("portal croc page", page, "hits", len(rows), "stop", stop, flush=True)
        if stop:
            break
        page += 1
        time.sleep(0.1)
    for row in rows:
        if not row.get("deckId") and not row.get("deckData"):
            continue
        pid = row["id"]
        url = f"https://tcg-portal.jp/onepiece/tournament-results/{pid}"
        if url.rstrip("/") in known:
            continue
        try:
            html = portal.fetch(url)
        except Exception as exc:  # noqa: BLE001
            print("fail", pid, exc, flush=True)
            continue
        counts = portal.counts_from_html(html)
        lids = [cid for cid, n in counts.items() if cid in hosted and n == 1]
        lid = lids[0] if len(lids) == 1 else None
        main_n = sum(n for cid, n in counts.items() if cid != lid) if lid else 0
        banned = [cid for cid in counts if cid in gen.BANNED_CARDS]
        print("portal croc", pid, (row.get("date") or "")[:10], lid, "cards", main_n, flush=True)
        if lid != LID or counts.get(lid) != 1 or main_n != 50 or banned:
            time.sleep(0.1)
            continue
        if not gen.counts_are_legal(counts, lid):
            time.sleep(0.1)
            continue
        shop = (row.get("shop") or {}).get("name") or row.get("location") or "TCG PORTAL"
        event = row.get("tournamentName") or "Shop battle"
        day = (row.get("date") or "")[:10]
        item = {
            "leader": lid,
            "kind": "web",
            "player": shop,
            "title": f"ST38 Crocodile {event} - {shop}",
            "subtitle": f"Public TCG PORTAL list · {day}",
            "source_url": url,
            "slug": gen.slugify(f"tcgportal-{day}-{shop}-{pid[-6:]}")[:70],
            "raw": " ".join(f"{n}x{cid}" for cid, n in counts.items()),
            "cards": main_n,
            "date": day,
        }
        commsrc.record(found, item, seen)
        known.add(url.rstrip("/"))
        time.sleep(0.12)
    print("portal croc candidates", len(found), flush=True)
    return found


def main() -> None:
    gen = load("genlists", "/workspace/scripts/generate-tournament-lists.py")
    commsrc = load("commsrc", "/workspace/scripts/scrape-community-sources.py")
    more = load("morelists", "/workspace/scripts/add-more-tournament-lists.py")
    optcggg = load("optcggg", "/workspace/scripts/add-optcggg-lists.py")
    portal = load("portal", "/workspace/scripts/add-tcgportal-lists.py")
    opdb = load("opdb", "/workspace/scripts/add-onepiecedb-lists.py")
    rh = load("rebuild", "/workspace/scripts/rebuild-leader-hubs.py")
    banners = load("banners", "/workspace/scripts/compose-op18-banners.py")
    tier = load("tierlist", "/workspace/scripts/build-tier-list.py")
    up = load("upgrade", "/workspace/scripts/upgrade-public-pages.py")
    notes = load("notes", "/workspace/scripts/write-meta-notes.py")
    seo = load("seo", "/workspace/scripts/enhance-seo.py")
    stlists = load("stlists", "/workspace/scripts/build-st-lists.py")
    op18lists = load("op18lists", "/workspace/scripts/build-op18-lists.py")

    if LID not in {L["id"] for L in gen.LEADERS}:
        raise SystemExit("ST38-001 is not a hosted leader")

    before_pages = {p.name for p in croc_html()}
    print("croc pages before", len(before_pages), flush=True)

    found = collect_optcg(gen, commsrc, optcggg)
    found.extend(collect_portal(gen, commsrc, portal))

    print("=== OnePieceDB ST38 Croc ===", flush=True)
    opdb.LISTING = ["https://onepiecedb.io/category/leader/mr-0-crocodile-st38-001"]
    commsrc.OPDL_SLUGS = {"ST38-001": "mr-0-crocodile-st38-001"}
    seen_raw = {row["raw"] for row in found}
    for item in opdb.collect_lists(gen, commsrc):
        if item.get("leader") != LID:
            continue
        day = (item.get("date") or "")[:10]
        if day and day < SINCE:
            continue
        commsrc.record(found, item, seen_raw)
    if found:
        commsrc.write_lists(found)

    print("=== Limitless ST38-001 since", SINCE, "===", flush=True)
    index = more.load_index()
    before_n = len(index.get(LID) or [])
    index = more.fetch_more(
        index,
        pages=12,
        only_ids={LID},
        extra_limit=TARGET,
        per_event=999,
        since=SINCE,
        until=UNTIL,
        require_legal=True,
    )
    more.save_index(index)
    after_n = len(index.get(LID) or [])
    print("limitless croc", before_n, "->", after_n, flush=True)

    rels = list_rels(found, gen, before_n, index)
    after_pages = {p.name for p in croc_html()}
    new_files = sorted(after_pages - before_pages)
    print("new croc files", len(new_files), flush=True)

    rh.rebuild(only_ids={LID})
    print("=== banners ===", flush=True)
    banners.main()
    tier.patch_all_pages = lambda: 0
    tier.main()
    up.patch_home()
    up.patch_op17()
    stlists.main()
    notes.main()
    seo.write_search_page(seo.load_index())
    op18lists.main()
    update_sitemaps(rels)

    summary = {
        "window": {"since": SINCE, "until": UNTIL},
        "before": len(before_pages),
        "now": len(after_pages),
        "community": len(found),
        "limitless_gained": after_n - before_n,
        "pages": rels,
        "new_files": new_files,
    }
    (ROOT / "data/st38-croc-ingest-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print("st38 croc ingest", json.dumps({"hosted": len(rels), "now": len(after_pages)}), flush=True)


if __name__ == "__main__":
    main()
