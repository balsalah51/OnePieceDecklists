#!/usr/bin/env python3
"""Host up to 15 new complete lists per hosted leader from 2026-12-07 on.

OPTCG.GG (including ChinoizeCup), TCG PORTAL, then Limitless. Only 1 hosted
leader + 50 cards, no bans. Does not invent cards or wipe existing pages.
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
SITE = "https://onepiecedecklists.com"
SINCE = "2026-12-07"
UNTIL = date.today().isoformat()
PER_LEADER = 15
OPTCG_PAGES = 60
OPTCG_FILL_PAGES = 8
DETAIL_CAP = 1800


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def in_window(day: str) -> bool:
    return bool(day) and SINCE <= day[:10] <= UNTIL


def optcg_item(gen, optcggg, row, deck, lid, counts, event, day, player) -> dict:
    place = row.get("placement")
    place_bit = gen.ordinal(place) if isinstance(place, int) and place else "list"
    return {
        "leader": lid,
        "kind": "web",
        "player": player,
        "title": f"{player} - {event}",
        "subtitle": f"Public OPTCG.GG list · {event} · {day}",
        "source_url": f"{optcggg.SITE}/{row.get('id')}".rstrip("/"),
        "slug": gen.slugify(f"optcggg-{place_bit}-{player}-{event}")[:70],
        "raw": " ".join(f"{n}x{cid}" for cid, n in counts.items()),
        "cards": sum(n for cid, n in counts.items() if cid != lid),
        "date": day,
    }


def try_optcg_row(
    gen, optcggg, commsrc, hosted, seen_keys, seen_urls, found, seen, per, row, fetched
) -> bool:
    day = (row.get("event_date") or "")[:10]
    if day and not in_window(day):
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
    blob = " ".join(str(row.get(k) or "") for k in ("leader", "leader_id", "leaderId"))
    maybe = optcggg.LEADER_RE.search(blob)
    if maybe and maybe.group(1) in hosted and per[maybe.group(1)] >= PER_LEADER:
        return False
    if fetched[0] >= DETAIL_CAP:
        return False
    fetched[0] += 1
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
    print("optcg", player, lid or "-", "cards", main_n, event[:36], day, flush=True)
    if not lid or counts.get(lid) != 1 or main_n != 50 or banned:
        time.sleep(0.08)
        return False
    if per[lid] >= PER_LEADER:
        time.sleep(0.08)
        return False
    if not gen.counts_are_legal(counts, lid):
        time.sleep(0.08)
        return False
    key = (lid, gen.slugify(player), day)
    if key in seen_keys:
        print("skip dup", player, lid, day, flush=True)
        time.sleep(0.08)
        return False
    item = optcg_item(gen, optcggg, row, deck, lid, counts, event, day, player)
    before = len(found)
    commsrc.record(found, item, seen)
    if len(found) > before:
        seen_keys.add(key)
        seen_urls.add(source_url)
        per[lid] += 1
        return True
    time.sleep(0.08)
    return False


def collect_optcg(gen, commsrc, optcggg) -> tuple[list[dict], dict[str, int]]:
    hosted = {L["id"] for L in gen.LEADERS}
    seen_keys, seen_urls = optcggg.existing_index(gen)
    found: list[dict] = []
    seen: set[str] = set()
    per: dict[str, int] = defaultdict(int)
    fetched = [0]
    print("=== OPTCG.GG", SINCE, "to", UNTIL, "cap", PER_LEADER, "per leader ===", flush=True)
    for page in range(1, OPTCG_PAGES + 1):
        if fetched[0] >= DETAIL_CAP:
            break
        if all(per[L["id"]] >= PER_LEADER for L in gen.LEADERS):
            break
        data = optcggg.get_json(f"{optcggg.API}/paginated?page={page}&page_size=20")
        batch = data.get("decklists") or []
        print("optcg page", page, "batch", len(batch), "kept", len(found), "details", fetched[0], flush=True)
        if not batch:
            break
        stop = False
        for row in batch:
            day = (row.get("event_date") or "")[:10]
            if day and day < SINCE:
                stop = True
                continue
            if fetched[0] >= DETAIL_CAP:
                break
            try_optcg_row(
                gen, optcggg, commsrc, hosted, seen_keys, seen_urls, found, seen, per, row, fetched
            )
            time.sleep(0.08)
        if stop and page > 2:
            break
        time.sleep(0.08)

    short = [L for L in gen.LEADERS if per[L["id"]] < PER_LEADER]
    print("optcg fill leaders", len(short), flush=True)
    for leader in short:
        lid = leader["id"]
        if per[lid] >= PER_LEADER:
            continue
        for page in range(1, OPTCG_FILL_PAGES + 1):
            if per[lid] >= PER_LEADER or fetched[0] >= DETAIL_CAP:
                break
            data = optcggg.get_json(
                f"{optcggg.API}/paginated?page={page}&page_size=20&search={lid}"
            )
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
                if fetched[0] >= DETAIL_CAP or per[lid] >= PER_LEADER:
                    break
                try_optcg_row(
                    gen,
                    optcggg,
                    commsrc,
                    hosted,
                    seen_keys,
                    seen_urls,
                    found,
                    seen,
                    per,
                    row,
                    fetched,
                )
                time.sleep(0.08)
            if older and older == len(batch):
                break
            time.sleep(0.08)
    print("optcg candidates", len(found), "leaders with new", sum(1 for n in per.values() if n), flush=True)
    return found, per


def collect_portal(gen, commsrc, portal, per: dict[str, int]) -> list[dict]:
    portal.SINCE = SINCE
    print("=== TCG PORTAL", SINCE, "===", flush=True)
    raw = portal.collect_lists(gen, commsrc)
    found: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        lid = item.get("leader")
        day = item.get("date") or ""
        if not lid or not in_window(day):
            continue
        if per[lid] >= PER_LEADER:
            continue
        before = len(found)
        commsrc.record(found, item, seen)
        if len(found) > before:
            per[lid] += 1
    print("portal kept", len(found), flush=True)
    return found


def update_sitemaps(rels: list[str]) -> None:
    today = date.today().isoformat()
    lists_path = ROOT / "sitemap-lists.xml"
    text = lists_path.read_text()
    existing = set(re.findall(r"<loc>([^<]+)</loc>", text))
    rows = []
    for rel in rels:
        loc = f"{SITE}/{rel.lstrip('/')}"
        if loc not in existing:
            rows.append(f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod></url>\n")
    if rows:
        text = text.replace("</urlset>", "".join(rows) + "</urlset>")
        lists_path.write_text(text if text.endswith("\n") else text + "\n")
    print("sitemap-lists added", len(rows), flush=True)


def main() -> None:
    gen = load("genlists", "/workspace/scripts/generate-tournament-lists.py")
    commsrc = load("commsrc", "/workspace/scripts/scrape-community-sources.py")
    more = load("morelists", "/workspace/scripts/add-more-tournament-lists.py")
    optcggg = load("optcggg", "/workspace/scripts/add-optcggg-lists.py")
    portal = load("portal", "/workspace/scripts/add-tcgportal-lists.py")
    rh = load("rebuild", "/workspace/scripts/rebuild-leader-hubs.py")
    tier = load("tierlist", "/workspace/scripts/build-tier-list.py")
    up = load("upgrade", "/workspace/scripts/upgrade-public-pages.py")
    notes = load("notes", "/workspace/scripts/write-meta-notes.py")
    seo = load("seo", "/workspace/scripts/enhance-seo.py")
    op18lists = load("op18lists", "/workspace/scripts/build-op18-lists.py")
    egbbuild = load("egbbuild", "/workspace/scripts/build-egb.py")

    by_id = {L["id"]: L for L in gen.LEADERS}
    found, per = collect_optcg(gen, commsrc, optcggg)
    found.extend(collect_portal(gen, commsrc, portal, per))

    if found:
        commsrc.write_lists(found)

    print("=== Limitless since", SINCE, "15 per leader ===", flush=True)
    index = more.load_index()
    before = {lid: len(index.get(lid) or []) for lid in by_id}
    still_short = {L["id"] for L in gen.LEADERS if per[L["id"]] < PER_LEADER}
    index = more.fetch_more(
        index,
        pages=20,
        only_ids=still_short,
        extra_limit=PER_LEADER,
        per_event=999,
        since=SINCE,
        until=UNTIL,
        require_legal=True,
    )
    more.save_index(index)
    after = {lid: len(index.get(lid) or []) for lid in before}
    for lid in after:
        gained = after[lid] - before[lid]
        if gained:
            per[lid] += gained
    changed = {lid for lid in before if after[lid] > before[lid]}
    changed |= {item.get("leader") for item in found if item.get("leader")}
    changed.discard(None)

    rels = []
    for item in found:
        leader = by_id.get(item.get("leader") or "")
        slug = item.get("slug")
        if leader and slug:
            rels.append(f"{leader['dir']}/{slug}.html")
    for lid in changed:
        leader = by_id.get(lid)
        old_n = before.get(lid, 0)
        for row in (index.get(lid) or [])[old_n:]:
            slug = row.get("slug")
            if leader and slug:
                rels.append(f"{leader['dir']}/{slug}.html")

    print("changed leaders", sorted(changed), flush=True)
    print("per-leader new", {k: v for k, v in sorted(per.items()) if v}, flush=True)

    changed.add("OP18-060")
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
        "community": len(found),
        "changed_leaders": sorted(changed),
        "per_leader": {k: v for k, v in sorted(per.items()) if v},
        "pages": rels,
    }
    (ROOT / "data/dec7-archetypes-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print("dec7 archetypes", json.dumps({"hosted": len(rels), "leaders": len(changed)}), flush=True)


if __name__ == "__main__":
    main()
