#!/usr/bin/env python3
"""Write About, Contact, Terms, Affiliate disclosure, and Privacy pages.

Impact / TCGplayer reviewers look for a real publisher: who we are, how we
promote TCG products, FTC disclosure, contact, and that we are not a
marketplace seller promoting our own listings.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path("/workspace")
spec = importlib.util.spec_from_file_location("seocommon", ROOT / "scripts" / "seo_common.py")
seo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seo)

UPDATED = "12 December 2026"


def write(rel: str, html: str) -> None:
    path = ROOT / rel
    path.write_text(html)
    print("wrote", rel)


about_body = f"""        <h2>About One Piece Decklists</h2>
        <p class="muted">Independent OPTCG fan site · Last updated: {UPDATED}</p>
        <p>One Piece Decklists is an independent fan site for the Bandai <strong>ONE PIECE CARD GAME</strong> (OPTCG). We publish tournament 50-card lists, a weekly meta snapshot, a tier list, set spoilers, and a Sunday newsletter so competitive and casual players can see what is actually being played — and then buy the singles for those lists.</p>
        <p>This is a content site for One Piece TCG players. We are not Bandai, Shueisha, or Toei. We are <strong>not a TCGplayer marketplace seller</strong>. We do not list, stock, or sell One Piece cards on TCGplayer or anywhere else. Buy buttons send readers to TCGplayer's public marketplace so they can purchase from third-party sellers.</p>

        <section>
          <h3>What we publish</h3>
          <ul>
            <li><a href="/">Tournament decklists</a> with leader art, 50-card IDs, and event results</li>
            <li>A current-format <a href="/tier-list.html">tier list</a> and <a href="/guides/weekly-meta.html">weekly meta</a></li>
            <li>Set hubs for <a href="/op18-lists.html">OP-18</a> and <a href="/eb05-lists.html">EB-05</a>, plus spoilers</li>
            <li><a href="/guides/">Strategy guides</a> and a <a href="/newsletter.html">Sunday newsletter</a></li>
            <li>A <a href="https://discord.gg/adZ2WUQ3D" target="_blank" rel="noopener">Discord</a> for list talk</li>
          </ul>
        </section>

        <section>
          <h3>Who the site is for</h3>
          <p>The audience is people who play OPTCG: locals, online cups, Treasure Cups, regionals, and Championships. They come here to copy a 50-card list, check a leader's place in the meta, and buy missing singles. That is the same audience that shops for One Piece Card Game product on TCGplayer.</p>
        </section>

        <section>
          <h3>How we send players to TCGplayer</h3>
          <p>Every hosted list can open <strong>TCGplayer Mass Entry</strong> with that deck's cards, and every card line has a Buy link to that product. The helper at <a href="/shop/buy-list.html">Mass Entry list</a> copies the same lines TCGplayer expects. Those links are how we promote TCGplayer — to our readers, not to buy cards for ourselves, and not to promote a seller storefront of our own.</p>
          <p>The <a href="/shop/">Shop</a> is separate: Amazon accessories (sleeves, dice, playmats, deck boxes). It does not sell cards.</p>
          <p>If you buy through a TCGplayer or Amazon link, we may earn a commission. Price does not change. Full rules: <a href="/disclosure.html">Affiliate disclosure</a>.</p>
        </section>

        <section>
          <h3>Where lists come from</h3>
          <p>Tournament tables are credited to public sources such as Limitless Play. Community lists are public YouTube, web, and social posts that include a full 50-card ID list. We are a fan archive and meta site, not the official event organizer.</p>
        </section>

        <section>
          <h3>Contact</h3>
          <p>Questions, corrections, and partnership review: <a href="/contact.html">Contact</a>. Privacy: <a href="/privacy.html">Privacy Policy</a>. Use of the site: <a href="/terms.html">Terms</a>.</p>
        </section>
"""

contact_body = f"""        <h2>Contact</h2>
        <p class="muted">Last updated: {UPDATED}</p>
        <p>One Piece Decklists is run as an independent OPTCG fan site at <strong>onepiecedecklists.com</strong>. Use the channels below. We do not collect emails on this site and we do not run a mailing list — the <a href="/newsletter.html">Sunday newsletter</a> is published on the site and as <a href="/newsletter.xml">RSS</a>.</p>

        <section>
          <h3>Community and site questions</h3>
          <p>The public contact channel is Discord:</p>
          <p><a href="{seo.DISCORD}" target="_blank" rel="noopener">{seo.DISCORD}</a></p>
          <p>Use it for list corrections, meta questions, and site bugs. The same server is linked in the site header on every page.</p>
        </section>

        <section>
          <h3>Partnerships (TCGplayer, Impact, and similar)</h3>
          <p>If you are reviewing this site for the TCGplayer affiliate program, start here:</p>
          <ul>
            <li><a href="/about.html">About</a> — who we are, OPTCG-only audience, and how buy links work</li>
            <li><a href="/disclosure.html">Affiliate disclosure</a> — FTC wording on TCGplayer and Amazon links</li>
            <li><a href="/">Homepage</a> — live tournament lists, tier list, and meta chart</li>
            <li>Example buy flow: open any list (for example <a href="/decklists/saint-gunko.html">Saint Gunko</a>) and use <strong>Buy list on TCGplayer</strong></li>
          </ul>
          <p>We are not a TCGplayer marketplace seller. Affiliate links are for readers who want the singles on a published list. Reach us in Discord and point at this page.</p>
        </section>

        <section>
          <h3>Source code</h3>
          <p>The public repository is <a href="{seo.GITHUB}" target="_blank" rel="noopener">{seo.GITHUB}</a>.</p>
        </section>
"""

disclosure_body = f"""        <h2>Affiliate disclosure</h2>
        <p class="muted">Last updated: {UPDATED}</p>
        <p>Some links on One Piece Decklists are <strong>affiliate links</strong> (also labeled Affiliate link, Promotion, or #Ad). If you click one and buy, we may earn a commission. That does not change the price you pay. We are responsible for keeping this disclosure clear, conspicuous, and close to those links, per FTC endorsement guides and <a href="https://help.tcgplayer.com/hc/en-us/articles/31411199594391-TCGplayer-Partner-Guidelines" target="_blank" rel="noopener">TCGplayer Partner Guidelines</a>.</p>

        <section>
          <h3>TCGplayer</h3>
          <p>Buy buttons on decklists, leader hubs, and the Mass Entry helper link to TCGplayer. Those links may be tracked affiliate links. We may earn a commission if you purchase after clicking them. We use them so players can buy the singles on a 50-card OPTCG list from TCGplayer's marketplace.</p>
          <p><strong>We are not a TCGplayer marketplace seller.</strong> We do not list our own inventory on TCGplayer. Affiliate links are not for personal purchases and are not used to promote our own storefront. They are shared with this site's audience.</p>
          <p>On the page, look for buttons such as “Buy list on TCGplayer” and “Buy”. Those are affiliate links when they point at TCGplayer.</p>
        </section>

        <section>
          <h3>Amazon</h3>
          <p>We are an Amazon Associate. The <a href="/shop/">Shop</a> links to Amazon for sleeves, dice, playmats, deck boxes, and table extras, and we earn from qualifying purchases. The shop does not sell One Piece cards.</p>
        </section>

        <section>
          <h3>What we do not claim</h3>
          <ul>
            <li>We do not say we personally bought a product unless we did.</li>
            <li>We do not rank a list because of a retailer payout.</li>
            <li>Tournament results and card text stay attributed to their public sources.</li>
          </ul>
        </section>

        <section>
          <h3>Questions</h3>
          <p>See <a href="/privacy.html">Privacy</a> for cookies and ads, and <a href="/contact.html">Contact</a> if you need to reach us.</p>
        </section>
"""

terms_body = f"""        <h2>Terms of use</h2>
        <p class="muted">Last updated: {UPDATED}</p>
        <p>By using onepiecedecklists.com you agree to these terms. If you do not agree, do not use the site.</p>

        <section>
          <h3>The site</h3>
          <p>One Piece Decklists is a fan-made information site about the Bandai ONE PIECE CARD GAME. It is not affiliated with, endorsed by, or sponsored by Bandai, Shueisha, Toei, or TCGplayer except where an affiliate relationship is disclosed. Card names, artwork, and game terms belong to their owners.</p>
        </section>

        <section>
          <h3>What you may do</h3>
          <p>You may browse lists, copy a 50-card list for personal play, and follow buy links to retailers. Do not scrape the site in a way that harms the service, pass our pages off as official Bandai content, or use the site to commit fraud.</p>
        </section>

        <section>
          <h3>Decklists and sources</h3>
          <p>Tournament lists are republished with credit to public sources such as Limitless Play. Community lists come from public posts that include a full card ID list. We do not claim to own those original results. If you are a player or organizer and want a list taken down, contact us via <a href="/contact.html">Contact</a>.</p>
        </section>

        <section>
          <h3>Affiliate links and ads</h3>
          <p>Some links are affiliate links, described on the <a href="/disclosure.html">Affiliate disclosure</a> page. The site may also show third-party ads. Retailer checkouts, payments, and shipping are between you and that retailer. We do not process card payments and we do not sell singles.</p>
        </section>

        <section>
          <h3>No warranty</h3>
          <p>Lists, prices, legality, and meta notes can be wrong or out of date. Use official Bandai documents for tournament legality. The site is provided as is, without warranties of any kind.</p>
        </section>

        <section>
          <h3>Changes</h3>
          <p>We may update these terms by posting a new version on this page.</p>
        </section>
"""

privacy_body = f"""        <h2>Privacy Policy</h2>
        <p class="muted">Last updated: {UPDATED}</p>
        <p>One Piece Decklists ("we," "us," or "this site") respects your privacy. This Privacy Policy explains what information we collect when you visit onepiecedecklists.com, how we use it, and the choices you have.</p>

        <section>
          <h3>Information We Collect</h3>
          <p><strong>Automatically collected information:</strong> Like most websites, we automatically collect certain information when you visit, including your IP address, browser type, device type, pages viewed, and time spent on the site. This is collected through cookies, log files, and similar technologies.</p>
          <p><strong>Information you provide:</strong> If you join our Discord or contact us directly, any information you share there (such as a username or message) is subject to that platform's own privacy policy, not this one.</p>
          <p>We do not require account creation or collect personal information such as your name, email address, or payment details through this site. The <a href="/newsletter.html">Sunday newsletter</a> is published on the site and as an <a href="/newsletter.xml">RSS feed</a>. We do not run an email list or collect addresses for it.</p>
        </section>

        <section>
          <h3>Cookies</h3>
          <p>We use cookies and similar tracking technologies to:</p>
          <ul>
            <li>Understand how visitors use the site (analytics)</li>
            <li>Remember your light or dark theme in a first-party cookie named opdl-theme</li>
            <li>Support advertising, if and when ads are enabled on the site (see below)</li>
          </ul>
          <p>You can disable cookies through your browser settings. Doing so may affect some site functionality.</p>
        </section>

        <section>
          <h3>Advertising</h3>
          <p>This site may display advertisements served by third-party providers, including Google AdSense. Google and its partners may use cookies to serve ads based on your prior visits to this site or other websites. You can learn more about how Google uses data and opt out of personalized advertising by visiting <a href="https://adssettings.google.com/" target="_blank" rel="noopener">Google's Ads Settings</a> and reviewing <a href="https://policies.google.com/technologies/partner-sites" target="_blank" rel="noopener">How Google uses information from sites or apps that use our services</a>.</p>
        </section>

        <section>
          <h3>Affiliate partnerships</h3>
          <p>Some links on this site are affiliate links. If you buy through them, we may earn a commission. That does not change the price you pay. Read the full <a href="/disclosure.html">affiliate disclosure</a>.</p>
          <p><strong>Amazon.</strong> We are an Amazon Associate. The <a href="/shop/">Shop</a> links to Amazon for sleeves, dice, playmats, deck boxes, and table extras, and we earn from qualifying purchases.</p>
          <p><strong>TCGplayer.</strong> Buy links on decklists go to TCGplayer so you can purchase the singles on a list. Those links may be affiliate links, and we may earn a commission if you purchase after clicking them. We are not a TCGplayer marketplace seller and we do not use those links to promote our own listings.</p>
        </section>

        <section>
          <h3>Analytics</h3>
          <p>We may use third-party analytics services (such as Google Analytics) to understand site traffic and usage patterns. These services may collect information such as your IP address and browsing behavior on this site. This data is used in aggregate and is not used to personally identify you.</p>
        </section>

        <section>
          <h3>Children's Privacy</h3>
          <p>This site is not directed at children under 13, and we do not knowingly collect personal information from children under 13.</p>
        </section>

        <section>
          <h3>Third-Party Links</h3>
          <p>Our site links to third-party content, including tournament results, retailers, and Discord. We are not responsible for the privacy practices of these external sites.</p>
        </section>

        <section>
          <h3>Changes to This Policy</h3>
          <p>We may update this Privacy Policy from time to time. Changes will be posted on this page with an updated "Last updated" date.</p>
        </section>

        <section>
          <h3>Contact Us</h3>
          <p>If you have questions about this Privacy Policy, use the channels on our <a href="/contact.html">Contact</a> page, including our <a href="{seo.DISCORD}" target="_blank" rel="noopener">Discord</a>.</p>
          <p>One Piece Decklists is a fan site and is not affiliated with Bandai or Shueisha.</p>
        </section>
"""

PAGES = [
    {
        "rel": "about.html",
        "title": "About | One Piece Decklists",
        "description": "One Piece Decklists is an independent OPTCG fan site: tournament lists, meta, and TCGplayer buy links for the Bandai ONE PIECE CARD GAME. We do not sell singles.",
        "crumb": "About",
        "body": about_body,
        "schema_type": "AboutPage",
        "nav": "about",
    },
    {
        "rel": "contact.html",
        "title": "Contact | One Piece Decklists",
        "description": "Contact One Piece Decklists on Discord. Partnership and TCGplayer / Impact reviewers: About, affiliate disclosure, and how we send OPTCG players to buy singles.",
        "crumb": "Contact",
        "body": contact_body,
        "schema_type": "ContactPage",
        "nav": "about",
    },
    {
        "rel": "disclosure.html",
        "title": "Affiliate disclosure | One Piece Decklists",
        "description": "FTC affiliate disclosure for One Piece Decklists: TCGplayer buy links and Amazon Associates on the shop. We are not a TCGplayer marketplace seller.",
        "crumb": "Affiliate disclosure",
        "body": disclosure_body,
        "schema_type": "WebPage",
        "nav": "about",
    },
    {
        "rel": "terms.html",
        "title": "Terms of use | One Piece Decklists",
        "description": "Terms of use for onepiecedecklists.com, the independent OPTCG fan site for the Bandai ONE PIECE CARD GAME.",
        "crumb": "Terms of use",
        "body": terms_body,
        "schema_type": "WebPage",
        "nav": "about",
    },
    {
        "rel": "privacy.html",
        "title": "Privacy Policy | One Piece Decklists",
        "description": "Privacy Policy for One Piece Decklists: cookies, analytics, advertising, and affiliate links on onepiecedecklists.com.",
        "crumb": "Privacy Policy",
        "body": privacy_body,
        "schema_type": "WebPage",
        "nav": "about",
    },
]


def main() -> None:
    for page in PAGES:
        html = seo.policy_page_html(
            rel=page["rel"],
            title=page["title"],
            description=page["description"],
            crumb=page["crumb"],
            body=page["body"],
            schema_type=page["schema_type"],
            nav_current=page["nav"],
        )
        write(page["rel"], html)


if __name__ == "__main__":
    main()
