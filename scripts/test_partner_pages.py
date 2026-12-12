#!/usr/bin/env python3
"""Publisher pages Impact / TCGplayer reviewers look for."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path("/workspace")


class PartnerPagesTest(unittest.TestCase):
    def test_legal_pages_exist(self):
        for name in ("about.html", "contact.html", "disclosure.html", "terms.html", "privacy.html"):
            path = ROOT / name
            self.assertTrue(path.exists(), name)
            text = path.read_text()
            self.assertIn("ONE PIECE CARD GAME", text)
            self.assertIn("/disclosure.html", text)
            self.assertIn("impact-site-verification", text)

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
        self.assertIn('href="/disclosure.html"', seo)
        self.assertIn("publishingPrinciples", seo)


if __name__ == "__main__":
    unittest.main()
