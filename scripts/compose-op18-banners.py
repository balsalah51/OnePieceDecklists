#!/usr/bin/env python3
"""Compose homepage banners from OP-18 / S-A-B leader card faces."""

from __future__ import annotations

import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = Path("/workspace")
UA = "OnePieceDecklists/1.0 (+https://onepiecedecklists.com)"
W, H = 1920, 1080
OUT = {
    "meta": ROOT / "img/home-banner-meta.jpg",
    "gunko": ROOT / "img/home-banner-gunko.jpg",
    "luffy": ROOT / "img/home-banner-luffy.jpg",
    "rocks": ROOT / "img/home-banner-rocks.jpg",
    "enel": ROOT / "img/home-banner-enel.jpg",
    "kaido": ROOT / "img/home-banner-kaido.jpg",
    "hancock": ROOT / "img/home-banner-hancock.jpg",
}


def remote_urls(cid: str) -> list[str]:
    set_code = cid.split("-")[0]
    return [
        f"https://cards.oplaytcg.com/{set_code}/en/{cid}.webp",
        f"https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/one-piece/{set_code}/{cid}_EN.webp",
    ]


def load_card(cid: str) -> Image.Image:
    set_code = cid.split("-")[0]
    local = ROOT / "img" / "cards" / set_code / f"{cid}.webp"
    if not (local.exists() and local.stat().st_size > 800):
        local.parent.mkdir(parents=True, exist_ok=True)
        last_err = ""
        for url in remote_urls(cid):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = resp.read()
                if len(data) > 800 and data[:1] != b"<":
                    local.write_bytes(data)
                    break
                last_err = "not-an-image"
            except Exception as exc:  # noqa: BLE001
                last_err = str(exc)
        else:
            raise FileNotFoundError(f"{cid} {last_err}")
    return Image.open(local).convert("RGBA")


FACE_BOX = {
    "OP18-060": (0.38, 0.03, 0.98, 0.30),
    "OP18-119": (0.10, 0.04, 0.92, 0.40),
    "OP18-022": (0.22, 0.10, 0.98, 0.40),
    "OP18-021": (0.08, 0.04, 0.92, 0.38),
    "OP18-079": (0.18, 0.04, 0.90, 0.36),
    "OP18-001": (0.10, 0.05, 0.90, 0.38),
    "OP17-039": (0.08, 0.03, 0.92, 0.38),
    "OP15-058": (0.08, 0.04, 0.92, 0.38),
    "EB05-010": (0.08, 0.04, 0.90, 0.38),
    "OP09-042": (0.08, 0.04, 0.90, 0.38),
    "ST37-001": (0.10, 0.04, 0.92, 0.38),
    "ST38-001": (0.08, 0.04, 0.90, 0.38),
}


def face_crop(im: Image.Image, cid: str = "") -> Image.Image:
    w, h = im.size
    left, top, right, bottom = FACE_BOX.get(cid, (0.08, 0.045, 0.92, 0.40))
    return im.crop((int(w * left), int(h * top), int(w * right), int(h * bottom)))


def cover(im: Image.Image, tw: int, th: int) -> Image.Image:
    scale = max(tw / im.width, th / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left = max(0, (nw - tw) // 2)
    top = max(0, (nh - th) // 2)
    return im.crop((left, top, left + tw, top + th))


def canvas() -> Image.Image:
    strip = Image.new("RGB", (1, H), "#140c18")
    px = strip.load()
    for y in range(H):
        t = y / max(H - 1, 1)
        r = int(20 + (138 - 20) * (1 - t) * 0.35)
        g = int(12 + (21 - 12) * (1 - t))
        b = int(24 + (72 - 24) * t * 0.55)
        px[0, y] = (r, g, b)
    return strip.resize((W, H), Image.Resampling.BILINEAR)


def paste_face(base: Image.Image, face: Image.Image, box: tuple[int, int, int, int], *, glow: bool = True) -> None:
    x, y, w, h = box
    cut = cover(face, w, h).convert("RGB")
    if glow:
        shadow = Image.new("RGBA", (w + 48, h + 48), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle((10, 14, w + 30, h + 34), 18, fill=(0, 0, 0, 150))
        shadow = shadow.filter(ImageFilter.GaussianBlur(16))
        base.paste(shadow, (x - 20, y - 16), shadow)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 22, fill=255)
    base.paste(cut, (x, y), mask)


def label(draw: ImageDraw.ImageDraw, kicker: str, title: str) -> None:
    fonts = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    kicker_font = title_font = ImageFont.load_default()
    for path in fonts:
        if Path(path).exists():
            kicker_font = ImageFont.truetype(path, 28)
            title_font = ImageFont.truetype(path, 72)
            break
    draw.text((72, 78), kicker, font=kicker_font, fill=(196, 163, 90))
    draw.text((70, 118), title, font=title_font, fill=(255, 248, 240))
    draw.text((72, 210), "Tournament lists  ·  Tier list  ·  Meta chart", font=kicker_font, fill=(255, 255, 255, 200))


def save(img: Image.Image, path: Path) -> None:
    out = ImageEnhance.Contrast(img).enhance(1.06)
    out = ImageEnhance.Color(out).enhance(1.08)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path, "JPEG", quality=88, optimize=True, progressive=True)
    print("wrote", path, path.stat().st_size)


def portrait_banner(cid: str, kicker: str, title: str, dest: Path) -> None:
    img = canvas()
    face = face_crop(load_card(cid), cid)
    paste_face(img, face, (980, 40, 860, 1000))
    paste_face(img, face, (70, 300, 420, 620), glow=False)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((0, 0, 780, H), fill=(16, 8, 14, 90))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    label(ImageDraw.Draw(img), kicker, title)
    save(img, dest)


def meta_banner(dest: Path) -> None:
    img = canvas()
    faces = [
        ("OP18-060", (720, 40, 560, 780)),
        ("ST38-001", (1180, 80, 420, 600)),
        ("OP17-039", (1480, 420, 380, 540)),
        ("OP18-021", (80, 280, 340, 500)),
        ("ST37-001", (360, 520, 300, 440)),
        ("OP09-042", (90, 720, 240, 320)),
        ("OP18-079", (1280, 700, 280, 340)),
        ("OP18-001", (560, 760, 220, 280)),
    ]
    for cid, box in faces:
        paste_face(img, face_crop(load_card(cid), cid), box)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((0, 0, 640, H), fill=(12, 6, 14, 110))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    label(ImageDraw.Draw(img), "OP-18 · ST-38 CROC", "One Piece Decklists")
    save(img, dest)


def gunko_banner(dest: Path) -> None:
    img = canvas()
    paste_face(img, face_crop(load_card("OP18-060"), "OP18-060"), (900, 20, 680, 980))
    paste_face(img, face_crop(load_card("OP18-119"), "OP18-119"), (430, 220, 500, 740))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((0, 0, 420, H), fill=(16, 8, 14, 90))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    label(ImageDraw.Draw(img), "OP-18 META", "Saint Gunko")
    save(img, dest)


def main() -> None:
    meta_banner(OUT["meta"])
    gunko_banner(OUT["gunko"])
    portrait_banner("ST37-001", "ST-37 LUFFY", "Alabasta Straw Hat", OUT["luffy"])
    portrait_banner("OP17-039", "S TIER", "Rocks D. Xebec", OUT["rocks"])
    portrait_banner("ST38-001", "ST-38 CROC", "Baroque Works", OUT["enel"])
    portrait_banner("OP18-021", "OP-18 FRANKY", "Iron Pirate", OUT["kaido"])
    portrait_banner("OP18-079", "OP-18 SPANDAM", "CP9 Chief", OUT["hancock"])


if __name__ == "__main__":
    main()
