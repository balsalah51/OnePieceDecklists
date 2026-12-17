#!/usr/bin/env python3
"""Publisher pages Impact / TCGplayer reviewers look for."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path("/workspace")


class PartnerPagesTest(unittest.TestCase):
    def test_legal_pages_exist(self):
        for name in (
            "about.html",
            "contact.html",
            "disclosure.html",
            "terms.html",
            "privacy.html",
            "partnerships.html",
            "cookies.html",
            "guides/buy-on-tcgplayer.html",
        ):
            path = ROOT / name
            self.assertTrue(path.exists(), name)
            text = path.read_text()
            self.assertIn("/disclosure.html", text)
            self.assertIn("impact-site-verification", text)
            self.assertIn('class="affiliate-banner"', text)

    def test_about_states_optcg_and_not_a_seller(self):
        text = (ROOT / "about.html").read_text()
        self.assertIn("not a TCGplayer marketplace seller", text)
        self.assertIn("Mass Entry", text)
        self.assertIn("OPTCG", text)
        self.assertIn("discord.gg/adZ2WUQ3D", text)

    def test_disclosure_is_ftc_clear(self):
        text = (ROOT / "disclosure.html").read_text()
        self.assertIn("affiliate links", text.lower())
        self.assertIn("commission", text.lower())
        self.assertIn("not a TCGplayer marketplace seller", text)
        self.assertIn("Amazon Associate", text)

    def test_privacy_does_not_claim_approved_partner(self):
        text = (ROOT / "privacy.html").read_text()
        self.assertNotIn("We are a TCGplayer affiliate.", text)
        self.assertIn("may be affiliate links", text)
        self.assertIn("/disclosure.html", text)
        self.assertIn("/contact.html", text)

    def test_homepage_and_shop_identity(self):
        home = (ROOT / "index.html").read_text()
        self.assertIn('id="about"', home)
        self.assertIn("Independent OPTCG fan site", home)
        self.assertIn("not a TCGplayer marketplace seller", home)
        self.assertIn("/about.html", home)
        self.assertIn("/disclosure.html", home)
        self.assertIn("/contact.html", home)
        shop = (ROOT / "shop/index.html").read_text()
        self.assertIn("Amazon accessories only", shop)
        self.assertIn("not a TCGplayer marketplace seller", shop)

    def test_footer_and_nav_generators(self):
        seo = (ROOT / "scripts/seo_common.py").read_text()
        self.assertIn('("/about.html", "About", "about")', seo)
        self.assertIn('("/partnerships.html", "Partnerships", "partnerships")', seo)
        self.assertIn('href="/disclosure.html"', seo)
        self.assertIn("publishingPrinciples", seo)
        self.assertIn("AFFILIATE_BANNER_HTML", seo)

    def test_stamp_is_idempotent_and_crawler_visible(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("seocommon", ROOT / "scripts" / "seo_common.py")
        seo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(seo)
        sample = """<!doctype html>
<html><head>
<title>x</title>
</head>
<body>
  <header>
    <nav aria-label="Primary">
      <div class="nav-menu">
        <a href="/shop/">Shop</a>
        <a href="/search.html">Search</a>
      </div>
    </nav>
  </header>
  <main>list</main>
  <footer>
    Shop · <a href="/privacy.html">Privacy</a>
  </footer>
</body></html>
"""
        once = seo.stamp_affiliate_chrome(sample)
        twice = seo.stamp_affiliate_chrome(once)
        self.assertEqual(once, twice)
        self.assertIn('class="affiliate-banner"', once)
        self.assertIn('href="/about.html"', once)
        self.assertIn('href="/partnerships.html"', once)
        self.assertIn('href="/cookies.html"', once)
        self.assertIn("impact-site-verification", once)
        self.assertIn("partner.tcgplayer.com/c/7670706/1780961/21018", once)
        self.assertIn('rel="sponsored noopener"', once)
        self.assertIn("or read the", once)
        self.assertGreaterEqual(once.count('href="/about.html"'), 2)
        self.assertNotIn("We are a TCGplayer affiliate.", once)
        self.assertLess(once.lower().find("</header>"), once.find("affiliate-banner"))
        self.assertLess(once.find("affiliate-banner"), once.lower().find("<footer"))
        self.assertGreater(once.find("affiliate-banner"), once.lower().find("</main>"))

    def test_public_pages_have_source_disclosure(self):
        samples = [
            ROOT / "index.html",
            ROOT / "decklists/saint-gunko.html",
            ROOT / "tier-list.html",
            ROOT / "shop/index.html",
            ROOT / "search.html",
        ]
        for path in samples:
            text = path.read_text()
            self.assertIn('class="affiliate-banner"', text, path.name)
            self.assertIn("/about.html", text, path.name)
            self.assertIn("/partnerships.html", text, path.name)
            self.assertIn("/cookies.html", text, path.name)
            self.assertIn("impact-site-verification", text, path.name)
            self.assertIn("partner.tcgplayer.com/c/7670706/1780961/21018", text, path.name)
            self.assertIn('rel="sponsored noopener"', text, path.name)
            self.assertIn("or read the", text, path.name)
            self.assertNotIn("We are a TCGplayer affiliate.", text)
            self.assertLess(text.lower().find("</header>"), text.find("affiliate-banner"), path.name)
            self.assertLess(text.find("affiliate-banner"), text.lower().find("<footer"), path.name)

    def test_public_html_source_is_crawler_visible(self):
        skip = {".git", "scripts", "node_modules", "discord-bot", "ballkeep"}
        skip_files = {"shop/custom-leaders.html", "newsletter/index.html"}
        pages = []
        for path in ROOT.rglob("*.html"):
            if any(part in path.parts for part in skip):
                continue
            rel = path.relative_to(ROOT).as_posix()
            if rel in skip_files:
                continue
            pages.append(path)
        self.assertGreater(len(pages), 8000)
        missing_banner = []
        missing_partner = []
        missing_about = []
        for path in pages:
            text = path.read_text(errors="replace")
            if "<header" not in text.lower():
                continue
            if 'class="affiliate-banner"' not in text:
                missing_banner.append(path.as_posix())
            if "partner.tcgplayer.com/c/7670706/1780961/21018" not in text:
                missing_partner.append(path.as_posix())
            if "/about.html" not in text:
                missing_about.append(path.as_posix())
        self.assertEqual(missing_banner[:8], [], f"no banner: {len(missing_banner)}")
        self.assertEqual(missing_partner[:8], [], f"no partner url: {len(missing_partner)}")
        self.assertEqual(missing_about[:8], [], f"no about: {len(missing_about)}")


if __name__ == "__main__":
    unittest.main()
