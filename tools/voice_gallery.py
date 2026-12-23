#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build an audio gallery of the game's music and every voiced line:
build/voices_gallery/index.html.

First the music: every loop in game/audio/music/, the places that play
it, and its description (the docstring of the function in tools/audio.py
that composes it). Then the voices: lines are grouped by location and
conversation node, in script order,
each with its speaker, text, and a player for the recording the game
plays (game/audio/voice/, from tools/voxcpm_voices.py). A header lists
each character's voice description and the reference clip its voice is
cloned from. Lines with pronoun tokens use their "they" recording.
tools/site.py puts the same sections on the website's unlinked gallery
page.

    tools/voice_gallery.py
"""

import html
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIALOG = ROOT / "game" / "data" / "dialog"
MUSIC = ROOT / "game" / "audio" / "music"
# Music played outside the locations, by the scene that plays it.
MUSIC_ELSEWHERE = {"street_night": ["Title screen"], "cyberspace": ["Cyberspace runs"],
                   "faraday_lounge": ["The ending"]}
OUT = ROOT / "build" / "voices_gallery"
VOICE = ROOT / "game" / "audio" / "voice"
REFS = ROOT / "assets" / "voices"
# Locations in story order; any others follow alphabetically.
ORDER = ["hotel", "faraday", "pachinko", "noodle", "auction", "harbor", "karaoke",
         "depot", "callcenter", "clinic", "datacenter", "kcf"]

# The page's frame; CSS styles the sections, and the site's page adds it
# to the shipped gallery's.
BASE_CSS = """body { margin: 0; background: #0b0d12; color: #e6edf3; font: 16px/1.5 sans-serif; }
main { max-width: 1200px; margin: 0 auto; padding: 24px 16px 64px; }
h1 { color: #33d9ff; } h2 { color: #ffb840; margin-top: 40px; }
"""
CSS = """h3 { color: #8b9bab; font-weight: normal; margin: 20px 0 4px; }
nav a { color: #33d9ff; margin-right: 12px; }
table { border-collapse: collapse; } td { border-top: 1px solid #1c2a36; padding: 8px; vertical-align: top; }
li { margin: 10px 0; } code { color: #556; font-size: 12px; margin-left: 8px; }
audio { height: 32px; }
"""


def voiced_lines(steps, cast):
    for s in steps:
        if s["type"] == "line" and cast.get(s["speaker"], {}).get("voice_description"):
            yield s
        for key in ("then", "else"):
            yield from voiced_lines(s.get(key, []), cast)
        for opt in s.get("options", []):
            yield from voiced_lines(opt["body"], cast)


def recording(line_id):
    for name in (f"{line_id}.ogg", f"{line_id}.they.ogg"):
        if (VOICE / name).exists():
            return VOICE / name
    return None


def player(url):
    return f"<audio controls preload=none src='{html.escape(url, quote=True)}'></audio>"


def music_rows(link):
    """One table row per music loop: name, where it plays, description, player."""
    spec = importlib.util.spec_from_file_location("audio", ROOT / "tools" / "audio.py")
    audio = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audio)
    makers = {name: fn for name, fn, _ in audio.LOCATION_MUSIC}
    makers.update(street_night=audio.street_night, cyberspace=audio.cyberspace,
                  faraday_lounge=audio.faraday_lounge)
    where = {k: list(v) for k, v in MUSIC_ELSEWHERE.items()}
    for f in sorted((ROOT / "game" / "data" / "locations").glob("*.json")):
        if f.name.endswith((".regions.json", ".fx.json")):
            continue
        loc = json.loads(f.read_text())
        track = pathlib.PurePosixPath(loc.get("music", "")).stem
        if track:
            where.setdefault(track, []).insert(0, loc["name"])
    rows = []
    for path in sorted(MUSIC.glob("*.ogg"), key=lambda p: (not where.get(p.stem), p.stem)):
        fn = makers.get(path.stem)
        about = " ".join((fn.__doc__ or "").split()) if fn else ""
        places = ", ".join(where.get(path.stem, [])) or "unused"
        rows.append(f"<tr><td><b>{html.escape(path.stem)}</b><br><small>{html.escape(places)}"
                    f"</small></td><td>{html.escape(about)}</td>"
                    f"<td>{player(link(path))}</td></tr>")
    return rows


def sections(link):
    """The music, characters, and voiced lines sections; link(path) is
    the URL of a file in the repo. Returns the summary line, the
    navigation links, the HTML, and the number of lines."""
    cast = json.loads((DIALOG / "cast.json").read_text())["characters"]
    music = music_rows(link)
    files = sorted((f.stem for f in DIALOG.glob("*.json") if f.stem != "cast"),
                   key=lambda s: (ORDER.index(s) if s in ORDER else 99, s))
    lines, toc, count = [], [], 0
    for stem in files:
        nodes = json.loads((DIALOG / f"{stem}.json").read_text())["nodes"]
        blocks = []
        for node, steps in nodes.items():
            rows = []
            for s in voiced_lines(steps, cast):
                who = cast[s["speaker"]]
                p = recording(s["id"])
                audio = player(link(p)) if p else "<em>not rendered</em>"
                rows.append(f"<li><b style='color:#{who['color']}'>{html.escape(who['name'])}</b> "
                            f"{html.escape(s['text'])}<code>{s['id']}</code><div>{audio}</div></li>")
                count += 1
            if rows:
                blocks.append(f"<h3>{html.escape(node)}</h3><ol>{''.join(rows)}</ol>")
        if blocks:
            toc.append(f"<a href='#{stem}'>{stem}</a>")
            lines.append(f"<section id={stem}><h2>{stem}</h2>{''.join(blocks)}</section>")
    voices = []
    for cid, who in cast.items():
        if not who.get("voice_description"):
            continue
        ref = REFS / f"{cid}.wav"
        clip = player(link(ref)) if ref.exists() else "<em>no reference yet</em>"
        voices.append(f"<tr><td style='color:#{who['color']}'>{html.escape(who['name'].replace('{copy}', 'The copy'))}</td>"
                      f"<td>{html.escape(who.get('voice_description', ''))}</td><td>{clip}</td></tr>")
    summary = f"{len(music)} music loops and {count} voiced lines, as the game plays them."
    nav = "<a href='#music'>music</a><a href='#characters'>characters</a>" + "".join(toc)
    body = f"""<h2 id=music>Music</h2>
<table>{''.join(music)}</table>
<h2 id=characters>Characters</h2>
<table>{''.join(voices)}</table>
{''.join(lines)}
"""
    return summary, nav, body, count


def main():
    summary, nav, body, count = sections(lambda p: "../../" + p.relative_to(ROOT).as_posix())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chiba City Fork music and voices</title>
<style>
{BASE_CSS}{CSS}</style></head><body><main>
<h1>Chiba City Fork music and voices</h1>
<p>{summary}</p>
<nav>{nav}</nav>
{body}</main></body></html>
""", encoding="utf-8")
    print(f"wrote {OUT / 'index.html'} ({count} lines)")


if __name__ == "__main__":
    main()
