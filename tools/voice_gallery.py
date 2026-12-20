#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build an audio gallery of every voiced line: build/voices_gallery/index.html.

Lines are grouped by location and conversation node, in script order,
each with its speaker, text, and a player per voice version: the Kokoro
placeholders the game ships (game/audio/voice/) and VoxCPM2 renders
(build/voices_voxcpm/, from tools/voxcpm_voices.py) when present. A
header lists each character's voice description and VoxCPM reference
clip. Lines with pronoun tokens use their "they" recording.

    tools/voice_gallery.py
"""

import html
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIALOG = ROOT / "game" / "data" / "dialog"
OUT = ROOT / "build" / "voices_gallery"
VERSIONS = [("Kokoro (in game)", ROOT / "game" / "audio" / "voice"),
            ("VoxCPM2", ROOT / "build" / "voices_voxcpm")]
REFS = ROOT / "assets" / "voices"
# Locations in story order; any others follow alphabetically.
ORDER = ["hotel", "faraday", "pachinko", "noodle", "auction", "harbor", "karaoke",
         "depot", "callcenter", "clinic", "datacenter", "kcf"]


def voiced_lines(steps, cast):
    for s in steps:
        if s["type"] == "line" and cast.get(s["speaker"], {}).get("voice"):
            yield s
        for key in ("then", "else"):
            yield from voiced_lines(s.get(key, []), cast)
        for opt in s.get("options", []):
            yield from voiced_lines(opt["body"], cast)


def recording(folder, line_id):
    for name in (f"{line_id}.ogg", f"{line_id}.they.ogg"):
        if (folder / name).exists():
            return folder / name
    return None


def rel(path):
    return html.escape(str(path.relative_to(ROOT).as_posix()), quote=True)


def main():
    cast = json.loads((DIALOG / "cast.json").read_text())["characters"]
    files = sorted((f.stem for f in DIALOG.glob("*.json") if f.stem != "cast"),
                   key=lambda s: (ORDER.index(s) if s in ORDER else 99, s))
    sections, toc, count = [], [], 0
    for stem in files:
        nodes = json.loads((DIALOG / f"{stem}.json").read_text())["nodes"]
        blocks = []
        for node, steps in nodes.items():
            rows = []
            for s in voiced_lines(steps, cast):
                who = cast[s["speaker"]]
                players = "".join(
                    f"<div class=v><span>{html.escape(label)}</span>"
                    + (f"<audio controls preload=none src='../../{rel(p)}'></audio>"
                       if (p := recording(folder, s["id"])) else "<em>not rendered</em>")
                    + "</div>" for label, folder in VERSIONS)
                rows.append(f"<li><b style='color:#{who['color']}'>{html.escape(who['name'])}</b> "
                            f"{html.escape(s['text'])}<code>{s['id']}</code>{players}</li>")
                count += 1
            if rows:
                blocks.append(f"<h3>{html.escape(node)}</h3><ol>{''.join(rows)}</ol>")
        if blocks:
            toc.append(f"<a href='#{stem}'>{stem}</a>")
            sections.append(f"<section id={stem}><h2>{stem}</h2>{''.join(blocks)}</section>")
    voices = []
    for cid, who in cast.items():
        if not who.get("voice"):
            continue
        ref = REFS / f"{cid}.wav"
        player = (f"<audio controls preload=none src='../../{rel(ref)}'></audio>"
                  if ref.exists() else "<em>no reference yet</em>")
        voices.append(f"<tr><td style='color:#{who['color']}'>{html.escape(who['name'].replace('{copy}', 'The copy'))}</td>"
                      f"<td>{html.escape(who.get('voice_description', ''))}</td><td>{player}</td></tr>")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Chiba City voices</title>
<style>
body {{ margin: 0; background: #0b0d12; color: #e6edf3; font: 16px/1.5 sans-serif; }}
main {{ max-width: 1200px; margin: 0 auto; padding: 24px 16px 64px; }}
h1 {{ color: #33d9ff; }} h2 {{ color: #ffb840; margin-top: 40px; }}
h3 {{ color: #8b9bab; font-weight: normal; margin: 20px 0 4px; }}
nav a {{ color: #33d9ff; margin-right: 12px; }}
table {{ border-collapse: collapse; }} td {{ border-top: 1px solid #1c2a36; padding: 8px; vertical-align: top; }}
li {{ margin: 10px 0; }} code {{ color: #556; font-size: 12px; margin-left: 8px; }}
.v {{ display: flex; align-items: center; gap: 8px; margin: 4px 0; }}
.v span {{ width: 140px; color: #8b9bab; font-size: 14px; }} audio {{ height: 32px; }}
</style></head><body><main>
<h1>Chiba City voices</h1>
<p>{count} voiced lines. Each line plays in every voice version rendered so far.</p>
<nav>{''.join(toc)}</nav>
<h2>Characters</h2>
<table>{''.join(voices)}</table>
{''.join(sections)}
</main></body></html>
""", encoding="utf-8")
    print(f"wrote {OUT / 'index.html'} ({count} lines)")


if __name__ == "__main__":
    main()
