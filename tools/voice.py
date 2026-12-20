#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate placeholder voice lines with a Kokoro TTS server.

Reads compiled dialog (game/data/dialog/*.json) and the cast
(assets/dialog/cast.json), and writes one Ogg Vorbis file per voiced
line to game/audio/voice/<line id>.ogg. Lines that refer to the player
with pronoun tokens get one file per pronoun set:
<line id>.she.ogg, <line id>.he.ogg, and <line id>.they.ogg.

Only voices from the official Kokoro-82M release (Apache-2.0) may be
used; see OFFICIAL_VOICES. A manifest records a hash of everything that
shaped each file, so unchanged lines are not regenerated, and files for
deleted lines are removed.

The server URL comes from $KOKORO_URL.
"""

import argparse
import concurrent.futures
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.request

# hexgrad/Kokoro-82M v1.0 voices/ directory, Apache-2.0.
OFFICIAL_VOICES = set("""
af_alloy af_aoede af_bella af_heart af_jessica af_kore af_nicole af_nova
af_river af_sarah af_sky am_adam am_echo am_eric am_fenrir am_liam
am_michael am_onyx am_puck am_santa bf_alice bf_emma bf_isabella bf_lily
bm_daniel bm_fable bm_george bm_lewis ef_dora em_alex em_santa ff_siwis
hf_alpha hf_beta hm_omega hm_psi if_sara im_nicola jf_alpha jf_gongitsune
jf_nezumi jf_tebukuro jm_kumo pf_dora pm_alex pm_santa zf_xiaobei
zf_xiaoni zf_xiaoxiao zf_xiaoyi zm_yunjian zm_yunxi zm_yunxia zm_yunyang
""".split())

PRONOUNS = {
    "she": {"they": "she", "them": "her", "their": "her", "theirs": "hers",
            "themself": "herself", "is": "is", "was": "was", "has": "has",
            "s": "s", "es": "es"},
    "he": {"they": "he", "them": "him", "their": "his", "theirs": "his",
           "themself": "himself", "is": "is", "was": "was", "has": "has",
           "s": "s", "es": "es"},
    "they": {"they": "they", "them": "them", "their": "their",
             "theirs": "theirs", "themself": "themself", "is": "are",
             "was": "were", "has": "have", "s": "", "es": ""},
}

# Post-processing per cast "fx" setting, as ffmpeg filter chains.
FX = {
    "none": "",
    "panel": "highpass=f=280,lowpass=f=7000,"
             "aecho=0.8:0.6:9|17:0.18|0.10,acompressor=threshold=0.1:ratio=3",
    # The copy: audible but not human. Pitched down a little (Kokoro
    # renders at 24 kHz), flanged into a metallic double, a short slapback
    # echo, light bit crushing, and a fast flutter like a bad signal.
    "copy": "asetrate=24000*0.93,aresample=24000,atempo=1/0.93,"
            "flanger=delay=3:depth=4:regen=40:width=60:speed=0.6,"
            "aecho=0.75:0.6:28|61:0.32|0.16,"
            "acrusher=bits=9:mix=0.22:mode=log,"
            "tremolo=f=11:d=0.22,"
            "highpass=f=160,acompressor=threshold=0.1:ratio=4",
}
LOUDNORM = "loudnorm=I=-18:TP=-2:LRA=9"
FX_VERSION = 2
TOKEN_RE = re.compile(r"\{([A-Za-z_]+)\}")


def expand(text, pron):
    table = PRONOUNS[pron]

    def sub(m):
        tok = m.group(1)
        word = table.get(tok.lower())
        if word is None:
            raise ValueError(f"unknown token {tok}")
        return word[:1].upper() + word[1:] if tok[0].isupper() else word
    return TOKEN_RE.sub(sub, text)


def apply_lexicon(text, lexicon):
    for word, ipa in lexicon.items():
        text = re.sub(rf"\b{re.escape(word)}\b", f"[{word}]({ipa})", text)
    return text


def jobs_for(dialog_dir, cast, lexicon):
    """Yield (filename, params) for every voiced line variant."""
    def walk(steps):
        for s in steps:
            if s["type"] == "line":
                yield s
            for key in ("then", "else"):
                yield from walk(s.get(key, []))
            for opt in s.get("options", []):
                yield from walk(opt["body"])

    for f in sorted(dialog_dir.glob("*.json")):
        if f.name == "cast.json":
            continue
        nodes = json.loads(f.read_text(encoding="utf-8"))["nodes"]
        for steps in nodes.values():
            for line in walk(steps):
                who = cast.get(line["speaker"])
                if not who or not who.get("voice"):
                    continue
                # A voice may be an even blend of official voices, "a+b".
                for part in who["voice"].split("+"):
                    if part not in OFFICIAL_VOICES:
                        sys.exit(f"error: {line['speaker']} uses unofficial voice "
                                 f"{part}")
                text = line["text"].replace("*", "")
                variants = (PRONOUNS if TOKEN_RE.search(text) else [None])
                for pron in variants:
                    said = expand(text, pron) if pron else text
                    params = {
                        "voice": who["voice"],
                        "speed": who.get("speed", 1.0),
                        "fx": who.get("fx", "none"),
                        "input": apply_lexicon(said, lexicon),
                        "fx_version": FX_VERSION,
                    }
                    name = line["id"] + (f".{pron}" if pron else "") + ".ogg"
                    yield name, params


def digest(params):
    return hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:16]


def render(url, out_dir, name, params):
    body = json.dumps({
        "model": "kokoro", "input": params["input"], "voice": params["voice"],
        "speed": params["speed"], "response_format": "wav",
    }).encode()
    req = urllib.request.Request(url.rstrip("/") + "/v1/audio/speech", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        wav = resp.read()
    filters = ",".join(f for f in (FX[params["fx"]], LOUDNORM) if f)
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        tmp.write(wav)
        tmp.flush()
        dest = out_dir / name
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", tmp.name, "-af", filters,
             "-ar", "44100", "-ac", "1", "-c:a", "libvorbis", "-q:a", "5",
             str(dest)], check=True)
    return name


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dialog", default="game/data/dialog")
    ap.add_argument("--cast", default="assets/dialog/cast.json")
    ap.add_argument("--out", default="game/audio/voice")
    ap.add_argument("--force", action="store_true", help="regenerate everything")
    args = ap.parse_args()
    url = os.environ.get("KOKORO_URL")
    if not url:
        sys.exit("error: set KOKORO_URL to the Kokoro server, e.g. in local.mk")
    cast_doc = json.loads(pathlib.Path(args.cast).read_text(encoding="utf-8"))
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    manifest = {}
    if manifest_path.exists() and not args.force:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    wanted = dict(jobs_for(pathlib.Path(args.dialog), cast_doc["characters"],
                           cast_doc.get("pronounce", {})))
    todo = {n: p for n, p in wanted.items()
            if manifest.get(n) != digest(p) or not (out / n).exists()}
    print(f"{len(wanted)} voiced files, {len(todo)} to generate")
    failed = 0
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = {pool.submit(render, url, out, n, p): n for n, p in todo.items()}
            for fut in concurrent.futures.as_completed(futs):
                name = futs[fut]
                try:
                    fut.result()
                except Exception as e:  # report every failure, keep the rest
                    failed += 1
                    print(f"  FAILED {name}: {e}", file=sys.stderr)
                    continue
                manifest[name] = digest(wanted[name])
                print(f"  {name}")
        for stale in sorted(set(manifest) - set(wanted)):
            (out / stale).unlink(missing_ok=True)
            (out / (stale + ".import")).unlink(missing_ok=True)
            del manifest[stale]
            print(f"  removed {stale}")
    finally:
        manifest_path.write_text(
            json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if failed:
        sys.exit(f"error: {failed} lines failed")


if __name__ == "__main__":
    main()
