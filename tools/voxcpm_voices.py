#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Render the game's voice lines with VoxCPM2 on CPU, one consistent voice
per character. These are the game's voices (`make voice` runs this).

    cache/voxcpm-venv/bin/python tools/voxcpm_voices.py refs [CHAR...]
    cache/voxcpm-venv/bin/python tools/voxcpm_voices.py render [--workers N] [CHAR...]

Run tools/fetch_voxcpm.sh first. Consistency comes from cloning, not
from the description: `refs` designs one reference clip per character
from its cast.json voice_design, or else its voice_description (a
character whose effect chain does the processing, like the copy, gets a
plain voice_design so it is not distorted twice), reading a neutral
calibration passage (best of three seeds, chosen by how exactly Whisper
hears the passage, since cloning needs the reference's transcript), and
saves it as assets/voices/CHAR.wav with CHAR.json. `render` then clones
that reference for every line, so every quote comes from the same voice.
Each sentence is rendered alone and joined with a pause, since VoxCPM
runs sentences together. The cast's effect chains (FX: the speaker
panel, the copy's synthetic filter) and loudness normalization are
applied after. Output goes to game/audio/voice/ID.ogg (and ID.PRONOUN.ogg for
pronoun variants), with a manifest of what each file was rendered from:
lines already rendered from the same reference and text are skipped,
lines no longer in the dialog are removed, and a speaker with no
reference yet gets one designed first.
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
os.environ.setdefault("HF_HOME", str(ROOT / "cache" / "hf"))
DIALOG = ROOT / "game" / "data" / "dialog"
REFS = ROOT / "assets" / "voices"
OUT = ROOT / "game" / "audio" / "voice"
CALIB = ("The weather has been strange this week. I keep an umbrella by the door, "
         "just in case, and I check the trains before I leave.")
CFG, STEPS = 2.0, 10

# Lines with pronoun tokens get one recording per pronoun set
# (design/dialog-format.md); the game plays ID.PRONOUN.ogg.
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
TOKEN_RE = re.compile(r"\{([A-Za-z_]+)\}")

# Post-processing per cast "fx" setting, as ffmpeg filter chains. They
# work at 24 kHz: the copy's pitch shift (asetrate) is rate-specific.
FX = {
    "none": "",
    # SUNNY and the Director: a small speaker in a panel.
    "panel": "aresample=24000,highpass=f=280,lowpass=f=7000,"
             "aecho=0.8:0.6:9|17:0.18|0.10,acompressor=threshold=0.1:ratio=3",
    # The copy: audible but not human. Pitched down a little, flanged into
    # a metallic double, a short slapback echo, light bit crushing, and a
    # fast flutter like a bad signal.
    "copy": "aresample=24000,asetrate=24000*0.93,aresample=24000,atempo=1/0.93,"
            "flanger=delay=3:depth=4:regen=40:width=60:speed=0.6,"
            "aecho=0.75:0.6:28|61:0.32|0.16,"
            "acrusher=bits=9:mix=0.22:mode=log,"
            "tremolo=f=11:d=0.22,"
            "highpass=f=160,acompressor=threshold=0.1:ratio=4",
}
LOUDNORM = "loudnorm=I=-18:TP=-2:LRA=9"


def expand(text, pron):
    """Replace pronoun tokens for one pronoun set."""
    table = PRONOUNS[pron]

    def sub(m):
        tok = m.group(1)
        word = table.get(tok.lower())
        if word is None:
            raise ValueError(f"unknown token {tok}")
        return word[:1].upper() + word[1:] if tok[0].isupper() else word
    return TOKEN_RE.sub(sub, text)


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
                variants = PRONOUNS if TOKEN_RE.search(text) else [None]
                for pron in variants:
                    said = expand(text, pron) if pron else text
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


def synth(seed, **kw):
    import torch
    torch.manual_seed(seed)
    return tts().generate(cfg_value=CFG, inference_timesteps=STEPS, **kw)


def generate(path, seed, **kw):
    import soundfile as sf
    sf.write(path, synth(seed, **kw), tts().tts_model.sample_rate)


def design_text(who):
    """What the model is asked to sound like. A cast entry whose effect
    chain does the processing (the copy) gives a plain voice_design, so
    the model does not bake in a second layer of distortion."""
    return who.get("voice_design") or who["voice_description"]


# Sentence breaks: VoxCPM runs sentences together with almost no pause
# (median 0.14 s), so each sentence is rendered alone and they are joined
# with a pause. Titles like "Mr." do not end a sentence, and fragments of
# under three words stay with their neighbor (one-word renders wander).
BREAK = re.compile(r"(?:(?<=[.!?…])|(?<=[.!?…][\"']))"
                   r"(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bDr\.)(?<!\bNo\.)"
                   r"\s+(?=[\"'(A-Z0-9])")
PAUSE = 0.38
RENDER_VERSION = 2


def sentences(text):
    parts = []
    for m in BREAK.split(text):
        m = m.strip()
        if parts and (len(m.split()) < 3 or len(parts[-1].split()) < 3):
            parts[-1] += " " + m
        elif m:
            parts.append(m)
    return parts


def trim(wav, sr, floor_db=-40, pad=0.04):
    """Cut leading and trailing silence, keeping a short pad."""
    import numpy as np
    frame = sr // 100
    n = len(wav) // frame
    if n == 0:
        return wav
    rms = np.sqrt(np.mean(wav[:n * frame].reshape(n, frame) ** 2, axis=1)) + 1e-9
    loud = np.nonzero(20 * np.log10(rms / rms.max()) > floor_db)[0]
    if len(loud) == 0:
        return wav
    p = int(pad * sr)
    return wav[max(0, loud[0] * frame - p):min(len(wav), (loud[-1] + 1) * frame + p)]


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
            generate(path, seed, text=f"({design_text(who)}){CALIB}")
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
            "description": design_text(who), "cfg": CFG, "steps": STEPS,
        }, indent=1) + "\n")
        print(f"{cid}: reference seed {best[1]}", flush=True)


# ------------------------------------------------------------------ render

def digest(speaker, text):
    ref = (REFS / f"{speaker}.wav").read_bytes()
    fx = cast()[speaker].get("fx", "none")
    key = json.dumps([hashlib.sha256(ref).hexdigest(), text, fx, CFG, STEPS,
                      FX.get(fx, ""), LOUDNORM, RENDER_VERSION, PAUSE])
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def render_one(job):
    name, speaker, text = job
    import numpy as np
    import soundfile as sf
    import torch
    torch.set_num_threads(int(os.environ.get("VOXCPM_THREADS", "16")))
    ref = REFS / f"{speaker}.wav"
    fx = cast()[speaker].get("fx", "none")
    sr = tts().tts_model.sample_rate
    pieces = []
    for i, sentence in enumerate(sentences(text)):
        if pieces:
            pieces.append(np.zeros(int(PAUSE * sr), np.float32))
        pieces.append(trim(synth(1 + i, text=sentence, prompt_wav_path=str(ref),
                                 prompt_text=CALIB, reference_wav_path=str(ref)), sr))
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        sf.write(tmp.name, np.concatenate(pieces), sr)
        filters = ",".join(f for f in (FX.get(fx, ""), LOUDNORM) if f)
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
        # A new speaker: design its voice once, then every line clones it.
        print(f"designing reference voices for {missing}", flush=True)
        make_refs(set(missing))
    if not only:
        # Lines cut or rewritten since the last render.
        wanted = {j[0] for j in jobs(only)}
        for stale in sorted(set(manifest) - wanted):
            (OUT / stale).unlink(missing_ok=True)
            (OUT / (stale + ".import")).unlink(missing_ok=True)
            del manifest[stale]
            print(f"removed {stale}", flush=True)
        manifest_path.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    todo = [j for j in jobs(only)
            if manifest.get(j[0]) != digest(j[1], j[2]) or not (OUT / j[0]).exists()]
    print(f"{len(todo)} lines to render with {workers} workers", flush=True)
    if not todo:
        return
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
