#!/usr/bin/env python3
"""Add ST-37 Luffy and ST-38 Crocodile, scrape new lists, refresh pie/tier/banners.

Only writes 1 hosted leader + 50 cards with no bans. Does not invent cards.
Does not wipe existing pages. Rebuilds hubs that gained lists.
"""

from __future__ import annotations

import importlib.util
import json
import re
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path("/workspace")
SITE = "https://onepiecedecklists.com"
UA = "OnePieceDecklists/1.0 (+https://onepiecedecklists.com)"
SINCE = "2026-12-14"
UNTIL = date.today().isoformat()
PER_LEADER = 12
OPLAY = "https://cards.oplaytcg.com/{set_code}/en/{cid}.webp"
LIMITLESS = "https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/one-piece/{set_code}/{cid}_EN.webp"
NEW_LEADERS = (
    {
        "id": "ST37-001",
        "key": "st37-luffy",
        "page": "decklists/st37-luffy.html",
        "dir": "decklists/st37-luffy",
        "name": "ST37 Luffy",
        "color": "color-red-blue",
        "crumb": ["/st37-st38-lists.html", "ST37/ST38 lists"],
        "nav_op17": False,
        "pool_heading": "Card pictures",
        "pool_note": "English names and art from Limitless",
    },
    {
        "id": "ST38-001",
        "key": "st38-crocodile",
        "page": "decklists/st38-crocodile.html",
        "dir": "decklists/st38-crocodile",
        "name": "ST38 Crocodile",
        "color": "color-blue-black",
        "crumb": ["/st37-st38-lists.html", "ST37/ST38 lists"],
        "nav_op17": False,
        "pool_heading": "Card pictures",
        "pool_note": "English names and art from Limitless",
    },
)
NEW_IDS = {row["id"] for row in NEW_LEADERS}


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def in_window(day: str) -> bool:
    return bool(day) and SINCE <= day[:10] <= UNTIL


def download_url(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": UA, "Accept": "image/webp,image/png,image/*"}
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = resp.read()
            ctype = (resp.headers.get("Content-Type") or "").lower()
        if not data or len(data) < 400 or "html" in ctype:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return True
    except Exception:  # noqa: BLE001
        return False


def fetch_set_cards(gen, set_code: str, hi: int = 20) -> list[str]:
    ids = [f"{set_code}-{n:03d}" for n in range(1, min(hi, 17) + 1)]
    cache = gen.ensure_cards(set(ids), gen.load_card_cache())
    found = [cid for cid in ids if cid in cache]
    out = ROOT / f"data/{set_code.lower()}-cards.json"
    rows = [cache[cid] for cid in found]
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
    print(set_code, "cards", len(found), flush=True)
    return found


def download_images(ids: list[str]) -> None:
    saved = 0
    for cid in ids:
        set_code = cid.split("-")[0]
        dest = ROOT / "img" / "cards" / set_code / f"{cid}.webp"
        if dest.exists() and dest.stat().st_size > 400:
            saved += 1
            continue
        ok = False
        for url in (
            LIMITLESS.format(set_code=set_code, cid=cid),
            OPLAY.format(set_code=set_code, cid=cid),
        ):
            if download_url(url, dest):
                ok = True
                break
        if ok:
            saved += 1
        else:
            print("image fail", cid, flush=True)
        time.sleep(0.03)
    print("images saved", saved, "of", len(ids), flush=True)


def add_leaders(gen, modules: list) -> None:
    known = {L["id"] for L in gen.LEADERS}
    path = ROOT / "data/extra-leaders.json"
    existing = json.loads(path.read_text()) if path.exists() else []
    by_id = {row.get("id"): row for row in existing if row.get("id")}
    for row in NEW_LEADERS:
        lid = row["id"]
        by_id[lid] = row
        if lid in known:
            continue
        gen.LEADERS.append(row)
        known.add(lid)
        (ROOT / row["dir"]).mkdir(parents=True, exist_ok=True)
        hub = ROOT / row["page"]
        if not hub.exists():
            cache = gen.ensure_cards({lid}, gen.load_card_cache())
            hub.write_text(gen.render_hub_page(row, cache))
            print("hub", hub, flush=True)
    path.write_text(json.dumps(list(by_id.values()), indent=2, ensure_ascii=False) + "\n")
    for mod in modules:
        g = getattr(mod, "gen", None)
        if g is not None:
            g._load_extra_leaders()
            if hasattr(mod, "TARGET_IDS"):
                mod.TARGET_IDS = {L["id"]: L["key"] for L in g.LEADERS}
        if hasattr(mod, "LEADERS") and g is not None and mod.LEADERS is not g.LEADERS:
            have = {L["id"] for L in mod.LEADERS}
            for L in g.LEADERS:
                if L["id"] not in have:
                    mod.LEADERS.append(L)
        if hasattr(mod, "BY_ID") and g is not None:
            mod.BY_ID = {L["id"]: L for L in g.LEADERS}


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
    extra_core = [
        f"{SITE}/st37-st38-lists.html",
        f"{SITE}/decklists/st37-luffy.html",
        f"{SITE}/decklists/st38-crocodile.html",
    ]
    if rows:
        text = text.replace("</urlset>", "".join(rows) + "</urlset>")
        lists_path.write_text(text if text.endswith("\n") else text + "\n")
    print("sitemap-lists added", len(rows), flush=True)
    core = (ROOT / "sitemap-core.xml").read_text()
    existing_core = set(re.findall(r"<loc>([^<]+)</loc>", core))
    for loc in (
        f"{SITE}/",
        f"{SITE}/tier-list.html",
        f"{SITE}/recent.html",
        *extra_core,
    ):
        if loc in core:
            core = re.sub(
                rf"(<url><loc>{re.escape(loc)}</loc><lastmod>)[^<]+",
                rf"\g<1>{today}",
                core,
            )
        elif loc not in existing_core:
            core = core.replace(
                "</urlset>",
                f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod></url>\n</urlset>",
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
    ingest200 = load("ingest200", "/workspace/scripts/ingest-200-lists.py")
    dec7 = load("dec7", "/workspace/scripts/ingest-dec7-archetypes.py")
    rh = load("rebuild", "/workspace/scripts/rebuild-leader-hubs.py")
    tier = load("tierlist", "/workspace/scripts/build-tier-list.py")
    up = load("upgrade", "/workspace/scripts/upgrade-public-pages.py")
    banners = load("banners", "/workspace/scripts/compose-op18-banners.py")
    stlists = load("stlists", "/workspace/scripts/build-st-lists.py")
    notes = load("notes", "/workspace/scripts/write-meta-notes.py")
    seo = load("seo", "/workspace/scripts/enhance-seo.py")
    seopages = load("seopages", "/workspace/scripts/generate-seo-pages.py")
    op18lists = load("op18lists", "/workspace/scripts/build-op18-lists.py")
    egbbuild = load("egbbuild", "/workspace/scripts/build-egb.py")
    canon = load("canon", "/workspace/scripts/fix-canonicals.py")

    print("=== ST37/ST38 cards ===", flush=True)
    st_ids = []
    for set_code in ("ST37", "ST38"):
        st_ids.extend(fetch_set_cards(gen, set_code))
    download_images(st_ids)

    add_leaders(
        gen,
        [commsrc, more, optcggg, portal, opdb, rh, tier, up, up.home_meta, seo, notes],
    )
    commsrc.TARGET_IDS = {L["id"]: L["key"] for L in gen.LEADERS}
    notes.LEADER_HREF = {row["id"]: f"/{row['dir']}.html" for row in notes.gen.LEADERS}
    commsrc.OPDL_SLUGS["ST37-001"] = "monkey-d-luffy-st37-001"
    commsrc.OPDL_SLUGS["ST38-001"] = "mr-0-crocodile-st38-001"
    opdb.LISTING = list(opdb.LISTING) + [
        "https://onepiecedb.io/category/leader/monkey-d-luffy-st37-001",
        "https://onepiecedb.io/category/leader/mr-0-crocodile-st38-001",
    ]

    dec7.SINCE = SINCE
    dec7.UNTIL = UNTIL
    dec7.PER_LEADER = PER_LEADER
    ingest200.SINCE = SINCE
    ingest200.TARGET = 120
    optcggg.SINCE = SINCE
    optcggg.UNTIL = UNTIL
    portal.SINCE = SINCE

    print("=== window", SINCE, "to", UNTIL, "===", flush=True)
    found, per = dec7.collect_optcg(gen, commsrc, optcggg)
    found.extend(dec7.collect_portal(gen, commsrc, portal, per))

    print("=== OPDeckGuide ===", flush=True)
    ingest200.collect_opdeck(gen, commsrc, opdeck, found, {item["raw"] for item in found})

    print("=== OnePieceDB ===", flush=True)
    seen_raw = {row["raw"] for row in found}
    for item in opdb.collect_lists(gen, commsrc):
        day = (item.get("date") or "")[:10]
        if day and day < SINCE:
            continue
        commsrc.record(found, item, seen_raw)

    if found:
        commsrc.write_lists(found)

    print("=== Limitless since", SINCE, "===", flush=True)
    index = more.load_index()
    before = {lid: len(index.get(lid) or []) for lid in {L["id"] for L in gen.LEADERS}}
    still_short = {L["id"] for L in gen.LEADERS if per[L["id"]] < PER_LEADER}
    still_short |= NEW_IDS
    index = more.fetch_more(
        index,
        pages=16,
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
    changed |= NEW_IDS
    changed.discard(None)

    rels = list_rels(found, gen, before, index)
    print("changed leaders", sorted(changed), flush=True)
    print("per-leader new", {k: v for k, v in sorted(per.items()) if v}, flush=True)

    rh.rebuild(only_ids=changed)
    tier.patch_all_pages = lambda: 0
    tier.main()
    print("=== banners ===", flush=True)
    banners.main()
    up.patch_home()
    up.patch_op17()
    stlists.main()
    notes.main()
    seo.write_search_page(seo.load_index())
    seopages.main()
    op18lists.main()
    egbbuild.main()
    canon.main()
    update_sitemaps(rels)

    summary = {
        "window": {"since": SINCE, "until": UNTIL},
        "community": len(found),
        "changed_leaders": sorted(changed),
        "per_leader": {k: v for k, v in sorted(per.items()) if v},
        "pages": rels,
        "st_cards": st_ids,
    }
    (ROOT / "data/st37-st38-ingest-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print("st37-st38 ingest", json.dumps({"hosted": len(rels), "leaders": len(changed)}), flush=True)


if __name__ == "__main__":
    main()
