#!/usr/bin/env python3
"""Host new complete public lists for the alt-page leaders.

Leaders: Red Ace (OP16-001), UR Ace (OP13-002), Saint Gunko, Karoo,
Enel (OP15-058), Spandam, and Luffy & Ace. Only writes 1 hosted leader
+ 50 cards with no bans.
Does not invent cards or wipe existing pages.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path("/workspace")
SITE = "https://onepiecedecklists.com"
LEADER_IDS = (
    "OP16-001",  # Red Ace
    "OP13-002",  # UR Ace
    "OP18-060",  # Saint Gunko
    "OP18-001",  # Karoo
    "OP15-058",  # Enel
    "OP18-079",  # Spandam
    "ST30-001",  # Luffy & Ace
)
PER_LEADER = 20
SINCE = "2026-01-01"
OPDECK_HUBS = (
    "https://opdeckguide.com/tournaments-decklists/",
    "https://opdeckguide.com/tournaments-decklists/eb05-op18-west/",
    "https://opdeckguide.com/tournaments-decklists/eb05-op18-east/",
    "https://opdeckguide.com/tournaments-decklists/op17-west/",
    "https://opdeckguide.com/tournaments-decklists/op17-east/",
    "https://opdeckguide.com/tournaments-decklists/op16-west/",
    "https://opdeckguide.com/tournaments-decklists/op16-east/",
)
OPDB_LEADER_PAGES = (
    "https://onepiecedb.io/deck-search?sort=Newest",
    "https://onepiecedb.io/category/leader/portgas-d-ace-op16-001",
    "https://onepiecedb.io/category/leader/portgas-d-ace-op13-002",
    "https://onepiecedb.io/category/leader/saint-gunko-op18-060",
    "https://onepiecedb.io/category/leader/karoo-op18-001",
    "https://onepiecedb.io/category/leader/enel-op15-058",
    "https://onepiecedb.io/category/leader/spandam-op18-079",
    "https://onepiecedb.io/category/leader/luffy-ace-st30-001",
)


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    ing = load("ingtop", "/workspace/scripts/ingest-top10-last-week.py")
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

    leader_ids = tuple(sys.argv[1:]) or LEADER_IDS
    unknown = [lid for lid in leader_ids if lid not in LEADER_IDS]
    if unknown:
        raise SystemExit(f"unknown alt leaders: {unknown}")

    until = date.today().isoformat()
    ing.SINCE = SINCE
    ing.UNTIL = until
    ing.PER_LEADER = PER_LEADER
    ing.TOP_IDS = leader_ids
    ing.TOP_SET = set(leader_ids)
    ing.OPDECK_HUBS = OPDECK_HUBS
    ing.OPDB_LEADER_PAGES = OPDB_LEADER_PAGES

    by_id = {L["id"]: L for L in gen.LEADERS}
    missing = [lid for lid in leader_ids if lid not in by_id]
    if missing:
        raise SystemExit(f"missing hosted leaders: {missing}")

    print("=== pull alt leaders", SINCE, "to", until, "cap", PER_LEADER, "===", flush=True)
    print("leaders", [(lid, by_id[lid]["name"]) for lid in leader_ids], flush=True)
    ing.load_existing_keys(gen)

    per: dict[str, int] = {lid: 0 for lid in leader_ids}
    found: list[dict] = []
    seen: set[str] = set()

    print("=== Limitless ===", flush=True)
    index = more.load_index()
    before = {lid: len(rows or []) for lid, rows in index.items()}
    for lid in leader_ids:
        before.setdefault(lid, 0)
    index = more.fetch_more(
        index,
        pages=16,
        only_ids=set(leader_ids),
        extra_limit=PER_LEADER,
        per_event=999,
        since=SINCE,
        until=until,
        require_legal=True,
    )
    more.save_index(index)
    after = {lid: len(index.get(lid) or []) for lid in leader_ids}
    for lid in leader_ids:
        gained = after[lid] - before[lid]
        if gained:
            per[lid] += gained
    print("limitless per leader", per, flush=True)

    ing.collect_opdeck(gen, commsrc, opdeck, found, seen, per)
    ing.collect_optcg(gen, commsrc, optcggg, found, seen, per)
    ing.collect_portal(gen, commsrc, portal, found, seen, per)
    ing.collect_opdb(gen, commsrc, opdb, found, seen, per)

    if found:
        commsrc.write_lists(found)

    changed = {lid for lid in leader_ids if after[lid] > before[lid]}
    changed |= {item.get("leader") for item in found if item.get("leader")}
    changed.discard(None)

    rels = ing.list_rels(found, gen, before, index)
    print("changed leaders", sorted(changed), flush=True)
    print("per-leader new", per, flush=True)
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
        ing.update_sitemaps(rels)

    summary = {
        "window": {"since": SINCE, "until": until},
        "per_leader_cap": PER_LEADER,
        "leaders": list(leader_ids),
        "community": len(found),
        "limitless": {lid: after[lid] - before[lid] for lid in leader_ids},
        "per_leader": per,
        "changed_leaders": sorted(changed),
        "pages": rels,
    }
    (ROOT / "data/alt-leader-pull-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print("alt leader pull", json.dumps({"hosted": len(rels), "per_leader": per}), flush=True)


if __name__ == "__main__":
    main()
