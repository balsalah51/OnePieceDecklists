#!/usr/bin/env python3
"""Write the weekly Sunday Brief newsletter from hosted pies, tiers, and lists.

Typical newsletter layout (masthead, intro, main story, supporting items, CTAs)
filled with this site's data: homepage pie, tier list, last-week hosted lists,
and special aggregates such as GUNKO. Run on Sundays (GitHub Action) or after
an ingest. Does not invent cards or copy another site's metagame page.
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

ROOT = Path("/workspace")
if not ROOT.exists():
    ROOT = Path(__file__).resolve().parents[1]
SITE = "https://onepiecedecklists.com"
DISCORD = "https://discord.gg/adZ2WUQ3D"
NEWSLETTER_NAME = "The Sunday Brief"
ISSUE_DIR = ROOT / "newsletter"
INDEX_PATH = ROOT / "data/newsletter-index.json"
NAV_RE = re.compile(r"[ \t]*<nav aria-label=\"Primary\">.*?</nav>", re.S)
PLACE_RE = re.compile(r"(?:^|-)(\d+)(?:st|nd|rd|th)(?:-|$)", re.I)
CARD_RE = re.compile(
    r'<span class="qty">(\d+)x</span>.*?<span class="card-title">([^<]+)</span>'
    r'\s*<span class="muted card-id">([^<]+)</span>',
    re.S,
)
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
HUB_PAGES = (
    "index.html",
    "guides/index.html",
    "guides/weekly-meta.html",
    "guides/matchups.html",
    "recent.html",
    "tier-list.html",
    "format.html",
    "search.html",
    "privacy.html",
    "about.html",
    "contact.html",
    "disclosure.html",
    "terms.html",
    "op18-lists.html",
    "eb05-lists.html",
    "extra-grand-battle.html",
    "decklists/op17.html",
)


def load_mod(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


seo = load_mod("seocommon", "scripts/seo_common.py")
gen = load_mod("genlists", "scripts/generate-tournament-lists.py")
event_display = load_mod("eventdisplay", "scripts/event_display.py")
LEADERS = {row["id"]: row for row in gen.LEADERS}
LEADERS_BY_DIR = sorted(
    ((row["dir"].rstrip("/"), row) for row in gen.LEADERS),
    key=lambda item: len(item[0]),
    reverse=True,
)


def pretty_date(raw: str) -> str:
    match = re.match(r"(\d{4})-(\d{2})-(\d{2})", raw or "")
    if not match:
        return raw or ""
    return f"{int(match.group(3))} {MONTHS[int(match.group(2)) - 1]} {match.group(1)}"


def issue_sunday(today: date | None = None) -> date:
    """Sunday this issue publishes: today if Sunday, else the coming Sunday."""
    today = today or date.today()
    return today + timedelta(days=(6 - today.weekday()) % 7)


def load_json(rel: str, default):
    path = ROOT / rel
    if not path.exists():
        return default
    return json.loads(path.read_text())


def leader_href(lid: str) -> str:
    row = LEADERS.get(lid)
    if row:
        return "/" + row["page"]
    return "/decklists/op17.html"


def leader_from_path(rel: str) -> dict | None:
    rel = rel.lstrip("/")
    for prefix, row in LEADERS_BY_DIR:
        if rel == prefix + ".html" or rel.startswith(prefix + "/"):
            return row
    return None


def pie_rows(meta: dict) -> list[dict]:
    return [row for row in (meta.get("pie") or []) if row.get("name") and row["name"] != "Other"]


def issue_headline(meta: dict, week: dict) -> str:
    top = (meta.get("home_leaders") or [{}])[0]
    name = top.get("name") or "The hosted lists"
    op18 = next((row for row in pie_rows(meta) if str(row.get("id") or "").startswith("OP18")), None)
    if op18 and op18.get("id") != top.get("id"):
        return f"{name} leads the newest hosted lists; {op18['name']} is the OP-18 name"
    hosted = week.get("hosted")
    if hosted:
        return f"{name} leads the newest hosted lists after {hosted} new decks this week"
    return f"{name} leads the newest hosted lists"


def issue_summary(meta: dict, week: dict, headline: str) -> str:
    top = (meta.get("home_leaders") or [{}])[0]
    window = meta.get("window") or 200
    pie = pie_rows(meta)[:3]
    share = ", ".join(f"{row['name']} {row['pct']}%" for row in pie)
    hosted = week.get("hosted") or 0
    since = (week.get("window") or {}).get("since") or ""
    end = (week.get("window") or {}).get("end") or ""
    span = f" from {pretty_date(since)} to {pretty_date(end)}" if since and end else ""
    bits = [
        headline.rstrip(".") + ".",
        f"{top.get('name') or 'The top leader'} is on {top.get('count') or 0} of the newest {window} hosted lists.",
    ]
    if share:
        bits.append(f"Among lists that play an {meta.get('set') or 'OP18'} card, the share chart reads {share}.")
    if hosted:
        bits.append(f"This site hosted {hosted} new complete lists{span}.")
    return " ".join(bits)


def load_list_index() -> dict[str, dict]:
    by_href: dict[str, dict] = {}
    for rel in ("data/community-decks.json", "data/tournament-decks.json"):
        data = load_json(rel, {})
        if not isinstance(data, dict):
            continue
        for lid, rows in data.items():
            for row in rows or []:
                href = (row.get("href") or "").lstrip("/")
                if not href:
                    continue
                rec = dict(row)
                rec["_leader_id"] = lid
                by_href[href] = rec
    return by_href


def placing_of(rel: str, row: dict | None) -> int | None:
    if row:
        placing = row.get("placing")
        if placing not in (None, ""):
            try:
                return int(placing)
            except (TypeError, ValueError):
                pass
    slug = Path(rel).stem
    match = PLACE_RE.search(slug)
    if match:
        return int(match.group(1))
    return None


def event_label(rel: str, row: dict | None) -> str:
    if row:
        raw = row.get("tournament") or row.get("tournament_name") or ""
        if not raw:
            title = row.get("title") or ""
            raw = title.split(" - ", 1)[1] if " - " in title else title
        label = event_display.display_event(raw)
        player = (row.get("player") or "").strip()
        if player and label.lower().endswith(player.lower()):
            label = label[: -len(player)].rstrip(" ·-–—")
        if label:
            return label
        sub = row.get("subtitle") or ""
        if sub:
            return event_display.display_event(sub) or sub
    slug = Path(rel).stem
    slug = re.sub(r"^(optcggg|tcgportal|opdb|limitless)-", "", slug, flags=re.I)
    slug = re.sub(r"^\d+(?:st|nd|rd|th)-", "", slug, flags=re.I)
    return slug.replace("-", " ").strip()[:80]


def week_lists(week: dict, by_href: dict) -> list[dict]:
    out = []
    for rel in week.get("pages") or []:
        rel = rel.lstrip("/")
        row = by_href.get(rel) or by_href.get("/" + rel)
        leader = leader_from_path(rel)
        if not leader and row:
            leader = LEADERS.get(row.get("_leader_id") or "")
        event = event_label(rel, row)
        placing = placing_of(rel, row)
        player = ""
        if row:
            player = row.get("player") or (row.get("title") or "").split(" - ")[0]
        out.append(
            {
                "rel": rel,
                "href": "/" + rel,
                "leader": leader,
                "event": event,
                "placing": placing,
                "player": player or "List",
                "date": (row or {}).get("date") or "",
                "weight": event_display.event_weight(event),
            }
        )
    return out


def pick_headlines(lists: list[dict], limit: int = 6) -> list[dict]:
    ranked = sorted(
        lists,
        key=lambda row: (
            -(row.get("weight") or 0),
            row.get("placing") if row.get("placing") is not None else 10_000,
            row.get("date") or "",
        ),
    )
    picked = []
    seen_leaders: set[str] = set()
    for unique in (True, False):
        for row in ranked:
            lid = (row.get("leader") or {}).get("id") or ""
            if unique and lid and lid in seen_leaders:
                continue
            if row in picked:
                continue
            picked.append(row)
            if lid:
                seen_leaders.add(lid)
            if len(picked) >= limit:
                return picked
    return picked


def gunko_feature() -> dict | None:
    page = ROOT / "decklists/saint-gunko/gunko.html"
    summary = load_json("data/gunko-special-summary.json", {})
    if not page.exists():
        return None
    text = page.read_text(encoding="utf-8", errors="ignore")
    cards = []
    for qty, name, cid in CARD_RE.findall(text):
        if cid == "OP18-060":
            continue
        count = int(qty)
        if count < 3:
            continue
        cards.append({"qty": count, "name": name, "id": cid})
        if len(cards) >= 8:
            break
    used = summary.get("used") or []
    return {
        "href": summary.get("gunko_page") or "/decklists/saint-gunko/gunko.html",
        "title": "GUNKO",
        "used": len(used) or int(summary.get("new") or 0) or 20,
        "cards": cards,
        "hub": "/decklists/saint-gunko.html",
    }


def spotlight_leader(meta: dict) -> dict | None:
    pie = pie_rows(meta)
    if not pie:
        return None
    op18 = [row for row in pie if str(row.get("id") or "").startswith("OP18")]
    pick = op18[0] if op18 else pie[0]
    leader = LEADERS.get(pick.get("id") or "") or {}
    return {
        "id": pick.get("id") or "",
        "name": pick.get("name") or leader.get("name") or "",
        "href": leader_href(pick.get("id") or ""),
        "pct": pick.get("pct"),
        "count": pick.get("count"),
        "image": gen.card_image_url(pick.get("id") or leader.get("id") or ""),
    }


def tier_groups(tier: dict) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for row in tier.get("leaders") or []:
        groups.setdefault(row.get("tier") or "Unranked", []).append(row)
    return groups


def shell(
    title: str,
    desc: str,
    path: str,
    crumb: str,
    body: str,
    *,
    current: str = "newsletter",
    extra_head: str = "",
    jsonld: str = "",
) -> str:
    url = seo.SITE + path
    crumbs = [("Home", "/"), ("Newsletter", "/newsletter.html")]
    if path != "/newsletter.html":
        crumbs.append((crumb, path))
    crumb_bits = ['<a href="/">Home</a>']
    if path == "/newsletter.html":
        crumb_bits.append("Newsletter")
    else:
        crumb_bits.append('<a href="/newsletter.html">Newsletter</a>')
        crumb_bits.append(html.escape(crumb))
    crumb_html = " / ".join(crumb_bits)
    rss = (
        f'  <link rel="alternate" type="application/rss+xml" title="{html.escape(NEWSLETTER_NAME)}" '
        f'href="{html.escape(SITE + "/newsletter.xml", quote=True)}" />\n'
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}" />
  <link rel="canonical" href="{html.escape(url, quote=True)}" />
{seo.THEME_BOOT_SCRIPT}  <link rel="stylesheet" href="/css/site.css?v={seo.CSS_VER}" />
{rss}{seo.google_head_tags(url)}{seo.social_tags(title, desc, url, seo.DEFAULT_OG)}{seo.breadcrumb_jsonld(crumbs)}{jsonld}{extra_head}</head>
<body>
  <div class="wrap">
    <header>
      <a class="brand" href="/">
        {seo.BRAND_LOGO_HTML}
        <div>
          <h1>One Piece Decklists</h1>
          <div class="subtitle">OP-18 Meta</div>
        </div>
      </a>
{seo.THEME_TOGGLE_HTML}{seo.primary_nav_html(current=current)}
    </header>
    <main class="single">
      <div class="card hero nl-page">
        <div class="crumb">{crumb_html}</div>
{body}
      </div>
    </main>
    <footer>
      © <span id="year"></span> One Piece Decklists - Fan site, not affiliated with Bandai.
      <a href="/newsletter.html">Newsletter</a> · <a href="/newsletter.xml">RSS</a> · <a href="/guides/weekly-meta.html">Weekly meta</a> · <a href="/tier-list.html">Tier list</a> · <a href="/about.html">About</a> · <a href="/contact.html">Contact</a> · <a href="/disclosure.html">Affiliate disclosure</a> · <a href="/terms.html">Terms</a> · <a href="/privacy.html">Privacy</a>
    </footer>
  </div>
  <script>document.getElementById('year').textContent = new Date().getFullYear();</script>
  <script src="/js/site.js?v={seo.JS_VER}"></script>
</body>
</html>
"""


def leader_tile(lid: str, name: str, href: str, note: str) -> str:
    img = gen.card_image_url(lid) if lid else "/img/cards/placeholder.svg"
    return f"""            <a class="nl-leader" href="{html.escape(href)}">
              <img src="{html.escape(img)}" alt="{html.escape(name)} leader card" width="72" height="100" loading="lazy" decoding="async" onerror="{gen.IMG_ONERROR}" />
              <strong>{html.escape(name)}</strong>
              <span>{html.escape(note)}</span>
            </a>"""


def pie_bars_html(meta: dict) -> str:
    rows = pie_rows(meta)[:6]
    if not rows:
        return "<p>No OP-set share chart is on file this week.</p>"
    lines = []
    for row in rows:
        pct = float(row.get("pct") or 0)
        href = leader_href(row.get("id") or "")
        lines.append(
            f"""          <a class="nl-bar-row" href="{html.escape(href)}">
            <img src="{html.escape(gen.card_image_url(row.get('id') or ''))}" alt="" width="40" height="56" loading="lazy" decoding="async" onerror="{gen.IMG_ONERROR}" />
            <div>
              <div class="nl-bar-label"><strong>{html.escape(row['name'])}</strong><span>{row.get('pct')}% · {row.get('count')} lists</span></div>
              <div class="nl-bar" aria-hidden="true"><span style="width:{pct:.1f}%"></span></div>
            </div>
          </a>"""
        )
    return "\n".join(lines)


def issue_body(
    sunday: date,
    number: int,
    headline: str,
    meta: dict,
    tier: dict,
    week: dict,
    lists: list[dict],
    archive: list[dict],
) -> str:
    top = (meta.get("home_leaders") or [])[:5]
    window = meta.get("window") or 200
    hole = meta.get("hole") or {}
    groups = tier_groups(tier)
    gunko = gunko_feature()
    spot = spotlight_leader(meta)
    headlines = pick_headlines(lists)
    by_leader = Counter(
        (row.get("leader") or {}).get("name") or "Unknown" for row in lists
    )
    leader_line = ", ".join(f"{name} ({n})" for name, n in by_leader.most_common(6))
    hosted = week.get("hosted") or len(lists)
    since = (week.get("window") or {}).get("since") or ""
    end = (week.get("window") or {}).get("end") or ""
    span = ""
    if since and end:
        span = f" {pretty_date(since)}–{pretty_date(end)}"
    splus = ", ".join(
        f"<a href=\"{html.escape(row['href'])}\">{html.escape(row['name'])}</a>"
        for row in (groups.get("S+") or [])
    ) or "none listed"
    s_line = ", ".join(
        f"<a href=\"{html.escape(row['href'])}\">{html.escape(row['name'])}</a>"
        for row in (groups.get("S") or [])[:8]
    )
    a_line = ", ".join(html.escape(row["name"]) for row in (groups.get("A") or [])[:6])
    hole_html = ""
    if hole.get("name"):
        wins = hole.get("wins") or 0
        win_word = "first" if wins == 1 else "firsts"
        hole_html = (
            f"<p><a href=\"{html.escape(leader_href(hole.get('id') or ''))}\">{html.escape(hole['name'])}</a> "
            f"has the best first-place rate in that OP-18 slice: {wins} {win_word} from "
            f"{hole.get('lists') or 0} placed lists ({hole.get('win_pct')}%). That is firsts divided by "
            f"placed lists on this site, not a game win rate.</p>"
        )
    tiles = "\n".join(
        leader_tile(
            row.get("id") or "",
            row.get("name") or "",
            leader_href(row.get("id") or ""),
            f"{row.get('count') or 0} of {window}",
        )
        for row in top
    )
    list_items = []
    for row in headlines:
        leader = row.get("leader") or {}
        place = gen.ordinal(row.get("placing")) or "List"
        list_items.append(
            f"""            <li>
              <a class="nl-list-row" href="{html.escape(row['href'])}">
                <img src="{html.escape(gen.card_image_url(leader.get('id') or ''))}" alt="" width="40" height="56" loading="lazy" decoding="async" onerror="{gen.IMG_ONERROR}" />
                <div>
                  <strong>{html.escape(place)} · {html.escape(row.get('player') or 'List')}</strong>
                  <span>{html.escape(leader.get('name') or 'Leader')} · {html.escape(row.get('event') or '')}</span>
                </div>
              </a>
            </li>"""
        )
    feature_html = ""
    if gunko:
        card_bits = ", ".join(
            f"{c['qty']}× {html.escape(c['name'])} ({html.escape(c['id'])})" for c in gunko["cards"][:6]
        )
        feature_html = f"""        <section class="nl-section" id="featured">
          <p class="kicker">Featured special list</p>
          <div class="section-title"><h3>{html.escape(gunko['title'])}</h3><a href="{html.escape(gunko['href'])}">Open the list →</a></div>
          <p>The special list titled <a href="{html.escape(gunko['href'])}">GUNKO</a> is the average of {gunko['used']} new Saint Gunko lists hosted here, not a list someone registered. Cards that show up in that average include {card_bits}. Open the <a href="{html.escape(gunko['hub'])}">Saint Gunko hub</a> for every individual list.</p>
        </section>"""
    spot_html = ""
    if spot:
        extra = ""
        if spot.get("id") == "OP18-060" and gunko:
            extra = f' Start with the <a href="{html.escape(gunko["href"])}">GUNKO</a> average, then the individual regionals on the hub.'
        spot_html = f"""        <section class="nl-section" id="learn">
          <p class="kicker">Leader to learn</p>
          <div class="section-title"><h3>{html.escape(spot['name'])}</h3><a href="{html.escape(spot['href'])}">Leader hub →</a></div>
          <div class="nl-learn">
            <img src="{html.escape(spot['image'])}" alt="{html.escape(spot['name'])} leader card" width="96" height="134" loading="lazy" decoding="async" onerror="{gen.IMG_ONERROR}" />
            <p><a href="{html.escape(spot['href'])}">{html.escape(spot['name'])}</a> is {spot.get('pct')}% of the newest hosted lists that play an {html.escape(meta.get('set') or 'OP18')} card ({spot.get('count')} lists). That is this site's pie, not a copy of another metagame graphic.{extra}</p>
          </div>
        </section>"""
    prev = next((row for row in archive if row.get("date") != sunday.isoformat()), None)
    prev_html = (
        f'<a class="nl-cta nl-cta-ghost" href="{html.escape(prev["href"])}">Previous issue</a>'
        if prev
        else ""
    )
    return f"""        <header class="nl-masthead">
          <p class="kicker">{html.escape(NEWSLETTER_NAME)} · Issue {number}</p>
          <h2>{html.escape(headline.replace("OP-18", "OP\u201118"))}</h2>
          <p class="nl-issue-meta">Sunday {pretty_date(sunday.isoformat())} · Counted from lists hosted on One Piece Decklists</p>
        </header>
        <p class="nl-intro">This is the weekly brief for what this site actually hosts: complete 50-card lists, the homepage pie, and the <a href="/tier-list.html">tier list</a>. It is not a copy of Limitless or OPTCG.GG. A new issue posts every Sunday.</p>
        <section class="nl-section" id="room">
          <p class="kicker">The room this week</p>
          <div class="section-title"><h3>Newest {window} hosted lists</h3><a href="/guides/weekly-meta.html">Weekly meta →</a></div>
          <p>The homepage window is {", ".join(f"{html.escape(row['name'])} ({row.get('count') or 0})" for row in top[:3]) or "quiet"}.</p>
          <div class="nl-leaders">
{tiles}
          </div>
          <p style="margin-top:18px">Among {meta.get('pie_lists') or 0} newer lists that include an {html.escape(meta.get('set') or 'OP18')} card, share looks like this:</p>
          <div class="nl-bars">
{pie_bars_html(meta)}
          </div>
          {hole_html}
        </section>
        <section class="nl-section" id="tiers">
          <p class="kicker">Tier snapshot</p>
          <div class="section-title"><h3>From this site's tier list</h3><a href="/tier-list.html">Full tiers →</a></div>
          <p>Updated {pretty_date(str(tier.get("updated") or sunday.isoformat()))} from {tier.get("source_count") or 0} published sources, lists since {pretty_date(str(tier.get("recent_from") or ""))}. S+ this week: {splus}. S: {s_line}. A still includes {a_line}. Use the tier list for the season and the pie for the current cups.</p>
        </section>
        <section class="nl-section" id="hosted">
          <p class="kicker">New lists we hosted</p>
          <div class="section-title"><h3>{hosted} complete lists{html.escape(span)}</h3><a href="/recent.html">Recent lists →</a></div>
          <p>{hosted} new 50-card lists landed on this site this week ({week.get('community') or 0} community, {week.get('limitless') or 0} Limitless). Leaders in that batch: {html.escape(leader_line) or "see recent lists"}.</p>
          <ul class="nl-list">
{chr(10).join(list_items) if list_items else "            <li>No new lists were tagged in last-week-summary.json.</li>"}
          </ul>
        </section>
{feature_html}
{spot_html}
        <section class="nl-section" id="next">
          <p class="kicker">Keep reading</p>
          <div class="section-title"><h3>On One Piece Decklists</h3></div>
          <ul class="guide-list">
            <li><a href="/guides/weekly-meta.html">Weekly meta</a> — the same pie and tier counts as a short note</li>
            <li><a href="/guides/matchups.html">Matchup notes</a> — printed leader text, plus counted Mihawk pairings</li>
            <li><a href="/op18-lists.html">OP-18 lists</a> and the <a href="/decklists/op17.html">leader index</a></li>
            <li><a href="/newsletter.html">Newsletter archive</a> · <a href="/newsletter.xml">RSS</a> · <a href="{html.escape(DISCORD)}" target="_blank" rel="noopener">Discord</a></li>
          </ul>
          <p class="nl-actions">
            <a class="nl-cta" href="/newsletter.html">All issues</a>
            <a class="nl-cta nl-cta-ghost" href="/newsletter.xml">Subscribe with RSS</a>
            {prev_html}
          </p>
        </section>
"""


def template_guide_html() -> str:
    return """        <section class="nl-section" id="template">
          <p class="kicker">The weekly template</p>
          <div class="section-title"><h3>What each Sunday issue contains</h3></div>
          <p>A typical newsletter is a short, repeating brief: masthead, one-paragraph editor's note, a main story, two or three supporting items, then links. The Sunday Brief uses that shape, filled only with what this website provides.</p>
          <ol class="nl-template">
            <li><strong>Masthead.</strong> Issue number and the Sunday date, so the archive reads like a dated mailing.</li>
            <li><strong>Editor's note.</strong> What changed in the lists hosted here. No invented results.</li>
            <li><strong>The room this week.</strong> The homepage window (newest hosted lists) and the OP-set pie — the same share chart as the home page, not a copy of another metagame site.</li>
            <li><strong>Tier snapshot.</strong> S+ through A from this site's <a href="/tier-list.html">tier list</a>.</li>
            <li><strong>New lists we hosted.</strong> How many complete 50-card lists landed, which leaders, and a handful of firsts and regionals from <a href="/recent.html">recent lists</a>.</li>
            <li><strong>Featured special list.</strong> Aggregates this site builds, such as <a href="/decklists/saint-gunko/gunko.html">GUNKO</a>, plus starred lists.</li>
            <li><strong>Leader to learn.</strong> One hub to open — usually the OP-18 name that is actually showing up in the pie.</li>
            <li><strong>Keep reading.</strong> Weekly meta, matchups, OP-18 lists, Discord.</li>
          </ol>
        </section>"""


def subscribe_html() -> str:
    return f"""        <section class="nl-section" id="subscribe">
          <p class="kicker">Subscribe</p>
          <div class="section-title"><h3>A new issue every Sunday</h3></div>
          <p>This is a static site, so there is no email list to join. Follow the brief the same way people follow a typical web newsletter without handing over an address: RSS, the archive on this page, or Discord.</p>
          <div class="nl-subscribe">
            <a href="/newsletter.xml">
              <span class="kicker">RSS</span>
              <strong>Add the feed</strong>
              <span>New Sunday issues show up in any reader that speaks RSS or Atom.</span>
            </a>
            <a href="{html.escape(DISCORD)}" target="_blank" rel="noopener">
              <span class="kicker">Discord</span>
              <strong>Talk through the lists</strong>
              <span>The same community room linked from the rest of the site.</span>
            </a>
          </div>
        </section>"""


def hub_body(latest: dict | None, archive: list[dict], sunday: date, number: int) -> str:
    latest_block = "<p>The first issue is generating. Refresh this page after the Sunday script runs.</p>"
    if latest:
        latest_block = f"""        <a class="nl-latest" href="{html.escape(latest['href'])}">
          <span class="kicker">Latest issue · Sunday {pretty_date(latest['date'])} · #{latest.get('number') or number}</span>
          <strong>{html.escape(latest.get('title') or NEWSLETTER_NAME)}</strong>
          <span>{html.escape(latest.get('summary') or '')}</span>
          <span class="nl-latest-go">Read the issue →</span>
        </a>"""
    archive_items = []
    for row in archive:
        archive_items.append(
            f"""            <li>
              <a class="item" href="{html.escape(row['href'])}">
                <div>
                  <div style="font-weight:700">{html.escape(row.get('title') or NEWSLETTER_NAME)}</div>
                  <div class="muted" style="font-size:13px">Sunday {pretty_date(row['date'])} · Issue {row.get('number') or ''}</div>
                </div>
                <div class="link">Open →</div>
              </a>
            </li>"""
        )
    archive_html = "\n".join(archive_items) or "            <li>No issues yet.</li>"
    return f"""        <p class="kicker">{html.escape(NEWSLETTER_NAME)}</p>
        <h2>Weekly newsletter</h2>
        <p>A Sunday brief of the One Piece TCG lists this site hosts: the pie, the tier list, new 50-card decks, and special aggregates such as GUNKO. Written like a typical newsletter, counted from onepiecedecklists.com — not from another site's metagame page.</p>
{latest_block}
{subscribe_html()}
{template_guide_html()}
        <section class="nl-section" id="archive">
          <p class="kicker">Archive</p>
          <div class="section-title"><h3>Past Sundays</h3><a href="/newsletter.xml">RSS →</a></div>
          <ul class="list">
{archive_html}
          </ul>
        </section>
"""


def redirect_index() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta http-equiv="refresh" content="0;url=/newsletter.html" />
  <link rel="canonical" href="https://onepiecedecklists.com/newsletter.html" />
  <title>The Sunday Brief</title>
  <script>location.replace("/newsletter.html");</script>
</head>
<body>
  <p><a href="/newsletter.html">The Sunday Brief newsletter</a></p>
</body>
</html>
"""


def rfc822(day: date) -> str:
    dt = datetime(day.year, day.month, day.day, 9, 0, tzinfo=timezone.utc)
    return format_datetime(dt)


def write_rss(archive: list[dict], updated: date) -> None:
    items = []
    for row in archive:
        day = date.fromisoformat(row["date"])
        items.append(
            f"""    <item>
      <title>{xml_escape(row.get('title') or NEWSLETTER_NAME)}</title>
      <link>{SITE}{xml_escape(row['href'])}</link>
      <guid isPermaLink="true">{SITE}{xml_escape(row['href'])}</guid>
      <pubDate>{rfc822(day)}</pubDate>
      <description>{xml_escape(row.get('summary') or '')}</description>
    </item>"""
        )
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{xml_escape(NEWSLETTER_NAME)} — One Piece Decklists</title>
    <link>{SITE}/newsletter.html</link>
    <description>Weekly Sunday brief of hosted One Piece TCG lists, pie share, tiers, and special aggregates on onepiecedecklists.com.</description>
    <language>en</language>
    <lastBuildDate>{format_datetime(datetime.now(timezone.utc))}</lastBuildDate>
    <ttl>1440</ttl>
{chr(10).join(items)}
  </channel>
</rss>
"""
    (ROOT / "newsletter.xml").write_text(xml)


def patch_sitemap(rels: list[str], day: str) -> None:
    path = ROOT / "sitemap-core.xml"
    if not path.exists():
        return
    text = path.read_text()
    for rel in rels:
        loc = f"{SITE}/{rel.lstrip('/')}"
        if loc in text:
            text = re.sub(
                rf"(<loc>{re.escape(loc)}</loc><lastmod>)[^<]+",
                rf"\g<1>{day}",
                text,
            )
            continue
        text = text.replace(
            "</urlset>",
            f"  <url><loc>{html.escape(loc)}</loc><lastmod>{html.escape(day)}</lastmod></url>\n</urlset>",
            1,
        )
    path.write_text(text)


NAV_CURRENT = {
    "guides/weekly-meta.html": "weekly",
    "guides/matchups.html": "matchups",
    "guides/index.html": "guides",
    "tier-list.html": "tier",
    "recent.html": "recent",
    "search.html": "search",
    "format.html": "format",
    "op18-lists.html": "op18-lists",
    "eb05-lists.html": "eb05-lists",
    "extra-grand-battle.html": "egb",
    "decklists/op17.html": "leaders",
}


def patch_hub_nav() -> None:
    for rel in HUB_PAGES:
        path = ROOT / rel
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if not NAV_RE.search(text):
            continue
        text = NAV_RE.sub(
            seo.primary_nav_html(
                current=NAV_CURRENT.get(rel),
                home=rel == "index.html",
            ).strip("\n"),
            text,
            count=1,
        )
        text = re.sub(
            r'href="/css/site\.css(?:\?[^"]*)?"',
            f'href="/css/site.css?v={seo.CSS_VER}"',
            text,
        )
        text = re.sub(
            r'src="/js/site\.js(?:\?[^"]*)?"',
            f'src="/js/site.js?v={seo.JS_VER}"',
            text,
        )
        path.write_text(text)


def patch_guides_index() -> None:
    path = ROOT / "guides/index.html"
    if not path.exists():
        return
    text = path.read_text()
    if "Sunday newsletter" in text:
        return
    needle = '<li><a class="item" href="/guides/weekly-meta.html">'
    row = (
        '<li><a class="item" href="/newsletter.html"><div><div style="font-weight:700">Sunday newsletter</div>'
        '<div class="muted" style="font-size:13px">Weekly hosted-list brief, every Sunday</div></div>'
        '<div class="link">Open →</div></a></li>\n            '
    )
    if needle in text:
        text = text.replace(needle, row + needle, 1)
        path.write_text(text)


def article_ld(title: str, desc: str, url: str, day: str) -> str:
    payload = seo.article_jsonld(
        title=title,
        desc=desc,
        url=url,
        image=seo.DEFAULT_OG,
        date=day,
        author="One Piece Decklists",
        about="One Piece TCG newsletter",
    )
    payload["@type"] = "BlogPosting"
    payload["isPartOf"] = {"@type": "Blog", "name": NEWSLETTER_NAME, "url": SITE + "/newsletter.html"}
    return seo.jsonld_script(payload)


def ensure_rss_link(rel: str) -> None:
    path = ROOT / rel
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8", errors="ignore")
    if 'type="application/rss+xml"' in text:
        return
    line = (
        f'  <link rel="alternate" type="application/rss+xml" title="{html.escape(NEWSLETTER_NAME)}" '
        'href="/newsletter.xml" />\n'
    )
    for needle in ('  <link rel="stylesheet"', '<link rel="stylesheet"'):
        if needle in text:
            text = text.replace(needle, line + needle, 1)
            path.write_text(text)
            return


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", help="YYYY-MM-DD to treat as 'today'")
    parser.add_argument(
        "--refresh-home",
        action="store_true",
        help="Also rebuild homepage notes and weekly-meta so they link here.",
    )
    args = parser.parse_args(argv)
    today = date.fromisoformat(args.date) if args.date else date.today()
    sunday = issue_sunday(today)
    meta = load_json("data/home-meta.json", {})
    tier = load_json("data/tier-list.json", {})
    week = load_json("data/last-week-summary.json", {})
    stored = load_json("data/newsletter-index.json", {"issues": []})
    by_href = load_list_index()
    lists = week_lists(week, by_href)
    headline = issue_headline(meta, week)
    summary = issue_summary(meta, week, headline)
    href = f"/newsletter/{sunday.isoformat()}.html"
    issues = [row for row in (stored.get("issues") or []) if row.get("date") != sunday.isoformat()]
    issues.append(
        {
            "date": sunday.isoformat(),
            "href": href,
            "title": headline,
            "summary": summary,
        }
    )
    issues.sort(key=lambda row: row.get("date") or "", reverse=True)
    for i, row in enumerate(reversed(issues), start=1):
        row["number"] = i
    issues.sort(key=lambda row: row.get("date") or "", reverse=True)
    number = next(row["number"] for row in issues if row["date"] == sunday.isoformat())
    latest = issues[0]
    ISSUE_DIR.mkdir(parents=True, exist_ok=True)
    issue_html = shell(
        f"{headline} | {NEWSLETTER_NAME}",
        summary[:300],
        href,
        pretty_date(sunday.isoformat()),
        issue_body(sunday, number, headline, meta, tier, week, lists, issues),
        jsonld=article_ld(headline, summary[:300], SITE + href, sunday.isoformat()),
    )
    (ISSUE_DIR / f"{sunday.isoformat()}.html").write_text(issue_html)
    hub = shell(
        f"{NEWSLETTER_NAME} | One Piece Decklists",
        "Weekly Sunday newsletter of hosted One Piece TCG lists, pie share, tiers, and special lists such as GUNKO.",
        "/newsletter.html",
        "Newsletter",
        hub_body(latest, issues, sunday, number),
        jsonld=seo.jsonld_script(
            {
                "@context": "https://schema.org",
                "@type": "Blog",
                "name": NEWSLETTER_NAME,
                "url": SITE + "/newsletter.html",
                "description": "Weekly Sunday brief of hosted OPTCG lists on One Piece Decklists.",
                "publisher": seo.organization_node(),
            }
        ),
    )
    (ROOT / "newsletter.html").write_text(hub)
    (ISSUE_DIR / "index.html").write_text(redirect_index())
    write_rss(issues, sunday)
    INDEX_PATH.write_text(json.dumps({"updated": sunday.isoformat(), "issues": issues}, indent=2) + "\n")
    patch_sitemap(
        ["newsletter.html", "newsletter/index.html", href.lstrip("/")],
        sunday.isoformat(),
    )
    if args.refresh_home:
        load_mod("upgradepages", "scripts/upgrade-public-pages.py").patch_home()
        load_mod("notes", "scripts/write-meta-notes.py").main()
    patch_hub_nav()
    patch_guides_index()
    ensure_rss_link("index.html")
    print(
        json.dumps(
            {
                "sunday": sunday.isoformat(),
                "number": number,
                "hosted": week.get("hosted") or 0,
                "headline": headline,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
