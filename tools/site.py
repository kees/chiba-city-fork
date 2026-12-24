#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the game's website into build/site/, ready to upload as is (it
links everything relatively, so any directory works, such as
https://saturnianpress.com/chiba-city-fork/).

The page (site/index.html, site/style.css) gets the game's fonts with
their licenses, the capsule corridor as its backdrop, screenshots
from build/shots/ (tools/shots.sh), and a download for each export that
exists in build/export/ (make export-linux export-windows export-android),
packed with SHA-256 checksums. A missing export shows as coming soon.
It also builds gallery/, which nothing links to: every location, the
street map, the portraits, the music, and every voiced line. With
--gallery it rebuilds only that, in seconds (to listen to new lines).

    tools/site.py [--gallery]
"""

import datetime
import hashlib
import html
import json
import pathlib
import shutil
import subprocess
import sys
import tarfile
import zipfile

import shipped_gallery
import voice_gallery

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
    ("14_faraday_juno", "The Faraday: copper in the walls, and nobody listening."),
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
    """The build the exports were stamped with (release.json)."""
    rel = json.loads((ROOT / "release.json").read_text(encoding="utf-8"))
    return f"{rel['version']}.{rel['build']}"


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
        # The hero's Download button jumps to the visitor's card by this id.
        anchor = f'id="download-{platform.lower()}"'
        if path is None:
            cards.append(f'      <div class="file soon" {anchor}><h3>{platform}</h3>'
                         f'<p class="how">{how}</p></div>')
            continue
        cards.append(
            f'      <div class="file" {anchor}><h3>{platform}</h3>'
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


def gallery():
    """gallery/index.html, linked from nowhere: the shipped art of
    tools/shipped_gallery.py and the music and voices of
    tools/voice_gallery.py on one page, with copies of the files they
    play and show."""
    out = OUT / "gallery"
    if out.exists():
        shutil.rmtree(out)

    def link(path):
        rel = path.relative_to(ROOT).as_posix()
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, out / rel)
        return rel

    art, nlocs, nfaces = shipped_gallery.sections(out, link)
    summary, nav, sound, nlines = voice_gallery.sections(link)
    fonts = "".join(f'@font-face {{ font-family: "{family}"; {weight}font-display: swap;\n'
                    f'  src: url("../fonts/{font}") format("truetype"); }}\n'
                    for family, weight, font in (
                        ("Chakra Petch", "font-weight: 600; ", "ChakraPetch-SemiBold.ttf"),
                        ("IBM Plex Sans", "font-weight: 100 700; ", "IBMPlexSans-VF.ttf")))
    (out / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Chiba City Fork gallery</title>
<style>
{fonts}{shipped_gallery.CSS}{voice_gallery.CSS}</style></head><body><main>
<h1>Chiba City Fork gallery</h1>
<p>{shipped_gallery.INTRO}</p>
<p>{summary}</p>
<nav><a href='#map'>map</a><a href='#locations'>locations</a><a href='#portraits'>portraits</a>{nav}</nav>
{art}{sound}</main></body></html>
""", encoding="utf-8")
    print(f"site: gallery/ ({nlocs} locations, {nfaces} portraits, {nlines} voiced lines)")


def fonts():
    (OUT / "fonts").mkdir(parents=True, exist_ok=True)
    for folder, font in FONTS:
        shutil.copyfile(ROOT / "game" / "fonts" / folder / font, OUT / "fonts" / font)
        shutil.copyfile(ROOT / "game" / "fonts" / folder / "OFL.txt",
                        OUT / "fonts" / f"OFL-{folder}.txt")


def main():
    if sys.argv[1:] == ["--gallery"]:
        fonts()
        gallery()
        return
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "img").mkdir(parents=True)
    fonts()
    # The corridor from the top of the doorway's frame down (y 314 of the
    # 1440-pixel render): the ceiling above it is left out.
    magick(ROOT / "game" / "art" / "bg" / "hotel_corridor.png", "-crop", "2560x1126+0+314",
           "+repage", "-resize", "1920x", "-quality", "82", OUT / "img" / "hero.jpg")
    magick(ROOT / "game" / "art" / "icon.png", "-resize", "256x256", OUT / "img" / "icon.png")
    ver = version()
    page = (ROOT / "site" / "index.html").read_text()
    page = (page.replace("{{VERSION}}", html.escape(ver))
            .replace("{{DATE}}", datetime.date.today().isoformat())
            .replace("{{SHOTS}}", shots_html())
            .replace("{{DOWNLOADS}}", downloads_html(pack(ver))))
    (OUT / "index.html").write_text(page)
    shutil.copyfile(ROOT / "site" / "style.css", OUT / "style.css")
    gallery()
    total = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"site: {OUT.relative_to(ROOT)}/ ({total / 1e6:.0f} MB); upload it as is")


if __name__ == "__main__":
    main()
