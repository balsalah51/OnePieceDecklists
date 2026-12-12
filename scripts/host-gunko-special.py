#!/usr/bin/env python3
"""Scrape Saint Gunko lists, host a GUNKO aggregate, and refresh banners/pies.

Needs at least 20 new complete 50-card OP18-060 pages versus the snapshot in
/tmp/gunko-before.txt (or the current folder if that file is missing). The
GUNKO page averages those 20 lists and keeps Sleeptids (OP18-093) unlimited.
Does not invent cards. Does not wipe existing pages.
"""

from __future__ import annotations

import importlib.util
import json
import re
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path("/workspace")
LID = "OP18-060"
NEED = 20
SINCE = "2026-11-01"
UNTIL = date.today().isoformat()
TODAY = UNTIL
SITE = "https://onepiecedecklists.com"
BEFORE_PATH = Path("/tmp/gunko-before.txt")
GUNKO_DIR = ROOT / "decklists/saint-gunko"
GUNKO_REL = "decklists/saint-gunko/gunko.html"
GUNKO_HREF = "/decklists/saint-gunko/gunko.html"
STAR_PATH = ROOT / "data/starred-lists.json"
CARD_RE = re.compile(
    r'<span class="qty">(\d+)x</span>\s*'
    r'<span class="card-title">.*?</span>\s*'
    r'<span class="muted card-id">([^<]+)</span>',
    re.S,
)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
SKIP_SLUGS = {"gunko", "index"}


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gunko_html() -> list[Path]:
    if not GUNKO_DIR.exists():
        return []
    return [p for p in GUNKO_DIR.glob("*.html") if p.stem not in SKIP_SLUGS]


def load_before() -> set[str]:
    if BEFORE_PATH.exists():
        return {line.strip() for line in BEFORE_PATH.read_text().splitlines() if line.strip()}
    return {p.relative_to(ROOT).as_posix() for p in gunko_html()}


def new_gunko_paths(before: set[str]) -> list[Path]:
    out = []
    for path in gunko_html():
        rel = path.relative_to(ROOT).as_posix()
        if rel not in before:
            out.append(path)
    return out


def page_date(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    m = DATE_RE.search(text)
    return m.group(0) if m else "0000-00-00"


def parse_deck(path: Path) -> dict[str, int] | None:
    text = path.read_text(encoding="utf-8", errors="ignore")
    cards: dict[str, int] = {}
    for n, cid in CARD_RE.findall(text):
        cid = cid.strip().upper()
        if cid == LID:
            continue
        cards[cid] = cards.get(cid, 0) + int(n)
    total = sum(cards.values())
    if total < 40:
        return None
    return cards


def average_gunko(decks: list[dict[str, int]], unlimited: set[str]) -> list[tuple[str, int, float]]:
    n = len(decks)
    play: dict[str, int] = defaultdict(int)
    copy_sum: dict[str, int] = defaultdict(int)
    for deck in decks:
        for cid, count in deck.items():
            play[cid] += 1
            copy_sum[cid] += count
    ranked = sorted(play, key=lambda cid: (-play[cid] / n, -copy_sum[cid] / play[cid], cid))
    picked: list[tuple[str, int, float]] = []
    total = 0
    target = 50
    for cid in ranked:
        rate = play[cid] / n
        if rate < 0.25 and total >= 46:
            continue
        copies = int(round(copy_sum[cid] / play[cid]))
        if cid in unlimited:
            copies = max(1, copies)
        else:
            copies = max(1, min(4, copies))
        if total + copies > target:
            copies = target - total
        if copies <= 0:
            break
        picked.append((cid, copies, rate))
        total += copies
        if total >= target:
            break
    if total < target:
        have = {cid for cid, _c, _r in picked}
        for cid in ranked:
            if cid in have:
                continue
            need = target - total
            raw = max(1, int(round(copy_sum[cid] / play[cid])))
            if cid not in unlimited:
                raw = min(4, raw)
            copies = min(need, raw)
            picked.append((cid, copies, play[cid] / n))
            total += copies
            if total >= target:
                break
    return picked


def update_sitemaps(rels: list[str]) -> None:
    lists_path = ROOT / "sitemap-lists.xml"
    text = lists_path.read_text()
    existing = set(re.findall(r"<loc>([^<]+)</loc>", text))
    rows = []
    for rel in rels:
        loc = f"{SITE}/{rel.lstrip('/')}"
        if loc not in existing:
            rows.append(f"  <url><loc>{loc}</loc><lastmod>{TODAY}</lastmod></url>\n")
    if rows:
        text = text.replace("</urlset>", "".join(rows) + "</urlset>")
        lists_path.write_text(text if text.endswith("\n") else text + "\n")
    print("sitemap-lists added", len(rows), flush=True)
    core = (ROOT / "sitemap-core.xml").read_text()
    for loc in (f"{SITE}/", f"{SITE}/tier-list.html", f"{SITE}/recent.html"):
        if loc in core:
            core = re.sub(rf"(<url><loc>{re.escape(loc)}</loc><lastmod>)[^<]+", rf"\g<1>{TODAY}", core)
    (ROOT / "sitemap-core.xml").write_text(core)


def star_gunko() -> None:
    rows = []
    if STAR_PATH.exists():
        try:
            rows = json.loads(STAR_PATH.read_text())
        except json.JSONDecodeError:
            rows = []
    if not isinstance(rows, list):
        rows = []
    if GUNKO_HREF not in rows:
        rows.append(GUNKO_HREF)
        rows.sort()
        STAR_PATH.write_text(json.dumps(rows, indent=2) + "\n")
    print("starred", GUNKO_HREF, flush=True)


def write_community_row(item: dict) -> None:
    path = ROOT / "data/community-decks.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    rows = data.setdefault(LID, [])
    if not any(row.get("slug") == item["slug"] for row in rows):
        rows.append(item)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def collect_optcg_gunko(gen, commsrc, optcggg) -> list[dict]:
    hosted = {L["id"] for L in gen.LEADERS}
    seen_keys, seen_urls = optcggg.existing_index(gen)
    found: list[dict] = []
    seen: set[str] = set()
    print("=== OPTCG.GG Gunko search OP18-060", SINCE, "to", UNTIL, "===", flush=True)
    for page in range(1, 16):
        if len(found) >= 80:
            break
        data = optcggg.get_json(
            f"{optcggg.API}/paginated?page={page}&page_size=20&search={LID}"
        )
        batch = data.get("decklists") or []
        print("optcg.gg gunko page", page, "batch", len(batch), "kept", len(found), flush=True)
        if not batch:
            break
        for row in batch:
            day = (row.get("event_date") or "")[:10]
            if day and not (SINCE <= day <= UNTIL):
                continue
            blob = " ".join(str(row.get(k) or "") for k in ("leader", "leader_id", "leaderId"))
            if LID not in blob.upper():
                continue
            event = row.get("event_name") or "OPTCG.GG event"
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
                time.sleep(0.12)
                continue
            counts = optcggg.counts_from_deck(deck)
            lid = optcggg.leader_id(row, counts, hosted)
            main_n = sum(n for cid, n in counts.items() if cid != lid) if lid else 0
            banned = [cid for cid in counts if cid in gen.BANNED_CARDS]
            player = (row.get("player") or "Unknown").strip() or "Unknown"
            print("gunko optcg", player, lid or "-", "cards", main_n, "banned", banned, flush=True)
            if lid != LID or counts.get(lid) != 1 or main_n != 50 or banned:
                time.sleep(0.1)
                continue
            if not gen.counts_are_legal(counts, lid):
                time.sleep(0.1)
                continue
            key = (lid, gen.slugify(player), day)
            if key in seen_keys or source_url in seen_urls:
                time.sleep(0.1)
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
                "cards": main_n,
                "date": day,
            }
            before = len(found)
            commsrc.record(found, item, seen)
            if len(found) > before:
                seen_keys.add(key)
                seen_urls.add(source_url)
            time.sleep(0.12)
        time.sleep(0.08)
    print("optcg.gg gunko candidates", len(found), flush=True)
    return found


def collect_portal_gunko(gen, commsrc, portal) -> list[dict]:
    """Shop recipes whose guide is 紫黒軍子 / グンコ. Skips X-only rows with no recipe."""
    hosted = {L["id"] for L in gen.LEADERS}
    known = portal.existing_urls()
    found: list[dict] = []
    seen: set[str] = set()
    print("=== TCG PORTAL Gunko (軍子) since", SINCE, "===", flush=True)
    rows = []
    page = 1
    while page <= 22:
        data = portal.get_json(f"{portal.API}?page={page}&limit=50")
        batch = data.get("tournamentDecks") or []
        if not batch:
            break
        stop = False
        for row in batch:
            day = (row.get("date") or "")[:10]
            guide = (row.get("deckGuide") or {}).get("name") or ""
            if "軍子" in guide or "グンコ" in guide or "Gunko" in guide:
                rows.append(row)
            if day and day < SINCE:
                stop = True
                break
        print("portal gunko page", page, "kept", len(rows), "stop", stop, flush=True)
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
        print("portal gunko", pid, (row.get("date") or "")[:10], lid, "cards", main_n, flush=True)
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
            "title": f"聖グンコ {event} winner - {shop}",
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
    print("portal gunko candidates", len(found), flush=True)
    return found


def host_gunko_page(gen, comm, leader: dict, picks: list[tuple[str, int, float]], sources: list[Path]) -> None:
    cache = gen.load_card_cache()
    needed = {cid for cid, _n, _r in picks} | {LID}
    cache = gen.ensure_cards(needed, cache)
    counts = {LID: 1}
    for cid, n, _rate in picks:
        counts[cid] = n
    if not gen.counts_are_legal(counts, LID):
        raise SystemExit(f"GUNKO list is not legal: {sum(n for c, n in counts.items() if c != LID)} cards")
    dl = comm.counts_to_decklist(counts, cache, LID)
    names = ", ".join(p.stem for p in sources[:8])
    extra = f" +{len(sources) - 8} more" if len(sources) > 8 else ""
    entry = {
        "player": "Gunko hub",
        "tournament_name": "GUNKO",
        "placing": None,
        "record": {},
        "date": TODAY,
        "decklist": dl,
        "source_url": f"{SITE}/decklists/saint-gunko.html",
        "kind": "web",
        "title_override": "GUNKO",
        "subtitle": f"Average of {len(sources)} new Saint Gunko lists · {TODAY}",
        "forced_slug": "gunko",
        "slug": "gunko",
        "href": GUNKO_HREF,
    }
    page = gen.render_deck_page(leader, entry, cache)
    note = (
        f"Special aggregate of {len(sources)} new Saint Gunko lists hosted this week "
        f"({names}{extra}). Sleeptids (OP18-093) may exceed 4 copies. "
        f"English card text from Limitless. Source: the Saint Gunko hub on this site."
    )
    page = re.sub(
        r'<p class="muted" style="margin-top:22px">.*?</p>',
        f'<p class="muted" style="margin-top:22px">{note}</p>',
        page,
        count=1,
        flags=re.S,
    )
    out = ROOT / GUNKO_REL
    out.write_text(page)
    write_community_row(
        {
            "slug": "gunko",
            "href": GUNKO_HREF,
            "title": "GUNKO",
            "subtitle": entry["subtitle"],
            "source_url": entry["source_url"],
            "kind": "web",
            "date": TODAY,
        }
    )
    print("wrote", out, "cards", sum(n for c, n in counts.items() if c != LID), flush=True)


def main() -> None:
    gen = load("genlists", "/workspace/scripts/generate-tournament-lists.py")
    commsrc = load("commsrc", "/workspace/scripts/scrape-community-sources.py")
    comm = load("commlists", "/workspace/scripts/add-community-lists.py")
    more = load("morelists", "/workspace/scripts/add-more-tournament-lists.py")
    optcggg = load("optcggg", "/workspace/scripts/add-optcggg-lists.py")
    portal = load("portal", "/workspace/scripts/add-tcgportal-lists.py")
    opdb = load("opdb", "/workspace/scripts/add-onepiecedb-lists.py")
    banners = load("banners", "/workspace/scripts/compose-op18-banners.py")
    tier = load("tierlist", "/workspace/scripts/build-tier-list.py")
    up = load("upgrade", "/workspace/scripts/upgrade-public-pages.py")
    notes = load("notes", "/workspace/scripts/write-meta-notes.py")
    seo = load("seo", "/workspace/scripts/enhance-seo.py")
    op18lists = load("op18lists", "/workspace/scripts/build-op18-lists.py")

    leader = next(L for L in gen.LEADERS if L["id"] == LID)
    before = load_before()
    print("gunko before", len(before), "now", len(gunko_html()), flush=True)

    def new_count() -> int:
        return len(new_gunko_paths(before))

    if new_count() < NEED:
        found = collect_optcg_gunko(gen, commsrc, optcggg)
        if found:
            commsrc.write_lists(found)
        print("gunko after optcg", new_count(), flush=True)

    if new_count() < NEED:
        print("=== Limitless Gunko ===", flush=True)
        index = more.load_index()
        index = more.fetch_more(
            index,
            pages=24,
            extra_limit=80,
            per_event=999,
            since=SINCE,
            until=UNTIL,
            only_ids={LID},
            require_legal=True,
        )
        more.save_index(index)
        print("gunko after limitless", new_count(), flush=True)

    if new_count() < NEED:
        found = collect_portal_gunko(gen, commsrc, portal)
        if found:
            commsrc.write_lists(found)
        print("gunko after portal", new_count(), flush=True)

    if new_count() < NEED:
        print("=== OnePieceDB Gunko ===", flush=True)
        found = [item for item in opdb.collect_lists(gen, commsrc) if item.get("leader") == LID]
        if found:
            commsrc.write_lists(found)
        print("gunko after opdb", new_count(), flush=True)

    if new_count() < NEED:
        print("=== Limitless Gunko wider ===", flush=True)
        index = more.load_index()
        index = more.fetch_more(
            index,
            pages=36,
            extra_limit=120,
            per_event=999,
            since="2026-11-01",
            until=UNTIL,
            only_ids={LID},
            require_legal=True,
        )
        more.save_index(index)
        print("gunko after wider limitless", new_count(), flush=True)

    fresh = new_gunko_paths(before)
    fresh.sort(key=lambda p: (page_date(p), p.stat().st_mtime), reverse=True)
    if len(fresh) >= NEED:
        sources = fresh[: max(NEED, min(len(fresh), 30))]
    else:
        rest = sorted(
            (p for p in gunko_html() if p not in fresh),
            key=lambda p: (page_date(p), p.stat().st_mtime),
            reverse=True,
        )
        sources = fresh + rest[: max(0, NEED - len(fresh))]
        print("gunko fill from existing", NEED - len(fresh), "new", len(fresh), flush=True)
    if len(sources) < NEED:
        raise SystemExit(f"only {len(sources)} Gunko lists to average, need {NEED}")
    decks = []
    used = []
    for path in sources:
        deck = parse_deck(path)
        if not deck:
            print("skip unparsed", path.name, flush=True)
            continue
        decks.append(deck)
        used.append(path)
    if len(decks) < min(NEED, len(sources)):
        raise SystemExit(f"parsed {len(decks)} of {len(sources)} Gunko lists")
    if len(decks) < 10:
        raise SystemExit(f"parsed {len(decks)} Gunko lists, need a real sample")
    picks = average_gunko(decks, gen.UNLIMITED_CARDS)
    print("aggregate cards", sum(n for _c, n, _r in picks), "from", len(used), flush=True)
    host_gunko_page(gen, comm, leader, picks, used)
    star_gunko()

    print("=== banners ===", flush=True)
    banners.main()

    index = more.load_index()
    more.rebuild_hubs(index, only_ids={LID})
    tier.patch_all_pages = lambda: 0
    tier.main()
    up.patch_home()
    up.patch_op17()
    notes.main()
    seo.write_search_page(seo.load_index())
    op18lists.main()

    new_rels = [p.relative_to(ROOT).as_posix() for p in fresh]
    if GUNKO_REL not in new_rels:
        new_rels.append(GUNKO_REL)
    update_sitemaps(new_rels)

    summary = {
        "before": len(before),
        "now": len(gunko_html()),
        "new": len(fresh),
        "used": [p.name for p in used],
        "gunko_page": GUNKO_HREF,
        "picks": [{"id": cid, "count": n, "rate": round(rate, 3)} for cid, n, rate in picks],
    }
    (ROOT / "data/gunko-special-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print("gunko special", json.dumps({"new": len(fresh), "used": len(used), "page": GUNKO_HREF}), flush=True)


if __name__ == "__main__":
    main()
