#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the game's website into build/site/, ready to upload as is (it
links everything relatively, so any directory works, such as
https://saturnianpress.com/chiba-city-fork/).

The page (site/index.html, site/style.css) gets the game's fonts with
their licenses, the capsule corridor as its backdrop, SUNNY, screenshots
from build/shots/ (tools/shots.sh), and a download for each export that
exists in build/export/ (make export-linux export-windows export-android),
packed with SHA-256 checksums. A missing export shows as coming soon.

    tools/site.py
"""

import datetime
import hashlib
import html
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "site"
EXPORT = ROOT / "build" / "export"
SHOTS = ROOT / "build" / "shots"
NAME = "chiba-city-fork"

FONTS = [("chakrapetch", "ChakraPetch-SemiBold.ttf"), ("ibmplexsans", "IBMPlexSans-VF.ttf"),
         ("sharetechmono", "ShareTechMono-Regular.ttf")]
# Screenshots (tools/shots.sh names) and their captions.
GALLERY = [
    ("03_street_hover", "The Starlight Capsule Inn, floor nine. Someone is waiting."),
    ("06_cyber_fight", "Cyberspace: the housing registry's ICE, shell and core."),
    ("14_faraday_juno", "The Faraday, the one room in Chiba SUNNY cannot hear."),
    ("28_gonda", "Gonda's noodle stand, under the expressway."),
    ("24_shop", "Tokiwa's prize window, where the prizes are software."),
    ("37_karaoke", "Encore karaoke. Mama Sakurai takes requests."),
]


def magick(*args):
    subprocess.run(["magick", *map(str, args)], check=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def size_text(path):
    return f"{path.stat().st_size / 1e6:.0f} MB"


def version():
    preset = (ROOT / "game" / "export_presets.cfg").read_text()
    ver = re.search(r'^version/name="([^"]+)"', preset, re.M).group(1)
    rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                         capture_output=True, text=True).stdout.strip()
    return f"{ver}-{rev}" if rev else ver


def shipped(folder, game_files):
    """A desktop build's files: the game's, then its LICENSES/ (make
    licenses copies them beside each export), as (path, name in archive)."""
    files = [(folder / f, f) for f in game_files]
    files += [(p, f"LICENSES/{p.name}") for p in sorted((folder / "LICENSES").glob("*"))]
    return files


def pack(ver):
    """The downloads: (platform, file or None, how-to text, button label)."""
    dl = OUT / "download"
    dl.mkdir(parents=True)
    out = []
    linux = EXPORT / "linux"
    if (linux / "chiba-city.x86_64").exists() and (linux / "chiba-city.pck").exists():
        path = dl / f"{NAME}-{ver}-linux-x86_64.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            for src, name in shipped(linux, ("chiba-city.x86_64", "chiba-city.pck")):
                tar.add(src, arcname=f"{NAME}/{name}")
        out.append(("Linux", path, "64-bit, any desktop distribution with OpenGL 3.3. Extract, "
                    "then run <code>chiba-city.x86_64</code>; keep the .pck beside it.",
                    "Download for Linux"))
    else:
        out.append(("Linux", None, "Coming soon.", ""))
    win = EXPORT / "windows"
    if (win / "chiba-city.exe").exists() and (win / "chiba-city.pck").exists():
        path = dl / f"{NAME}-{ver}-windows-x86_64.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for src, name in shipped(win, ("chiba-city.exe", "chiba-city.pck")):
                z.write(src, f"{NAME}/{name}")
        out.append(("Windows", path, "64-bit Windows 10 or later. Unzip, then run "
                    "<code>chiba-city.exe</code>. The build is unsigned, so SmartScreen may "
                    "ask first: More info, then Run anyway.", "Download for Windows"))
    else:
        out.append(("Windows", None, "Coming soon.", ""))
    apk = EXPORT / "android" / "chiba-city.apk"
    if apk.exists():
        path = dl / f"{NAME}-{ver}-android-arm64.apk"
        shutil.copyfile(apk, path)
        out.append(("Android", path, "64-bit ARM phones. Open the APK on the phone and allow "
                    "installs from your browser or file manager when asked. Updates install "
                    "over it and keep your saves.", "Download for Android"))
    else:
        out.append(("Android", None, "Coming soon.", ""))
    sums = [f"{sha256(p)}  {p.name}" for _, p, _, _ in out if p]
    (dl / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n")
    return out


def downloads_html(files):
    cards = []
    for platform, path, how, label in files:
        if path is None:
            cards.append(f'      <div class="file soon"><h3>{platform}</h3>'
                         f'<p class="how">{how}</p></div>')
            continue
        cards.append(
            f'      <div class="file"><h3>{platform}</h3>'
            f'<p class="meta">{html.escape(path.name)}<br>{size_text(path)}</p>'
            f'<p class="how">{how}</p>'
            f'<a class="button" href="download/{html.escape(path.name)}" download>{label}</a></div>')
    return "\n".join(cards)


def shots_html():
    img = OUT / "img"
    figs = []
    for i, (shot, caption) in enumerate(GALLERY):
        src = SHOTS / f"{shot}.png"
        if not src.exists():
            sys.exit(f"site: no {src.relative_to(ROOT)}; run tools/shots.sh")
        name = f"shot_{i + 1}.jpg"
        magick(src, "-resize", "1600x", "-quality", "84", img / name)
        figs.append(f'    <figure><a href="img/{name}"><img src="img/{name}" width="1600" '
                    f'height="900" loading="lazy" alt="{html.escape(caption)}"></a>'
                    f'<figcaption>{html.escape(caption)}</figcaption></figure>')
    return "\n".join(figs)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "img").mkdir(parents=True)
    (OUT / "fonts").mkdir()
    for folder, font in FONTS:
        shutil.copyfile(ROOT / "game" / "fonts" / folder / font, OUT / "fonts" / font)
        shutil.copyfile(ROOT / "game" / "fonts" / folder / "OFL.txt",
                        OUT / "fonts" / f"OFL-{folder}.txt")
    magick(ROOT / "game" / "art" / "bg" / "hotel_corridor.png", "-resize", "1920x",
           "-quality", "82", OUT / "img" / "hero.jpg")
    magick(ROOT / "game" / "art" / "icon.png", "-resize", "256x256", OUT / "img" / "icon.png")
    magick(ROOT / "game" / "art" / "portraits" / "sunny.png", "-resize", "192x",
           OUT / "img" / "sunny.png")
    ver = version()
    page = (ROOT / "site" / "index.html").read_text()
    page = (page.replace("{{VERSION}}", html.escape(ver))
            .replace("{{DATE}}", datetime.date.today().isoformat())
            .replace("{{SHOTS}}", shots_html())
            .replace("{{DOWNLOADS}}", downloads_html(pack(ver))))
    (OUT / "index.html").write_text(page)
    shutil.copyfile(ROOT / "site" / "style.css", OUT / "style.css")
    total = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"site: {OUT.relative_to(ROOT)}/ ({total / 1e6:.0f} MB); upload it as is")


if __name__ == "__main__":
    main()
