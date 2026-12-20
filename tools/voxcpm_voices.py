#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Render the game's voice lines with VoxCPM2 on CPU, one consistent voice
per character.

    cache/voxcpm-venv/bin/python tools/voxcpm_voices.py refs [CHAR...]
    cache/voxcpm-venv/bin/python tools/voxcpm_voices.py render [--workers N] [CHAR...]

Run tools/fetch_voxcpm.sh first. Consistency comes from cloning, not
from the description: `refs` designs one reference clip per character
from its cast.json voice_description, reading a neutral calibration
passage (best of three seeds, chosen by how exactly Whisper hears the
passage, since cloning needs the reference's transcript), and saves it as
assets/voices/CHAR.wav with CHAR.json. `render` then clones that reference
for every line, so every quote comes from the same voice; the existing
effect chains (tools/voice.py FX: the speaker panel, the copy's synthetic
filter) and loudness normalization are applied after. Output goes to
build/voices_voxcpm/ID.ogg (and ID.PRONOUN.ogg for pronoun variants),
named like the game's own voice files. Lines already rendered from the
same reference and text are skipped.
"""

import hashlib
import json
import multiprocessing
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import voice  # noqa: E402  (pronoun expansion and effect chains)

os.environ.setdefault("HF_HOME", str(ROOT / "cache" / "hf"))
DIALOG = ROOT / "game" / "data" / "dialog"
REFS = ROOT / "assets" / "voices"
OUT = ROOT / "build" / "voices_voxcpm"
CALIB = ("The weather has been strange this week. I keep an umbrella by the door, "
         "just in case, and I check the trains before I leave.")
CFG, STEPS = 2.0, 10


def cast():
    return json.loads((DIALOG / "cast.json").read_text())["characters"]


def jobs(only):
    """(filename, speaker, text) for every voiced line and pronoun variant."""
    characters = cast()

    def walk(steps):
        for s in steps:
            if s["type"] == "line":
                yield s
            for key in ("then", "else"):
                yield from walk(s.get(key, []))
            for opt in s.get("options", []):
                yield from walk(opt["body"])
    for f in sorted(DIALOG.glob("*.json")):
        if f.name == "cast.json":
            continue
        for steps in json.loads(f.read_text())["nodes"].values():
            for line in walk(steps):
                who = characters.get(line["speaker"])
                if not who or not who.get("voice_description"):
                    continue
                if only and line["speaker"] not in only:
                    continue
                text = line["text"].replace("*", "")
                variants = voice.PRONOUNS if voice.TOKEN_RE.search(text) else [None]
                for pron in variants:
                    said = voice.expand(text, pron) if pron else text
                    name = line["id"] + (f".{pron}" if pron else "") + ".ogg"
                    yield name, line["speaker"], said


# ------------------------------------------------------------------ models

_tts = None
_asr = None


def tts():
    global _tts
    if _tts is None:
        from voxcpm import VoxCPM
        _tts = VoxCPM.from_pretrained("openbmb/VoxCPM2", load_denoiser=False, device="cpu")
    return _tts


def asr():
    global _asr
    if _asr is None:
        import whisper
        _asr = whisper.load_model("base.en", device="cpu",
                                  download_root=str(ROOT / "cache" / "whisper"))
    return _asr


def words(t):
    return re.sub(r"[^a-z0-9' ]", " ", t.lower()).split()


def wer(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / max(1, len(r))


def generate(path, seed, **kw):
    import soundfile as sf
    import torch
    torch.manual_seed(seed)
    wav = tts().generate(cfg_value=CFG, inference_timesteps=STEPS, **kw)
    sf.write(path, wav, tts().tts_model.sample_rate)


# ------------------------------------------------------------------ refs

def make_refs(only):
    import torch
    torch.set_num_threads(os.cpu_count() // 2)
    REFS.mkdir(parents=True, exist_ok=True)
    for cid, who in cast().items():
        if not who.get("voice_description") or (only and cid not in only):
            continue
        best = None
        for seed in (1, 2, 3):
            path = REFS / f"{cid}.seed{seed}.wav"
            generate(path, seed, text=f"({who['voice_description']}){CALIB}")
            heard = asr().transcribe(str(path), language="en", fp16=False)["text"].strip()
            score = wer(CALIB, heard)
            print(f"{cid} seed {seed}: word error {score:.2f}", flush=True)
            if best is None or score < best[0]:
                best = (score, seed, path)
        os.replace(best[2], REFS / f"{cid}.wav")
        for seed in (1, 2, 3):
            (REFS / f"{cid}.seed{seed}.wav").unlink(missing_ok=True)
        (REFS / f"{cid}.json").write_text(json.dumps({
            "calibration": CALIB, "seed": best[1], "word_error": round(best[0], 3),
            "description": who["voice_description"], "cfg": CFG, "steps": STEPS,
        }, indent=1) + "\n")
        print(f"{cid}: reference seed {best[1]}", flush=True)


# ------------------------------------------------------------------ render

def digest(speaker, text):
    ref = (REFS / f"{speaker}.wav").read_bytes()
    fx = cast()[speaker].get("fx", "none")
    key = json.dumps([hashlib.sha256(ref).hexdigest(), text, fx, CFG, STEPS,
                      voice.FX.get(fx, ""), voice.LOUDNORM])
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def render_one(job):
    name, speaker, text = job
    import torch
    torch.set_num_threads(int(os.environ.get("VOXCPM_THREADS", "16")))
    ref = REFS / f"{speaker}.wav"
    fx = cast()[speaker].get("fx", "none")
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        generate(tmp.name, 1, text=text, prompt_wav_path=str(ref), prompt_text=CALIB,
                 reference_wav_path=str(ref))
        filters = ",".join(f for f in (voice.FX.get(fx, ""), voice.LOUDNORM) if f)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp.name, "-af", filters,
                        "-ar", "44100", "-ac", "1", "-c:a", "libvorbis", "-q:a", "5",
                        str(OUT / name)], check=True)
    return name, digest(speaker, text)


def render(only, workers):
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    missing = sorted({j[1] for j in jobs(only)} - {p.stem for p in REFS.glob("*.wav")})
    if missing:
        sys.exit(f"no reference voice for {missing}; run: refs {' '.join(missing)}")
    todo = [j for j in jobs(only)
            if manifest.get(j[0]) != digest(j[1], j[2]) or not (OUT / j[0]).exists()]
    print(f"{len(todo)} lines to render with {workers} workers", flush=True)
    os.environ["VOXCPM_THREADS"] = str(max(1, os.cpu_count() // workers))
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(workers) as pool:
        for i, (name, dig) in enumerate(pool.imap_unordered(render_one, todo), 1):
            manifest[name] = dig
            manifest_path.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
            print(f"[{i}/{len(todo)}] {name}", flush=True)


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("refs", "render"):
        sys.exit(__doc__)
    workers = 4
    rest = []
    for a in args[1:]:
        if a.startswith("--workers="):
            workers = int(a.split("=")[1])
        else:
            rest.append(a)
    if args[0] == "refs":
        make_refs(set(rest))
    else:
        render(set(rest), workers)


if __name__ == "__main__":
    main()
