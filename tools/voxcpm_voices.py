#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Voice the game's dialog with VoxCPM2 through the voice server
($VOXCPM_URL, set in local.mk), one consistent voice per character.

    tools/voxcpm_voices.py refs [--redo] [CHAR...]     design voices on the server
    tools/voxcpm_voices.py render [--jobs=N] [CHAR...]

The server clones every line from a character's kept clip and its
transcript, which is what keeps a voice consistent from quote to quote:
lines cloned from one reference scored 0.82 speaker similarity to each
other, against 0.29 when each line was designed from the description.

`refs` creates each character from its cast.json voice_design, or else
its voice_description, reading a neutral calibration passage. It
auditions three seeds and keeps the take Whisper hears most exactly
(cloning leans on the transcript, so the clip must say exactly that);
without Whisper (tools/fetch_whisper.sh) it keeps the first take. The
kept clip and the server's settings, seed included, are saved as
assets/voices/CHAR.wav and CHAR.json: commit them. Characters already
kept on the server are left alone unless --redo.

`render` voices every line in one take, so its cadence carries across
sentences. Pacing, sentence pauses included, comes from the kept clip
(a test on one voice: references pausing 0.62 s and 1.07 s between
sentences gave lines pausing 0.51 s and 0.77 s), so it is part of the
voice and nothing is spliced in. Edge silence is trimmed, then the
cast's effect chain (FX) and loudness normalization are applied, into
game/audio/voice/ID.ogg (ID.PRONOUN.ogg for pronoun variants). A
manifest records what each file was made from: unchanged lines are
skipped, lines cut from the dialog are removed, and a speaker with no
voice yet gets one designed first. Takes use fixed seeds, so a render
repeats.
"""

import concurrent.futures
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIALOG = ROOT / "game" / "data" / "dialog"
REFS = ROOT / "assets" / "voices"
OUT = ROOT / "game" / "audio" / "voice"
CALIB = ("The weather has been strange this week. I keep an umbrella by the door, "
         "just in case, and I check the trains before I leave.")
SR = 48000
RENDER_VERSION = 5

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


# ------------------------------------------------------------------ server

def server():
    url = os.environ.get("VOXCPM_URL")
    if not url:
        sys.exit("set VOXCPM_URL to the VoxCPM2 voice server, in local.mk")
    return url.rstrip("/")


def call(method, path, body=None, timeout=900):
    """One request to the voice server: (body bytes, headers)."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(server() + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(), r.headers
    except urllib.error.HTTPError as e:
        sys.exit(f"voice server: {method} {path}: {e.code} {e.read().decode(errors='replace')}")


def decode(wav_bytes):
    """Audio bytes from the server as mono float32 at SR."""
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        tmp.write(wav_bytes)
        tmp.flush()
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", tmp.name, "-f", "f32le",
                              "-ac", "1", "-ar", str(SR), "-"],
                             capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


# ------------------------------------------------------------------ data

def cast():
    return json.loads((DIALOG / "cast.json").read_text())["characters"]


def voiced(who):
    return bool(who.get("voice_description"))


def design_text(who):
    """What the voice is designed from. A cast entry whose effect chain
    does the processing (the copy) gives a plain voice_design, so the
    voice is not processed twice."""
    return who.get("voice_design") or who["voice_description"]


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
                if not who or not voiced(who) or (only and line["speaker"] not in only):
                    continue
                text = line["text"].replace("*", "")
                for pron in (PRONOUNS if TOKEN_RE.search(text) else [None]):
                    said = expand(text, pron) if pron else text
                    name = line["id"] + (f".{pron}" if pron else "") + ".ogg"
                    yield name, line["speaker"], said


def trim(wav, floor_db=-40, pad=0.04):
    """Cut leading and trailing silence, keeping a short pad."""
    frame = SR // 100
    n = len(wav) // frame
    if n == 0:
        return wav
    rms = np.sqrt(np.mean(wav[:n * frame].reshape(n, frame) ** 2, axis=1)) + 1e-9
    loud = np.nonzero(20 * np.log10(rms / rms.max()) > floor_db)[0]
    if len(loud) == 0:
        return wav
    p = int(pad * SR)
    return wav[max(0, loud[0] * frame - p):min(len(wav), (loud[-1] + 1) * frame + p)]


# ------------------------------------------------------------------ voices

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


_asr = None
_asr_lock = threading.Lock()


def heard(audio):
    """What Whisper hears in a take (WAV bytes, or float samples at SR),
    or None without Whisper. Whisper runs on a few threads, since a
    CPU-starved PyTorch slows to a crawl."""
    global _asr
    try:
        import torch
        import whisper
    except ImportError:
        return None
    with _asr_lock:
        if _asr is None:
            torch.set_num_threads(int(os.environ.get("WHISPER_THREADS", "8")))
            _asr = whisper.load_model("base.en", device="cpu",
                                      download_root=str(ROOT / "cache" / "whisper"))
        if isinstance(audio, bytes):
            audio = decode(audio)
        out = _asr.transcribe(_resample16k(audio), language="en", fp16=False)
    return out["text"].strip()


def _resample16k(audio):
    """Whisper wants 16 kHz float32."""
    idx = np.arange(0, len(audio), SR / 16000)
    return np.interp(idx, np.arange(len(audio)), audio).astype(np.float32)


def make_refs(only, redo=False):
    REFS.mkdir(parents=True, exist_ok=True)
    kept = {c["name"] for c in json.loads(call("GET", "/v1/characters")[0])["characters"]}
    for cid, who in cast().items():
        if not voiced(who) or (only and cid not in only):
            continue
        if cid in kept and (REFS / f"{cid}.json").exists() and not redo:
            continue
        spec = {"name": cid, "description": design_text(who), "sample_text": CALIB}
        best = None
        for seed in (1, 2, 3):
            take, _ = call("POST", "/v1/characters", dict(spec, seed=seed))
            text = heard(take)
            score = wer(CALIB, text) if text is not None else 0.0
            print(f"{cid} seed {seed}: word error {score:.2f}", flush=True)
            if best is None or score < best[0]:
                best = (score, seed)
            if text is None:
                break                       # no Whisper: keep the first take
        if best[1] != seed:
            call("POST", "/v1/characters", dict(spec, seed=best[1]))
        call("POST", f"/v1/characters/{cid}/keep")
        info = json.loads(call("GET", f"/v1/characters/{cid}")[0])
        (REFS / f"{cid}.wav").write_bytes(call("GET", f"/v1/characters/{cid}/sample.wav")[0])
        info["word_error"] = round(best[0], 3)
        info.pop("candidate", None)
        (REFS / f"{cid}.json").write_text(json.dumps(info, indent=1) + "\n")
        print(f"{cid}: kept seed {best[1]}", flush=True)


# ------------------------------------------------------------------ lines

def digest(speaker, text):
    voice = json.loads((REFS / f"{speaker}.json").read_text())
    fx = cast()[speaker].get("fx", "none")
    key = json.dumps([voice.get("kept"), voice.get("seed"), voice.get("description"), text,
                      FX.get(fx, ""), LOUDNORM, RENDER_VERSION])
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def render_one(job):
    name, speaker, text = job
    take, _ = call("POST", "/v1/audio/speech",
                   {"voice": speaker, "input": text, "seed": 1, "response_format": "wav"})
    wav = trim(decode(take))
    filters = ",".join(f for f in (FX.get(cast()[speaker].get("fx", "none"), ""), LOUDNORM) if f)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR),
                    "-ac", "1", "-i", "-", "-af", filters, "-ar", "44100", "-ac", "1",
                    "-c:a", "libvorbis", "-q:a", "5", str(OUT / name)],
                   input=wav.astype(np.float32).tobytes(), check=True)
    return name, digest(speaker, text)


def render(only, workers):
    OUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    all_jobs = list(jobs(only))
    missing = sorted({j[1] for j in all_jobs} - {p.stem for p in REFS.glob("*.json")})
    if missing:
        print(f"designing voices for {missing}", flush=True)
        make_refs(set(missing))
    if not only:
        wanted = {j[0] for j in all_jobs}
        for stale in sorted(set(manifest) - wanted):
            (OUT / stale).unlink(missing_ok=True)
            (OUT / (stale + ".import")).unlink(missing_ok=True)
            del manifest[stale]
            print(f"removed {stale}", flush=True)
    todo = [j for j in all_jobs
            if manifest.get(j[0]) != digest(j[1], j[2]) or not (OUT / j[0]).exists()]
    print(f"{len(todo)} lines to render, {workers} at a time", flush=True)
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for i, (name, dig) in enumerate(pool.map(render_one, todo), 1):
            manifest[name] = dig
            manifest_path.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
            print(f"[{i}/{len(todo)}] {name}", flush=True)
    manifest_path.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("refs", "render"):
        sys.exit(__doc__)
    workers, redo, rest = 2, False, []
    for a in args[1:]:
        if a.startswith("--jobs="):
            workers = int(a.split("=")[1])
        elif a == "--redo":
            redo = True
        else:
            rest.append(a)
    if args[0] == "refs":
        make_refs(set(rest), redo)
    else:
        render(set(rest), workers)


if __name__ == "__main__":
    main()
