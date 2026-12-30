#!/usr/bin/env python3
"""Host up to 10 new complete lists per top-10 % played leader from last week.

Top 10 comes from the homepage OP-18 format-share pie. Window is today-7
through today. Sources: Limitless, OPDeckGuide EB05/OP18 dumps, OPTCG.GG,
TCG PORTAL, and OnePieceDB. Only writes 1 hosted leader + 50 cards with no
bans. Does not invent cards or wipe existing pages.
"""

from __future__ import annotations

import importlib.util
import json
import re
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path("/workspace")
SITE = "https://onepiecedecklists.com"
UA = "OnePieceDecklists/1.0 (+https://onepiecedecklists.com; public OPTCG list scrape)"
UNTIL = date.today().isoformat()
SINCE = (date.today() - timedelta(days=7)).isoformat()
PER_LEADER = 10
# Homepage pie order, excluding Other. Read at runtime from data/home-meta.json.
FALLBACK_TOP_IDS = (
    "OP18-021",  # Franky
    "ST38-001",  # ST38 Crocodile
    "OP09-042",  # Buggy
    "OP18-060",  # Saint Gunko
    "EB05-010",  # Nico Robin
    "OP13-004",  # Sabo
    "ST30-001",  # Luffy & Ace
    "OP14-001",  # Trafalgar Law
    "OP18-079",  # Spandam
    "OP13-001",  # RG Luffy
)


def load_top_ids() -> tuple[str, ...]:
    path = ROOT / "data/home-meta.json"
    if path.exists():
        data = json.loads(path.read_text())
        ids = tuple(
            row["id"]
            for row in data.get("pie") or []
            if row.get("id") and row.get("name") != "Other"
        )
        if len(ids) >= 10:
            return ids[:10]
    return FALLBACK_TOP_IDS


TOP_IDS = load_top_ids()
TOP_SET = set(TOP_IDS)
OPDECK_HUBS = (
    "https://opdeckguide.com/tournaments-decklists/",
    "https://opdeckguide.com/tournaments-decklists/eb05-op18-west/",
    "https://opdeckguide.com/tournaments-decklists/eb05-op18-east/",
)
OPDECK_HREF_RE = re.compile(
    r'href="(/tournaments-decklists/(?:eb05-op18-(?:east|west)|op1[67]-(?:east|west))/[^"#?]+)"'
)
NUM_DATE_RE = re.compile(r"(?:^|-)(\d{1,2})-(\d{1,2})(?:-|$)")
OPDB_LEADER_PAGES = (
    "https://onepiecedb.io/deck-search?sort=Newest",
    "https://onepiecedb.io/category/leader/buggy-op09-042",
    "https://onepiecedb.io/category/leader/franky-op18-021",
    "https://onepiecedb.io/category/leader/mr-0-crocodile-st38-001",
    "https://onepiecedb.io/category/leader/saint-gunko-op18-060",
    "https://onepiecedb.io/category/leader/nico-robin-eb05-010",
    "https://onepiecedb.io/category/leader/trafalgar-law-op14-001",
    "https://onepiecedb.io/category/leader/sabo-op13-004",
    "https://onepiecedb.io/category/leader/spandam-op18-079",
    "https://onepiecedb.io/category/leader/monkey-d-luffy-op13-001",
    "https://onepiecedb.io/category/leader/luffy-ace-st30-001",
    "https://onepiecedb.io/category/leader/spandam",
)


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def in_window(day: str) -> bool:
    return bool(day) and SINCE <= day[:10] <= UNTIL


def fetch_html(url: str, timeout: int = 22) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.read().decode("utf-8", "replace") if exc.fp else ""
    except Exception as exc:  # noqa: BLE001
        print("fetch fail", url, exc, flush=True)
        return ""


def date_from_opdeck_slug(slug_tail: str, opdeck) -> str:
    named = opdeck.date_from_slug(slug_tail)
    if named:
        return named
    m = NUM_DATE_RE.search(slug_tail)
    if not m:
        return ""
    month = int(m.group(1))
    day = int(m.group(2))
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return ""
    return f"2026-{month:02d}-{day:02d}"


EXISTING_KEYS: set[tuple[str, str, str]] = set()


def load_existing_keys(gen) -> None:
    EXISTING_KEYS.clear()
    for name in ("data/tournament-decks.json", "data/community-decks.json"):
        path = ROOT / name
        if not path.exists():
            continue
        data = json.loads(path.read_text())
        for lid, rows in data.items():
            for row in rows or []:
                player = gen.slugify(row.get("player") or "")
                day = (row.get("date") or "")[:10]
                if player and day:
                    EXISTING_KEYS.add((lid, player, day))


def keep_item(item: dict, per: dict[str, int], gen=None) -> bool:
    lid = item.get("leader") or ""
    if lid not in TOP_SET:
        return False
    if per[lid] >= PER_LEADER:
        return False
    day = (item.get("date") or "")[:10]
    if not in_window(day):
        return False
    if gen is not None:
        player = gen.slugify(item.get("player") or "")
        if player and (lid, player, day) in EXISTING_KEYS:
            return False
    return True


def add_item(found: list[dict], item: dict, seen: set[str], per: dict[str, int], commsrc, gen=None) -> bool:
    if not keep_item(item, per, gen):
        return False
    before = len(found)
    commsrc.record(found, item, seen)
    if len(found) > before:
        per[item["leader"]] += 1
        if gen is not None:
            player = gen.slugify(item.get("player") or "")
            day = (item.get("date") or "")[:10]
            if player and day:
                EXISTING_KEYS.add((item["leader"], player, day))
        return True
    return False


def collect_opdeck(gen, commsrc, opdeck, found, seen, per) -> None:
    hosted = {L["id"] for L in gen.LEADERS}
    comm = load("commlists", "/workspace/scripts/add-community-lists.py")
    paths: list[str] = []
    print("=== OPDeckGuide", SINCE, "to", UNTIL, "===", flush=True)
    for hub in OPDECK_HUBS:
        body = fetch_html(hub)
        for href in OPDECK_HREF_RE.findall(body):
            if href not in paths:
                paths.append(href)
        print("opdeck hub", hub.split(".com")[-1], "paths", len(paths), flush=True)
        time.sleep(0.1)
    known_slugs = opdeck.existing_slugs()
    for path in paths:
        if all(per[lid] >= PER_LEADER for lid in TOP_IDS):
            break
        slug_tail = path.rstrip("/").split("/")[-1]
        day = date_from_opdeck_slug(slug_tail, opdeck)
        if day and not in_window(day):
            continue
        slug = f"opdeck-{slug_tail}"[:70]
        if slug in known_slugs:
            continue
        url = "https://opdeckguide.com" + path
        body = fetch_html(url)
        sim = opdeck.SIM_RE.search(body)
        time.sleep(0.1)
        if not sim:
            print("no sim", path, flush=True)
            continue
        raw = " ".join(sim.group(1).split())
        counts = comm.parse_raw(raw)
        lids = [cid for cid in counts if cid in hosted]
        lid = lids[0] if len(lids) == 1 else None
        if not lid:
            ones = [cid for cid, n in counts.items() if n == 1 and cid in hosted]
            lid = ones[0] if len(ones) == 1 else None
        if not lid or lid not in TOP_SET or per[lid] >= PER_LEADER:
            continue
        if not gen.counts_are_legal(counts, lid):
            print("skip illegal opdeck", path, lid, flush=True)
            continue
        if not day:
            print("skip undated opdeck", path, flush=True)
            continue
        title_html = opdeck.TITLE_RE.search(body)
        h1 = opdeck.H1_RE.search(body)
        title = opdeck.clean(h1.group(1) if h1 else (title_html.group(1) if title_html else path))
        meta = {opdeck.clean(a): opdeck.clean(b) for a, b in opdeck.META_RE.findall(body)}
        player = meta.get("Author") or slug_tail.rsplit("-", 1)[-1]
        host = meta.get("Host") or meta.get("Location") or "OPDeckGuide"
        item = {
            "leader": lid,
            "kind": "web",
            "player": player,
            "title": title if title else slug_tail,
            "subtitle": f"{host} · public list from OPDeckGuide · {day}",
            "source_url": url,
            "slug": slug,
            "raw": " ".join(f"{n}x{cid}" for cid, n in counts.items()),
            "cards": sum(n for cid, n in counts.items() if cid != lid),
            "date": day,
        }
        add_item(found, item, seen, per, commsrc, gen)


def collect_optcg(gen, commsrc, optcggg, found, seen, per) -> None:
    hosted = {L["id"] for L in gen.LEADERS}
    seen_keys, seen_urls = optcggg.existing_index(gen)
    print("=== OPTCG.GG", SINCE, "to", UNTIL, "===", flush=True)
    for lid in TOP_IDS:
        if per[lid] >= PER_LEADER:
            continue
        for page in range(1, 6):
            if per[lid] >= PER_LEADER:
                break
            try:
                data = optcggg.get_json(
                    f"{optcggg.API}/paginated?page={page}&page_size=20&search={lid}"
                )
            except Exception as exc:  # noqa: BLE001
                print("optcg search fail", lid, page, exc, flush=True)
                break
            batch = data.get("decklists") or []
            if not batch:
                break
            older = 0
            for row in batch:
                blob = " ".join(str(row.get(k) or "") for k in ("leader", "leader_id", "leaderId"))
                if lid not in blob.upper():
                    continue
                day = (row.get("event_date") or "")[:10]
                if day and day < SINCE:
                    older += 1
                    continue
                if not in_window(day) or per[lid] >= PER_LEADER:
                    continue
                event = row.get("event_name") or "OPTCG.GG event"
                if optcggg.SKIP_EVENT_RE.search(event):
                    continue
                did = row.get("id") or ""
                if not did:
                    continue
                source_url = f"{optcggg.SITE}/{did}".rstrip("/")
                if source_url in seen_urls:
                    continue
                try:
                    deck = optcggg.get_json(f"{optcggg.API}/{did}")
                except Exception as exc:  # noqa: BLE001
                    print("fail", did, exc, flush=True)
                    time.sleep(0.1)
                    continue
                counts = optcggg.counts_from_deck(deck)
                got = optcggg.leader_id(row, counts, hosted)
                player = (row.get("player") or "Unknown").strip() or "Unknown"
                print("optcg", player, got or "-", event[:36], day, flush=True)
                if got != lid or not gen.counts_are_legal(counts, lid):
                    time.sleep(0.08)
                    continue
                key = (lid, gen.slugify(player), day)
                if key in seen_keys:
                    print("skip dup", player, lid, day, flush=True)
                    time.sleep(0.08)
                    continue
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
                    "cards": sum(n for cid, n in counts.items() if cid != lid),
                    "date": day,
                }
                if add_item(found, item, seen, per, commsrc, gen):
                    seen_keys.add(key)
                    seen_urls.add(source_url)
                time.sleep(0.08)
            if older and older == len(batch):
                break
            time.sleep(0.08)


def collect_portal(gen, commsrc, portal, found, seen, per) -> None:
    hosted = {L["id"] for L in gen.LEADERS}
    known = portal.existing_urls()
    print("=== TCG PORTAL", SINCE, "to", UNTIL, "===", flush=True)
    portal.SINCE = SINCE
    rows = portal.collect_rows()
    for row in rows:
        if all(per[lid] >= PER_LEADER for lid in TOP_IDS):
            break
        if not row.get("deckId") and not row.get("deckData"):
            continue
        day = (row.get("date") or "")[:10]
        if not in_window(day):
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
        if not lid or lid not in TOP_SET or per[lid] >= PER_LEADER:
            time.sleep(0.1)
            continue
        if not gen.counts_are_legal(counts, lid):
            time.sleep(0.1)
            continue
        shop = (row.get("shop") or {}).get("name") or row.get("location") or "TCG PORTAL"
        event = row.get("tournamentName") or "Shop battle"
        guide = (row.get("deckGuide") or {}).get("name") or lid
        item = {
            "leader": lid,
            "kind": "web",
            "player": shop,
            "title": f"{guide} {event} winner - {shop}",
            "subtitle": f"Public TCG PORTAL list · {day}",
            "source_url": url,
            "slug": gen.slugify(f"tcgportal-{day}-{shop}-{pid[-6:]}")[:70],
            "raw": " ".join(f"{n}x{cid}" for cid, n in counts.items()),
            "cards": sum(n for cid, n in counts.items() if cid != lid),
            "date": day,
        }
        if add_item(found, item, seen, per, commsrc, gen):
            known.add(url.rstrip("/"))
        time.sleep(0.12)


def collect_opdb(gen, commsrc, opdb, found, seen, per) -> None:
    hosted = {L["id"] for L in gen.LEADERS}
    existing = opdb.existing_urls()
    print("=== OnePieceDB", SINCE, "to", UNTIL, "===", flush=True)
    urls: list[str] = []
    for page in OPDB_LEADER_PAGES:
        body = fetch_html(page)
        for href in opdb.DECK_HREF_RE.findall(body):
            if href not in urls:
                urls.append(href)
        print("opdb list", page.split(".io")[-1][:48], "urls", len(urls), flush=True)
        time.sleep(0.12)
    for url in urls:
        if all(per[lid] >= PER_LEADER for lid in TOP_IDS):
            break
        if url in existing:
            continue
        try:
            item = opdb.parse_page(url, hosted, gen, commsrc)
        except Exception as exc:  # noqa: BLE001
            print("fail", url, exc, flush=True)
            time.sleep(0.12)
            continue
        time.sleep(0.12)
        if not item:
            continue
        add_item(found, item, seen, per, commsrc, gen)


def list_rels(found: list[dict], gen, before: dict, index: dict) -> list[str]:
    by_id = {L["id"]: L for L in gen.LEADERS}
    rels: list[str] = []
    seen: set[str] = set()

    def add(rel: str) -> None:
        if rel in seen:
            return
        if (ROOT / rel).exists():
            seen.add(rel)
            rels.append(rel)

    for item in found:
        leader = by_id.get(item.get("leader") or "")
        slug = item.get("slug")
        if leader and slug:
            add(f"{leader['dir']}/{slug}.html")
    for lid, rows in index.items():
        leader = by_id.get(lid)
        if not leader:
            continue
        old_n = before.get(lid, 0)
        for row in (rows or [])[old_n:]:
            slug = row.get("slug")
            if slug:
                add(f"{leader['dir']}/{slug}.html")
    return rels


def update_sitemaps(new_rels: list[str]) -> None:
    today = date.today().isoformat()
    lists_path = ROOT / "sitemap-lists.xml"
    text = lists_path.read_text()
    existing = set(re.findall(r"<loc>([^<]+)</loc>", text))
    rows = []
    for rel in new_rels:
        loc = f"{SITE}/{rel.lstrip('/')}"
        if loc not in existing:
            rows.append(f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod></url>\n")
    if rows:
        text = text.replace("</urlset>", "".join(rows) + "</urlset>")
        lists_path.write_text(text if text.endswith("\n") else text + "\n")
    print("sitemap-lists added", len(rows), flush=True)
    core = (ROOT / "sitemap-core.xml").read_text()
    for loc in (
        f"{SITE}/",
        f"{SITE}/tier-list.html",
        f"{SITE}/recent.html",
        f"{SITE}/op18-lists.html",
    ):
        if loc in core:
            core = re.sub(
                rf"(<url><loc>{re.escape(loc)}</loc><lastmod>)[^<]+",
                rf"\g<1>{today}",
                core,
            )
    (ROOT / "sitemap-core.xml").write_text(core)
    idx = (ROOT / "sitemap.xml").read_text()
    idx = re.sub(r"(sitemap-core.xml</loc><lastmod>)[^<]+", rf"\g<1>{today}", idx)
    idx = re.sub(r"(sitemap-lists.xml</loc><lastmod>)[^<]+", rf"\g<1>{today}", idx)
    (ROOT / "sitemap.xml").write_text(idx)


def main() -> None:
    gen = load("genlists", "/workspace/scripts/generate-tournament-lists.py")
    commsrc = load("commsrc", "/workspace/scripts/scrape-community-sources.py")
    more = load("morelists", "/workspace/scripts/add-more-tournament-lists.py")
    optcggg = load("optcggg", "/workspace/scripts/add-optcggg-lists.py")
    portal = load("portal", "/workspace/scripts/add-tcgportal-lists.py")
    opdb = load("opdb", "/workspace/scripts/add-onepiecedb-lists.py")
    opdeck = load("opdeck", "/workspace/scripts/add-opdeckguide-lists.py")
    rh = load("rebuild", "/workspace/scripts/rebuild-leader-hubs.py")
    tier = load("tierlist", "/workspace/scripts/build-tier-list.py")
    up = load("upgrade", "/workspace/scripts/upgrade-public-pages.py")
    notes = load("notes", "/workspace/scripts/write-meta-notes.py")
    seo = load("seo", "/workspace/scripts/enhance-seo.py")
    op18lists = load("op18lists", "/workspace/scripts/build-op18-lists.py")
    egbbuild = load("egbbuild", "/workspace/scripts/build-egb.py")

    by_id = {L["id"]: L for L in gen.LEADERS}
    missing = [lid for lid in TOP_IDS if lid not in by_id]
    if missing:
        raise SystemExit(f"missing hosted leaders: {missing}")

    print("=== top 10 last week", SINCE, "to", UNTIL, "cap", PER_LEADER, "===", flush=True)
    print("leaders", [(lid, by_id[lid]["name"]) for lid in TOP_IDS], flush=True)
    load_existing_keys(gen)

    per: dict[str, int] = defaultdict(int)
    found: list[dict] = []
    seen: set[str] = set()

    print("=== Limitless ===", flush=True)
    index = more.load_index()
    before = {lid: len(index.get(lid) or []) for lid in {L["id"] for L in gen.LEADERS}}
    index = more.fetch_more(
        index,
        pages=4,
        only_ids=TOP_SET,
        extra_limit=PER_LEADER,
        per_event=999,
        since=SINCE,
        until=UNTIL,
        require_legal=True,
    )
    more.save_index(index)
    after = {lid: len(index.get(lid) or []) for lid in before}
    for lid in TOP_IDS:
        gained = after[lid] - before[lid]
        if gained:
            per[lid] += gained
    print("limitless per leader", {lid: per[lid] for lid in TOP_IDS}, flush=True)

    collect_opdeck(gen, commsrc, opdeck, found, seen, per)
    collect_optcg(gen, commsrc, optcggg, found, seen, per)
    collect_portal(gen, commsrc, portal, found, seen, per)
    collect_opdb(gen, commsrc, opdb, found, seen, per)

    if found:
        commsrc.write_lists(found)

    changed = {lid for lid in before if after[lid] > before[lid]}
    changed |= {item.get("leader") for item in found if item.get("leader")}
    changed.discard(None)

    rels = list_rels(found, gen, before, index)
    print("changed leaders", sorted(changed), flush=True)
    print("per-leader new", {lid: per[lid] for lid in TOP_IDS}, flush=True)
    print("hosted pages", len(rels), flush=True)

    if changed:
        rh.rebuild(only_ids=changed)
    tier.patch_all_pages = lambda: 0
    tier.main()
    up.patch_home()
    up.patch_op17()
    notes.main()
    seo.write_search_page(seo.load_index())
    op18lists.main()
    egbbuild.main()
    update_sitemaps(rels)

    summary = {
        "window": {"since": SINCE, "until": UNTIL},
        "per_leader_cap": PER_LEADER,
        "top_ids": list(TOP_IDS),
        "community": len(found),
        "limitless": {lid: after[lid] - before[lid] for lid in TOP_IDS},
        "per_leader": {lid: per[lid] for lid in TOP_IDS},
        "changed_leaders": sorted(changed),
        "pages": rels,
    }
    (ROOT / "data/top10-last-week-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    (ROOT / f"data/top10-last-week-{UNTIL}-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print("top10 last week", json.dumps({"hosted": len(rels), "per_leader": summary["per_leader"]}), flush=True)


if __name__ == "__main__":
    main()
