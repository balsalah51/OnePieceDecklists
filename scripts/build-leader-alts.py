#!/usr/bin/env python3
"""Build alt-price pages from the most recent 20 hosted lists of each leader.

Pages show every card in those lists, with pictures, TCGplayer market prices,
and price history for the base printing and its alternate printings.
Does not invent cards or wipe existing list pages.
"""

from __future__ import annotations

import html
import importlib.util
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

ROOT = Path("/workspace")
SITE = "https://onepiecedecklists.com"
UA = "Mozilla/5.0 (compatible; OnePieceDecklists/1.0; +https://onepiecedecklists.com)"
LIMITLESS_UA = "OnePieceDecklists/1.0 (+https://onepiecedecklists.com)"
RECENT_N = 20
CACHE_LOCK = threading.Lock()
CACHE_PATH = ROOT / "data/leader-alts-cache.json"
DATA_PATH = ROOT / "data/leader-alts.json"
TEXT_RE = re.compile(r'<section class="text-deck">(.*?)</section>', re.S)
ROW_RE = re.compile(
    r'<span class="qty">(\d+)x</span>.*?<span class="muted card-id">([^<]+)</span>',
    re.S,
)
DATE_RE = re.compile(r"20\d{2}-\d{2}-\d{2}")
CDN = "https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/one-piece"

LEADERS = (
    {
        "id": "OP16-001",
        "key": "portgas-d-ace",
        "name": "Red Ace",
        "page_title": "Red Ace Alts",
        "file": "red-ace-alts.html",
        "hub": "/decklists/portgas-d-ace.html",
        "dir": "decklists/portgas-d-ace",
        "note": "OP16 Portgas D. Ace",
    },
    {
        "id": "OP13-002",
        "key": "op13-ace",
        "name": "UR Ace",
        "page_title": "UR Ace Alts",
        "file": "ur-ace-alts.html",
        "hub": "/decklists/op13-ace.html",
        "dir": "decklists/op13-ace",
        "note": "OP13 Portgas D. Ace",
    },
    {
        "id": "OP18-060",
        "key": "saint-gunko",
        "name": "Saint Gunko",
        "page_title": "Gunko Alts",
        "file": "gunko-alts.html",
        "hub": "/decklists/saint-gunko.html",
        "dir": "decklists/saint-gunko",
        "note": "OP18 Saint Gunko",
    },
    {
        "id": "OP18-001",
        "key": "karoo",
        "name": "Karoo",
        "page_title": "Karoo Alts",
        "file": "karoo-alts.html",
        "hub": "/decklists/karoo.html",
        "dir": "decklists/karoo",
        "note": "OP18 Karoo",
    },
    {
        "id": "OP15-058",
        "key": "enel",
        "name": "Enel",
        "page_title": "Enel Alts",
        "file": "enel-alts.html",
        "hub": "/decklists/enel.html",
        "dir": "decklists/enel",
        "note": "OP15 Enel",
    },
    {
        "id": "OP18-079",
        "key": "spandam",
        "name": "Spandam",
        "page_title": "Spandam Alts",
        "file": "spandam-alts.html",
        "hub": "/decklists/spandam.html",
        "dir": "decklists/spandam",
        "note": "OP18 Spandam",
    },
    {
        "id": "ST30-001",
        "key": "luffy-ace",
        "name": "Luffy & Ace",
        "page_title": "Luffy Ace Alts",
        "file": "luffy-ace-alts.html",
        "hub": "/decklists/luffy-ace.html",
        "dir": "decklists/luffy-ace",
        "note": "ST30 Luffy & Ace",
    },
)


def load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def http_json(url: str, ua: str = UA, timeout: int = 25):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def money(value) -> str:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return "No market price"
    if num <= 0:
        return "No market price"
    return f"${num:,.2f}"


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text())


def index_dates() -> dict[str, str]:
    dates: dict[str, str] = {}
    for name in ("data/tournament-decks.json", "data/community-decks.json"):
        data = load_json(ROOT / name, {})
        for rows in data.values():
            for row in rows or []:
                href = (row.get("href") or "").lstrip("/")
                day = (row.get("date") or "")[:10]
                if href and day:
                    dates[href] = day
    return dates


def parse_list(path: Path, leader_id: str) -> dict | None:
    text = path.read_text(encoding="utf-8", errors="replace")
    block = TEXT_RE.search(text)
    if not block:
        return None
    rows = ROW_RE.findall(block.group(1))
    if not rows:
        return None
    counts: dict[str, int] = {}
    for qty, cid in rows:
        cid = cid.strip().upper()
        counts[cid] = counts.get(cid, 0) + int(qty)
    if counts.get(leader_id) != 1:
        return None
    if sum(counts.values()) != 51:
        return None
    return {"counts": counts, "path": path}


def recent_lists(leader: dict, dates: dict[str, str]) -> list[dict]:
    folder = ROOT / leader["dir"]
    rows = []
    if not folder.exists():
        return rows
    for path in folder.glob("*.html"):
        parsed = parse_list(path, leader["id"])
        if not parsed:
            continue
        rel = path.relative_to(ROOT).as_posix()
        day = dates.get(rel) or ""
        if not day:
            found = DATE_RE.findall(path.read_text(encoding="utf-8", errors="replace"))
            day = max(found) if found else ""
        title_m = re.search(r"<title>(.*?)</title>", path.read_text(encoding="utf-8", errors="replace"))
        title = re.sub(r"\s+", " ", title_m.group(1)).strip() if title_m else path.stem
        title = title.split("|")[0].strip()
        prev = None
        while prev != title:
            prev = title
            title = html.unescape(title)
        rows.append(
            {
                "href": "/" + rel,
                "date": day,
                "title": title,
                "counts": parsed["counts"],
            }
        )
    rows.sort(key=lambda row: (row["date"], row["href"]), reverse=True)
    return rows[:RECENT_N]


def variant_label(variant: dict) -> str:
    if int(variant.get("variant") or 0) == 0:
        return "Base"
    style = (variant.get("style") or "").lower()
    rarity = (variant.get("rarity") or "").upper()
    if style == "manga":
        return "Manga"
    if style == "aa":
        return "Parallel"
    if rarity == "SP" or style == "sp":
        return "SP"
    set_name = variant.get("set_name") or variant.get("set") or "Alt"
    return str(set_name)


def variant_image(cid: str, variant_n: int) -> str:
    set_code = cid.split("-")[0]
    if variant_n <= 0:
        local = ROOT / "img" / "cards" / set_code / f"{cid}.webp"
        if local.exists():
            return f"/img/cards/{set_code}/{cid}.webp"
        return f"{CDN}/{set_code}/{cid}_EN.webp"
    return f"{CDN}/{set_code}/{cid}_p{variant_n}_EN.webp"


def fetch_variants(cid: str) -> list[dict]:
    out = []
    for n in range(0, 16):
        url = f"https://onepiece.limitlesstcg.com/api/cards/{cid}?v={n}"
        try:
            data = http_json(url, ua=LIMITLESS_UA)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            break
        if not isinstance(data, dict) or data.get("card_id") != cid:
            break
        data["variant"] = n
        out.append(data)
        time.sleep(0.03)
    return out


def pick_history_row(payload: dict) -> dict | None:
    rows = payload.get("result") or []
    ranked = []
    for row in rows:
        if (row.get("language") or "") != "English":
            continue
        cond = row.get("condition") or ""
        if cond != "Near Mint":
            continue
        variant = row.get("variant") or ""
        score = 0 if variant == "Normal" else 1 if variant == "Foil" else 2
        ranked.append((score, row))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0])
    return ranked[0][1]


def fetch_history(product_id: int) -> list[dict]:
    url = f"https://infinite-api.tcgplayer.com/price/history/{int(product_id)}/detailed?range=annual"
    try:
        payload = http_json(url)
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return []
    row = pick_history_row(payload if isinstance(payload, dict) else {})
    if not row:
        return []
    points = []
    for bucket in row.get("buckets") or []:
        day = (bucket.get("bucketStartDate") or "")[:10]
        try:
            price = float(bucket.get("marketPrice") or 0)
        except (TypeError, ValueError):
            price = 0.0
        if day and price > 0:
            points.append({"date": day, "price": round(price, 2)})
    points.sort(key=lambda item: item["date"])
    return points


def fetch_market(product_id: int) -> float | None:
    url = f"https://mpapi.tcgplayer.com/v2/product/{int(product_id)}/pricepoints"
    try:
        rows = http_json(url)
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None
    if not isinstance(rows, list):
        return None
    prices = []
    for row in rows:
        try:
            price = float(row.get("marketPrice"))
        except (TypeError, ValueError):
            continue
        if price > 0:
            kind = row.get("printingType") or ""
            prices.append((0 if kind == "Normal" else 1, price))
    if not prices:
        return None
    prices.sort()
    return prices[0][1]


def printing_from_variant(cid: str, variant: dict, cache: dict) -> dict:
    n = int(variant.get("variant") or 0)
    key = f"{cid}:{n}"
    with CACHE_LOCK:
        cached = cache.get(key)
    product_id = variant.get("tcgplayer_id")
    try:
        product_id = int(product_id) if product_id else None
    except (TypeError, ValueError):
        product_id = None
    if cached and cached.get("product_id") == product_id and cached.get("history") is not None:
        return cached
    history = fetch_history(product_id) if product_id else []
    market = fetch_market(product_id) if product_id else None
    if market is None and history:
        market = history[-1]["price"]
    if market is None:
        try:
            cents = float(variant.get("market_price"))
            market = round(cents / 100.0, 2) if cents > 0 else None
        except (TypeError, ValueError):
            market = None
    row = {
        "card_id": cid,
        "variant": n,
        "label": variant_label(variant),
        "name": variant.get("name") or cid,
        "set_name": variant.get("set_name") or "",
        "product_id": product_id,
        "image": variant_image(cid, n),
        "market": market,
        "history": history,
        "is_alt": n > 0,
    }
    with CACHE_LOCK:
        cache[key] = row
    return row


def chart_svg(points: list[dict], label: str) -> str:
    if len(points) < 2:
        return '<p class="muted alt-no-chart">Price history is not available yet.</p>'
    width, height, pad = 280, 72, 6
    prices = [p["price"] for p in points]
    lo, hi = min(prices), max(prices)
    span = hi - lo or 1.0
    coords = []
    for i, point in enumerate(points):
        x = pad + (width - 2 * pad) * (i / (len(points) - 1))
        y = height - pad - (height - 2 * pad) * ((point["price"] - lo) / span)
        coords.append(f"{x:.1f},{y:.1f}")
    start, end = points[0], points[-1]
    change = end["price"] - start["price"]
    direction = "up" if change > 0 else "down" if change < 0 else "flat"
    aria = (
        f"{label} price history from {money(start['price'])} on {start['date']} "
        f"to {money(end['price'])} on {end['date']}"
    )
    return f"""<svg class="alt-chart alt-chart-{direction}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(aria)}">
              <polyline fill="none" stroke="currentColor" stroke-width="2.2" points="{' '.join(coords)}" />
            </svg>
            <div class="alt-chart-meta"><span>{html.escape(start['date'])}</span><span>{html.escape(end['date'])}</span></div>"""


def buy_link(tcg, product_id: int | None, cid: str) -> str:
    dest = tcg.card_url(cid, product_id)
    return tcg.affiliate_url(dest)


def render_printing(printing: dict, tcg) -> str:
    name = printing.get("name") or printing["card_id"]
    label = printing.get("label") or "Printing"
    price = money(printing.get("market"))
    href = buy_link(tcg, printing.get("product_id"), printing["card_id"])
    chart = chart_svg(printing.get("history") or [], f"{name} {label}")
    set_name = printing.get("set_name") or ""
    product_id = printing.get("product_id")
    tcg_image = (
        f"https://tcgplayer-cdn.tcgplayer.com/product/{int(product_id)}_200w.jpg"
        if product_id
        else ""
    )
    # Alternate printings use the TCGplayer product image. Some Limitless
    # parallel files return 403, and the site image fallback would replace
    # those with the placeholder before a secondary URL can load.
    src = tcg_image if printing.get("is_alt") and tcg_image else (printing.get("image") or "/img/cards/placeholder.svg")
    return f"""          <article class="alt-print">
            <img src="{html.escape(src)}" alt="{html.escape(name)} {html.escape(label)}" loading="lazy" onerror="this.onerror=null;this.src='/img/cards/placeholder.svg'" />
            <div class="alt-print-body">
              <div class="alt-print-label">{html.escape(label)}</div>
              <div class="alt-print-price">{html.escape(price)}</div>
              <div class="muted">{html.escape(set_name)}</div>
              {chart}
              <a class="alt-buy" href="{html.escape(href)}" target="_blank" rel="sponsored noopener">TCGplayer</a>
            </div>
          </article>"""


def render_card(card: dict, tcg) -> str:
    printings = card.get("printings") or []
    base = next((p for p in printings if not p.get("is_alt")), printings[0] if printings else None)
    alts = [p for p in printings if p.get("is_alt")]
    if not base:
        return ""
    alt_html = "\n".join(render_printing(p, tcg) for p in alts)
    if not alt_html:
        alt_html = '          <p class="muted">No alternate printings found for this card.</p>'
    lists_n = card.get("lists") or 0
    copies = card.get("copies") or 0
    return f"""        <section class="alt-card" id="{html.escape(card['id'])}">
          <div class="section-title">
            <h3>{html.escape(card.get('name') or card['id'])}</h3>
            <div class="muted">{html.escape(card['id'])} · {lists_n} of the recent lists · {copies} copies</div>
          </div>
          <div class="alt-base">
{render_printing(base, tcg)}
          </div>
          <h4 class="alt-alts-heading">Alternate printings</h4>
          <div class="alt-prints">
{alt_html}
          </div>
        </section>"""


def nav_links(current_file: str) -> str:
    bits = []
    for leader in LEADERS:
        href = "/" + leader["file"]
        if leader["file"] == current_file:
            bits.append(f'<span class="pill">{html.escape(leader["page_title"])}</span>')
        else:
            bits.append(f'<a class="pill" href="{href}">{html.escape(leader["page_title"])}</a>')
    return "\n            ".join(bits)


def render_page(leader: dict, payload: dict, tcg, seo_pages) -> str:
    lists = payload.get("lists") or []
    cards = payload.get("cards") or []
    list_items = []
    for row in lists:
        list_items.append(
            f'<li><a href="{html.escape(row["href"])}">{html.escape(row["title"])}</a>'
            f' <span class="muted">{html.escape(row.get("date") or "")}</span></li>'
        )
    card_html = "\n".join(render_card(card, tcg) for card in cards)
    fetched = payload.get("fetched") or date.today().isoformat()
    body = f"""        <div class="crumb"><a href="/">Home</a> / <a href="{html.escape(leader['hub'])}">{html.escape(leader['name'])}</a> / {html.escape(leader['page_title'])}</div>
        <h2>{html.escape(leader['page_title'])}</h2>
        <p>Pictures, market prices, and price history for every card in the {len(lists)} most recent hosted {html.escape(leader['note'])} lists, plus the alternate printings of those cards.</p>
        <p class="muted">Prices are TCGplayer English Near Mint market prices in USD, fetched {html.escape(fetched)}. A chart shows the last year of market price when history is available.</p>
        <div class="stat-row alt-page-nav">
            {nav_links(leader['file'])}
        </div>
        <p><a href="{html.escape(leader['hub'])}">Back to {html.escape(leader['name'])} lists</a></p>
        <section class="alt-source-lists">
          <div class="section-title">
            <h3>Lists used</h3>
            <div class="muted">{len(lists)} lists</div>
          </div>
          <ol class="alt-list-index">
            {''.join(list_items) if list_items else '<li class="muted">No complete hosted lists found.</li>'}
          </ol>
        </section>
{card_html}
"""
    title = f"{leader['page_title']} | One Piece Decklists"
    desc = (
        f"{leader['page_title']}: card pictures, prices, and alternate-art price history "
        f"from the most recent {html.escape(leader['name'])} decklists."
    )
    seo_pages.write_page(leader["file"], title, desc, body)
    path = ROOT / leader["file"]
    text = path.read_text(encoding="utf-8")
    text = text.replace("/css/site.css?v=home-pro2", "/css/site.css?v=alts1")
    banner = (
        '    <p class="affiliate-banner" role="note">'
        "Some links on this page are <strong>affiliate links</strong>. "
        "If you buy through them, we may earn a commission, and that does not change the price you pay. "
        'Shop <a href="https://partner.tcgplayer.com/c/7670706/1780961/21018?u=https%3A%2F%2Fwww.tcgplayer.com%2Fsearch%2Fone-piece-card-game%2Fproduct%3FproductLineName%3Done-piece-card-game" '
        'target="_blank" rel="sponsored noopener">One Piece Card Game singles on TCGplayer</a>, '
        'or read the <a href="/disclosure.html">affiliate disclosure</a>.'
        "</p>\n"
    )
    if "affiliate-banner" not in text:
        text = text.replace("    <footer>", banner + "    <footer>", 1)
    path.write_text(text, encoding="utf-8")
    return leader["file"]


def stamp_hub(leader: dict) -> None:
    path = ROOT / leader["hub"].lstrip("/")
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    block = (
        "        <!-- ALT_PAGE_LINK -->\n"
        f'        <p class="alt-hub-link"><a href="/{leader["file"]}">{html.escape(leader["page_title"])}</a>'
        " — pictures, prices, and alternate-art price history from the most recent lists.</p>\n"
        "        <!-- /ALT_PAGE_LINK -->\n"
    )
    if "<!-- ALT_PAGE_LINK -->" in text:
        text = re.sub(
            r"        <!-- ALT_PAGE_LINK -->.*?        <!-- /ALT_PAGE_LINK -->\n",
            block,
            text,
            count=1,
            flags=re.S,
        )
    elif "<!-- LEADER_ANALYSIS -->" in text:
        text = text.replace("        <!-- LEADER_ANALYSIS -->", block + "        <!-- LEADER_ANALYSIS -->", 1)
    elif '<div class="leader-hero">' in text:
        text = text.replace(
            '<div class="leader-hero">',
            block + '        <div class="leader-hero">',
            1,
        )
    else:
        return
    path.write_text(text, encoding="utf-8")


def refresh_nav() -> None:
    for leader in LEADERS:
        path = ROOT / leader["file"]
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        updated = re.sub(
            r'(<div class="stat-row alt-page-nav">\s*).*?(\s*</div>)',
            rf"\1{nav_links(leader['file'])}\2",
            text,
            count=1,
            flags=re.S,
        )
        if updated != text:
            path.write_text(updated, encoding="utf-8")


def update_sitemap() -> None:
    today = date.today().isoformat()
    core_path = ROOT / "sitemap-core.xml"
    core = core_path.read_text(encoding="utf-8")
    rows = []
    for leader in LEADERS:
        loc = f"{SITE}/{leader['file']}"
        if loc not in core:
            rows.append(f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod></url>\n")
        else:
            core = re.sub(
                rf"(<url><loc>{re.escape(loc)}</loc><lastmod>)[^<]+",
                rf"\g<1>{today}",
                core,
            )
    if rows:
        core = core.replace("</urlset>", "".join(rows) + "</urlset>")
    core_path.write_text(core if core.endswith("\n") else core + "\n", encoding="utf-8")


def card_name(cid: str, card_cache: dict, printings: list[dict]) -> str:
    meta = card_cache.get(cid) or {}
    if meta.get("name"):
        return meta["name"]
    for printing in printings:
        if printing.get("name"):
            return printing["name"]
    return cid


def main() -> None:
    tcg = load("tcglinks", "/workspace/scripts/tcgplayer_links.py")
    seo_pages = load("seopages", "/workspace/scripts/generate-seo-pages.py")
    gen = load("genlists", "/workspace/scripts/generate-tournament-lists.py")
    card_cache = gen.load_card_cache()
    dates = index_dates()
    price_cache = load_json(CACHE_PATH, {})
    fetched = date.today().isoformat()
    only_ids = set(sys.argv[1:])
    leaders = [leader for leader in LEADERS if not only_ids or leader["id"] in only_ids]
    if only_ids and len(leaders) != len(only_ids):
        raise SystemExit(f"unknown alt leaders: {sorted(only_ids - {L['id'] for L in LEADERS})}")

    needed: set[str] = set()
    selected: dict[str, list[dict]] = {}
    for leader in leaders:
        lists = recent_lists(leader, dates)
        selected[leader["id"]] = lists
        for row in lists:
            needed.update(row["counts"])
        print(leader["name"], "recent lists", len(lists), "cards", len({cid for row in lists for cid in row["counts"]}), flush=True)

    missing = sorted(cid for cid in needed if f"{cid}:0" not in price_cache)
    print("cards", len(needed), "uncached base", len(missing), flush=True)

    variants_by_card: dict[str, list[dict]] = {}

    def load_card(cid: str) -> tuple[str, list[dict]]:
        return cid, fetch_variants(cid)

    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(load_card, cid) for cid in sorted(needed)]
        for i, fut in enumerate(as_completed(futs), 1):
            cid, variants = fut.result()
            variants_by_card[cid] = variants
            if i % 25 == 0 or i == len(futs):
                print("variants", i, "/", len(futs), flush=True)

    jobs = []
    for cid, variants in variants_by_card.items():
        if not variants:
            print("no limitless card", cid, flush=True)
            continue
        for variant in variants:
            jobs.append((cid, variant))

    print("printings", len(jobs), flush=True)

    def load_printing(job):
        cid, variant = job
        return printing_from_variant(cid, variant, price_cache)

    done = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = [pool.submit(load_printing, job) for job in jobs]
        for fut in as_completed(futs):
            fut.result()
            done += 1
            if done % 40 == 0 or done == len(futs):
                print("prices", done, "/", len(futs), flush=True)
                CACHE_PATH.write_text(json.dumps(price_cache, indent=2, sort_keys=True) + "\n")

    CACHE_PATH.write_text(json.dumps(price_cache, indent=2, sort_keys=True) + "\n")

    existing = load_json(DATA_PATH, {})
    pages = dict(existing.get("leaders") or {})
    for leader in leaders:
        lists = selected[leader["id"]]
        counts: dict[str, int] = {}
        copies: dict[str, int] = {}
        for row in lists:
            for cid, qty in row["counts"].items():
                counts[cid] = counts.get(cid, 0) + 1
                copies[cid] = copies.get(cid, 0) + qty
        cards = []
        for cid, list_n in counts.items():
            printings = []
            variants = variants_by_card.get(cid) or []
            for variant in variants:
                key = f"{cid}:{int(variant.get('variant') or 0)}"
                if key in price_cache:
                    printings.append(price_cache[key])
            printings.sort(key=lambda item: item.get("variant") or 0)
            cards.append(
                {
                    "id": cid,
                    "name": card_name(cid, card_cache, printings),
                    "lists": list_n,
                    "copies": copies[cid],
                    "printings": printings,
                }
            )
        cards.sort(key=lambda card: (0 if card["id"] == leader["id"] else 1, -card["lists"], card["name"], card["id"]))
        payload = {
            "leader": leader["id"],
            "fetched": fetched,
            "lists": [{"href": row["href"], "date": row["date"], "title": row["title"]} for row in lists],
            "cards": cards,
        }
        pages[leader["id"]] = payload
        render_page(leader, payload, tcg, seo_pages)
        stamp_hub(leader)
        print("wrote", leader["file"], "cards", len(cards), flush=True)

    DATA_PATH.write_text(json.dumps({"fetched": fetched, "leaders": pages}, indent=2, ensure_ascii=False) + "\n")
    refresh_nav()
    update_sitemap()
    print("leader alts done", flush=True)


if __name__ == "__main__":
    main()
