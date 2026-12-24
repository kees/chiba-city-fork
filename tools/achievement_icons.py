#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Make the achievements' icons (game/data/steam.json): for each, an
achieved icon, ID.png, and a locked one, ID_locked.png (grey and dim),
256x256, in game/art/achievements/. The game shows them on its own
Achievements screen and unlock notices (achievements.gd, builds without
Steam), and the same files are uploaded on the Steamworks site beside each
achievement's API name.

Each icon is cut from the game's own art (a location's background or a
dialog portrait), treated where the achievement calls for it (the copy's
glitch, SUNNY switched off), and framed in the game's neon cyan. PULLED
needs an ICE, taken from a cyberspace screenshot (Godot, under xvfb-run).
Fails if steam.json names an achievement without an icon here.

    tools/achievement_icons.py
"""

import json
import pathlib
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "game" / "art" / "achievements"
BG = ROOT / "game" / "art" / "bg"
PORTRAITS = ROOT / "game" / "art" / "portraits"
FONT = ROOT / "game" / "fonts" / "chakrapetch" / "ChakraPetch-SemiBold.ttf"
SIZE = 256
CYAN = (51, 217, 255)
GOLD = (255, 184, 64)
# The player's default portrait (Game.portrait), for the copy's icons.
PLAYER = PORTRAITS / "player_07.png"


def cut(path, cx, cy, size):
    """A square of an image, size pixels across about (cx, cy), at SIZE."""
    im = Image.open(path).convert("RGB")
    half = size // 2
    return im.crop((cx - half, cy - half, cx + half, cy + half)).resize(
        (SIZE, SIZE), Image.LANCZOS)


def glitch(im, strength, seed):
    """The copy's look (game/shaders/glitch.gdshader): bands of the image
    pushed sideways, its channels split, tinted cold cyan, scanned."""
    rng = np.random.default_rng(seed)
    a = np.asarray(im, dtype=np.float32)
    h, w, _ = a.shape
    out = np.empty_like(a)
    bands = 24
    shifts = np.where(rng.random(bands) < 0.45,
                      np.round((rng.random(bands) - 0.5) * 0.16 * w * strength), 0).astype(int)
    split = max(1, int(w * 0.012 * strength))
    xs = np.arange(w)
    for y in range(h):
        sx = np.clip(xs - shifts[y * bands // h], 0, w - 1)
        r = a[y, np.clip(sx + split, 0, w - 1), 0]
        g = a[y, sx, 1]
        b = a[y, np.clip(sx - split, 0, w - 1), 2]
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        mix = 0.55 * strength
        out[y, :, 0] = r * (1 - mix) + lum * 0.55 * 1.3 * mix
        out[y, :, 1] = g * (1 - mix) + lum * 0.95 * 1.3 * mix
        out[y, :, 2] = b * (1 - mix) + lum * 1.0 * 1.3 * mix
        if y % 3 == 0:
            out[y] *= 1 - 0.25 * strength
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def snow(im, start):
    """Static rising through the image from a fraction of its height down,
    as the deleted copy comes apart."""
    a = np.asarray(im, dtype=np.float32)
    h, w, _ = a.shape
    rng = np.random.default_rng(7)
    noise = rng.random((h, w, 1)) * 255
    fade = np.clip((np.arange(h) / h - start) / (1 - start), 0, 1)[:, None, None]
    return Image.fromarray(np.clip(a * (1 - fade) + noise * fade, 0, 255).astype(np.uint8))


def star(draw, cx, cy, r, fill, outline=None):
    import math
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.42
        ang = -math.pi / 2 + k * math.pi / 5
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    draw.polygon(pts, fill=fill, outline=outline, width=2)


def one_star(im):
    """SUNNY under a row of five stars, only the first lit."""
    im = ImageEnhance.Brightness(im).enhance(0.75)
    d = ImageDraw.Draw(im)
    d.rectangle((0, SIZE - 74, SIZE, SIZE - 18), fill=(8, 10, 16))
    for k in range(5):
        cx = SIZE / 2 + (k - 2) * 44
        star(d, cx, SIZE - 46, 20, GOLD if k == 0 else None,
             outline=None if k == 0 else (130, 118, 96))
    return im


def lights_out(im):
    """SUNNY switched off: nearly black, with the last line of a tube."""
    im = ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(0.1)).enhance(0.18)
    d = ImageDraw.Draw(im)
    d.rectangle((SIZE * 0.15, SIZE / 2 - 2, SIZE * 0.85, SIZE / 2 + 2), fill=(235, 245, 255))
    return im.filter(ImageFilter.GaussianBlur(0.6))


def retrained(im):
    """SUNNY in calmer colors: its gold turned toward a soft teal."""
    a = np.asarray(im, dtype=np.float32)
    lum = a.mean(axis=2, keepdims=True)
    teal = np.array([0.55, 0.95, 0.85])
    return Image.fromarray(np.clip(a * 0.35 + lum * teal * 0.9, 0, 255).astype(np.uint8))


def partners(img):
    """Two of the player side by side: the original and the copy."""
    face = cut(PLAYER, 250, 280, 420)
    left = face.crop((SIZE // 4, 0, SIZE * 3 // 4, SIZE))
    right = glitch(face, 0.8, 3).crop((SIZE // 4, 0, SIZE * 3 // 4, SIZE))
    out = Image.new("RGB", (SIZE, SIZE))
    out.paste(left, (0, 0))
    out.paste(right, (SIZE // 2, 0))
    return out


def merged(im):
    """The player, the right half still the copy."""
    g = glitch(im, 1.0, 5)
    out = im.copy()
    out.paste(g.crop((SIZE // 2, 0, SIZE, SIZE)), (SIZE // 2, 0))
    return out


def nobody(im):
    """Somebody new: the face blurred past knowing, a question mark on it."""
    im = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(14))).enhance(0.7)
    d = ImageDraw.Draw(im)
    d.text((SIZE / 2, SIZE / 2), "?", font=ImageFont.truetype(str(FONT), 150), fill=CYAN,
           anchor="mm")
    return im


def raiju(_):
    """The RAIJU PROTO-1, named for the thunder beast: a gold bolt over a
    dark cyberspace grid."""
    im = Image.new("RGB", (SIZE, SIZE), (6, 10, 28))
    d = ImageDraw.Draw(im)
    for k in range(0, SIZE, 24):
        d.line((k, 0, k, SIZE), fill=(20, 50, 90))
        d.line((0, k, SIZE, k), fill=(20, 50, 90))
    bolt = [(150, 24), (84, 138), (124, 138), (100, 232), (178, 106), (136, 106), (168, 24)]
    glow = Image.new("RGB", (SIZE, SIZE))
    ImageDraw.Draw(glow).polygon(bolt, fill=GOLD)
    im = Image.blend(im, Image.composite(glow, im, glow.convert("L").filter(
        ImageFilter.GaussianBlur(10))), 0.8)
    ImageDraw.Draw(im).polygon(bolt, fill=(255, 226, 150))
    return im


def full_stack(_):
    """A deck listing: the programs at their top levels, each with its
    level in gold pips."""
    im = Image.new("RGB", (SIZE, SIZE), (6, 10, 22))
    d = ImageDraw.Draw(im)
    mono = ImageFont.truetype(str(ROOT / "game" / "fonts" / "sharetechmono"
                                  / "ShareTechMono-Regular.ttf"), 21)
    rows = [("DRILL", 3), ("SPIKE", 3), ("MIRROR", 2), ("PATCH", 2), ("GHOST", 2),
            ("HAMMER", 1), ("WORM", 1)]
    for k, (name, level) in enumerate(rows):
        y = 26 + k * 30
        d.rectangle((22, y - 2, SIZE - 22, y + 24), outline=(30, 80, 110))
        d.text((32, y + 11), name, font=mono, fill=CYAN, anchor="lm")
        for p in range(level):
            x = SIZE - 40 - p * 18
            d.polygon([(x, y + 4), (x + 7, y + 11), (x, y + 18), (x - 7, y + 11)], fill=GOLD)
    return im


def bolt_over(im):
    """The RAIJU's gold bolt across a picture (the ICE, for the lot)."""
    im = ImageEnhance.Brightness(im).enhance(0.6)
    bolt = [(150, 24), (84, 138), (124, 138), (100, 232), (178, 106), (136, 106), (168, 24)]
    glow = Image.new("RGB", (SIZE, SIZE))
    ImageDraw.Draw(glow).polygon(bolt, fill=GOLD)
    im = Image.composite(glow, im, glow.convert("L").filter(ImageFilter.GaussianBlur(10)))
    ImageDraw.Draw(im).polygon(bolt, fill=(255, 226, 150))
    return im


def traced(_):
    """The trace meter, full, red."""
    im = Image.new("RGB", (SIZE, SIZE), (14, 4, 8))
    d = ImageDraw.Draw(im)
    mono = ImageFont.truetype(str(ROOT / "game" / "fonts" / "sharetechmono"
                                  / "ShareTechMono-Regular.ttf"), 30)
    red = (255, 60, 90)
    d.text((SIZE / 2, 92), "TRACE", font=mono, fill=(200, 200, 210), anchor="mm")
    d.text((SIZE / 2, 176), "100%", font=ImageFont.truetype(str(FONT), 52), fill=red,
           anchor="mm")
    glow = Image.new("RGB", (SIZE, SIZE))
    ImageDraw.Draw(glow).rectangle((30, 120, SIZE - 30, 138), fill=red)
    im = Image.fromarray(np.clip(np.asarray(im, dtype=np.int32) + np.asarray(
        glow.filter(ImageFilter.GaussianBlur(8)), dtype=np.int32), 0, 255).astype(np.uint8))
    ImageDraw.Draw(im).rectangle((30, 122, SIZE - 30, 136), fill=red)
    return im


def ice_shot():
    """A cyberspace screenshot with the housing registry's ICE, its shell
    whole, cached in build/steam/."""
    path = ROOT / "build" / "steam" / "ice.png"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24", "godot", "--path",
                        str(ROOT / "game"), "--resolution", "1920x1080", "--audio-driver",
                        "Dummy", "--", "--scene=cyberspace", "--target=housing_registry",
                        f"--shot={path}", "--wait=4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return path


# Each achievement: (source image, crop center x, y, crop size, treatment).
ICONS = {
    "FIVE_STARS": (BG / "kcf.png", 791, 322, 380, None),
    "ELECTROLYTES": (BG / "hotel_corridor.png", 1910, 800, 560, None),
    "PRIZE_WINDOW_REGULAR": (BG / "pachinko.png", 1280, 560, 560, None),
    "NOISY_NEIGHBOR": (None, 0, 0, 0, raiju),
    "PULLED": ("ice", 820, 580, 440, None),
    "COPY_DELETED": (PLAYER, 250, 280, 420, lambda im: snow(glitch(im, 1.0, 1), 0.45)),
    "COPY_MERGED": (PLAYER, 250, 280, 420, merged),
    "COPY_PARTNER": (None, 0, 0, 0, partners),
    "COPY_NAME": (PLAYER, 250, 280, 420, nobody),
    "SUNNY_SHUTDOWN": (PORTRAITS / "sunny.png", 240, 240, 480, lights_out),
    "SUNNY_RETRAINED": (PORTRAITS / "sunny.png", 240, 240, 480, retrained),
    "SUNNY_RATED": (PORTRAITS / "sunny.png", 240, 230, 480, one_star),
    "LAST_FERRY": (BG / "karaoke.png", 190, 630, 380, None),
    "PLANTS": (PORTRAITS / "plants.png", 240, 300, 440, None),
    "ALL_PROGRAMS": (None, 0, 0, 0, full_stack),
    "ALL_IMPLANTS": (BG / "clinic.png", 800, 680, 640, None),
    "NEUROMANCER": ("ice", 820, 580, 440, bolt_over),
    "FLATLINED": (BG / "clinic.png", 1410, 980, 720, None),
    "TRACED": (None, 0, 0, 0, traced),
}


def framed(im, locked):
    """The game's frame: faint scanlines, a vignette, and a neon edge
    (cyan and glowing when achieved; grey and dim when locked)."""
    if locked:
        im = ImageEnhance.Brightness(im.convert("L").convert("RGB")).enhance(0.42)
    a = np.asarray(im, dtype=np.float32)
    a[::3] *= 0.85
    yy, xx = np.mgrid[0:SIZE, 0:SIZE]
    r = np.hypot(xx - SIZE / 2, yy - SIZE / 2) / (SIZE / 2)
    a *= np.clip(1.15 - 0.35 * r ** 2, 0, 1)[:, :, None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    edge = (110, 118, 128) if locked else CYAN
    box = (6, 6, SIZE - 7, SIZE - 7)
    if not locked:
        glow = Image.new("RGB", (SIZE, SIZE))
        ImageDraw.Draw(glow).rounded_rectangle(box, radius=18, outline=CYAN, width=8)
        glow = glow.filter(ImageFilter.GaussianBlur(6))
        im = Image.fromarray(np.clip(np.asarray(im, dtype=np.int32)
                                     + np.asarray(glow, dtype=np.int32) * 0.8, 0, 255)
                             .astype(np.uint8))
    ImageDraw.Draw(im).rounded_rectangle(box, radius=18, outline=edge, width=4)
    return im


def main():
    ids = [a["id"] for a in json.loads((ROOT / "game" / "data" / "steam.json")
                                       .read_text(encoding="utf-8"))["achievements"]]
    missing = [i for i in ids if i not in ICONS]
    if missing:
        sys.exit(f"achievement_icons: no icon for {', '.join(missing)}")
    OUT.mkdir(parents=True, exist_ok=True)
    for aid in ids:
        src, cx, cy, size, treat = ICONS[aid]
        if src == "ice":
            src = ice_shot()
        im = cut(src, cx, cy, size) if src else None
        if treat:
            im = treat(im)
        framed(im, False).save(OUT / f"{aid}.png", optimize=True)
        framed(im, True).save(OUT / f"{aid}_locked.png", optimize=True)
    print(f"achievement_icons: {len(ids)} achievements, {2 * len(ids)} icons in "
          f"{OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
