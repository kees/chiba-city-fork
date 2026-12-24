#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Voice the game's dialog with VoxCPM2 through the voice server
($VOXCPM_URL, set in local.mk), one consistent voice per character.

    tools/voxcpm_voices.py refs [--redo] [CHAR...]     design voices on the server
    tools/voxcpm_voices.py render [--jobs=N] [CHAR...]
    tools/voxcpm_voices.py vcref [CHAR...]             voice conversion references

`vcref` writes assets/voices/vc/CHAR.wav, each character reading the same
phonetically complete passage, as the target voices for converting a
performed take (Seed-VC); see make_vc_refs.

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
sentences. Pacing mostly comes from the kept clip, but VoxCPM2 sometimes
runs a sentence straight into the next, most often after a short first
sentence, and no punctuation or tag fixes it reliably (design/voices.md).
So each take's sentence breaks are placed by forced alignment of the
line's own text (aligned_words; Whisper's transcription timestamps were
too loose, putting a pause after the "Un" of "Unofficially") and any
shorter than MIN_PAUSE is widened with silence at its quietest point
between the two words; the words themselves are untouched. Raw takes are cached in
build/voice_raw/, so changing the post-processing does not call the
server again. Edge silence is trimmed, then the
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
RENDER_VERSION = 8
RAW = ROOT / "build" / "voice_raw"
# The shortest pause allowed between sentences, in seconds. Well-paced
# takes pause 0.5 to 0.8 s; run-together ones measured 0 to 0.1 s.
MIN_PAUSE = 0.4
# Words ending in a period that do not end a sentence.
ABBREVIATIONS = {"mr.", "mrs.", "ms.", "dr.", "st.", "no.", "vs.", "etc."}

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


def timed_words(audio):
    """Whisper's words in a take (float samples at SR) with their start and
    end times in seconds, or None without Whisper."""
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
        out = _asr.transcribe(_resample16k(audio), language="en", fp16=False,
                              word_timestamps=True)
    return [(w["word"], w["start"], w["end"]) for s in out["segments"] for w in s["words"]]


ALIGN_MODEL = "facebook/wav2vec2-base-960h"   # English CTC letters, Apache-2.0
_aligner = None


def aligned_words(text, audio):
    """Forced alignment: where each word of text is spoken in a take (float
    samples at SR), as (start, end) seconds per word of text.split(), or
    None for a word with no letters to align (digits, symbols). A CTC model
    gives per-frame letter probabilities (20 ms frames), and dynamic
    programming places the line's own letters through them, which pins word
    boundaries far closer than transcription timestamps (Whisper put the
    start of "Unofficially" after its "Un")."""
    global _aligner
    with _asr_lock:
        # Imported under the lock: transformers' lazy imports are not safe
        # from two render threads at once.
        import torch
        from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
        if _aligner is None:
            torch.set_num_threads(int(os.environ.get("WHISPER_THREADS", "8")))
            cache = str(ROOT / "cache" / "hf")
            _aligner = (Wav2Vec2Processor.from_pretrained(ALIGN_MODEL, cache_dir=cache),
                        Wav2Vec2ForCTC.from_pretrained(ALIGN_MODEL, cache_dir=cache).eval())
        proc, model = _aligner
        inputs = proc(_resample16k(audio), sampling_rate=16000, return_tensors="pt")
        with torch.inference_mode():
            logits = model(inputs.input_values).logits[0]
        emission = torch.log_softmax(logits, dim=-1).numpy()
    vocab = proc.tokenizer.get_vocab()
    blank, sep = proc.tokenizer.pad_token_id, vocab["|"]
    words = text.split()
    letters = [re.sub(r"[^A-Z']", "", w.upper()) for w in words]
    targets, owner = [], []       # target ids, and the word (or None) each belongs to
    for k, chars in enumerate(letters):
        if not chars:
            continue
        if targets:
            targets.append(sep)
            owner.append(None)
        for ch in chars:
            targets.append(vocab[ch])
            owner.append(k)
    frames, n = emission.shape[0], len(targets)
    if n == 0 or frames < n:
        return [None] * len(words)
    targets = np.array(targets)
    # trellis[t, j]: best log probability of having emitted the first j
    # targets in the first t frames; each frame emits a blank or the next
    # target.
    trellis = np.full((frames + 1, n + 1), -np.inf)
    trellis[0, 0] = 0.0
    trellis[1:, 0] = np.cumsum(emission[:, blank])
    for t in range(frames):
        trellis[t + 1, 1:] = np.maximum(trellis[t, 1:] + emission[t, blank],
                                        trellis[t, :-1] + emission[t, targets])
    # Walk back to find the frame where each target was emitted.
    at = [0] * n
    j, t = n, frames
    while j > 0 and t > 0:
        stay = trellis[t - 1, j] + emission[t - 1, blank]
        move = trellis[t - 1, j - 1] + emission[t - 1, targets[j - 1]]
        if move >= stay:
            at[j - 1] = t - 1
            j -= 1
        t -= 1
    step = len(audio) / SR / frames
    spans = [None] * len(words)
    for idx, k in enumerate(owner):
        if k is None:
            continue
        start, end = at[idx] * step, (at[idx] + 1) * step
        if spans[k] is None:
            spans[k] = [start, end]
        else:
            spans[k][1] = end
    return [tuple(s) if s else None for s in spans]


def sentence_ends(text):
    """Indexes of the words in text that end a sentence, last word excluded."""
    toks = text.split()
    ends = []
    for i, t in enumerate(toks[:-1]):
        bare = t.rstrip("\"')]\u201d\u2019")
        if re.search(r"[.!?]$", bare) and bare.lower() not in ABBREVIATIONS:
            ends.append(i)
    return ends


def widen_pauses(wav, text):
    """Make every sentence break in a take at least MIN_PAUSE long, adding
    silence at the quietest point of a break that is shorter. Returns the
    new samples and the list of (index, was, added) seconds per break."""
    ends = sentence_ends(text)
    if not ends:
        return wav, []
    spans = aligned_words(text, wav)
    frame = SR // 100
    n = len(wav) // frame
    rms = np.sqrt(np.mean(wav[:n * frame].reshape(n, frame) ** 2, axis=1)) + 1e-9
    db = 20 * np.log10(rms / rms.max())
    inserts, report = [], []
    for i in ends:
        nxt = next((k for k in range(i + 1, len(spans)) if spans[k]), None)
        if spans[i] is None or nxt is None:
            continue
        # Between the end of the sentence's last word and the start of the
        # next, a frame of slack each side; never inside either word.
        end, start = spans[i][1], spans[nxt][0]
        a = max(0, int((end - 0.02) * 100))
        b = min(n, int((max(start, end) + 0.02) * 100) + 1)
        if b <= a:
            continue
        quiet = db[a:b] < -40
        run = best = 0
        best_end = a
        for k, q in enumerate(quiet):
            run = run + 1 if q else 0
            if run > best:
                best, best_end = run, a + k + 1
        was = best / 100
        if was >= MIN_PAUSE:
            report.append((i, was, 0.0))
            continue
        # Insert in the middle of the quiet run, or at the quietest frame.
        at = (best_end - best // 2) if best else a + int(np.argmin(db[a:b]))
        add = MIN_PAUSE - was
        inserts.append((at * frame, int(add * SR)))
        report.append((i, was, add))
    for pos, length in sorted(inserts, reverse=True):
        wav = np.concatenate([wav[:pos], np.zeros(length, np.float32), wav[pos:]])
    return wav, report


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
                      FX.get(fx, ""), LOUDNORM, MIN_PAUSE, RENDER_VERSION])
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def raw_take(speaker, text, seed=1):
    """The server's take of a line, cached by what the server makes it
    from (the kept voice, its seed and description, the text, the line's
    seed), so post-processing changes never call the server."""
    voice = json.loads((REFS / f"{speaker}.json").read_text())
    key = hashlib.sha256(json.dumps([speaker, voice.get("kept"), voice.get("seed"),
                                     voice.get("description"), text, seed]).encode()).hexdigest()
    path = RAW / f"{key[:24]}.wav"
    if not path.exists():
        take, _ = call("POST", "/v1/audio/speech",
                       {"voice": speaker, "input": text, "seed": seed, "response_format": "wav"})
        RAW.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(take)
        tmp.replace(path)
    return path.read_bytes()


def render_one(job):
    name, speaker, text = job
    wav = trim(decode(raw_take(speaker, text)))
    wav, report = widen_pauses(wav, text)
    widened = [f"{was:.2f}+{add:.2f}" for _, was, add in report if add > 0]
    if widened:
        print(f"{name}: widened sentence pauses {', '.join(widened)} s", flush=True)
    filters = ",".join(f for f in (FX.get(cast()[speaker].get("fx", "none"), ""), LOUDNORM) if f)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR),
                    "-ac", "1", "-i", "-", "-af", filters, "-ar", "44100", "-ac", "1",
                    "-c:a", "libvorbis", "-q:a", "5", str(OUT / name)],
                   input=wav.astype(np.float32).tobytes(), check=True)
    return name, digest(speaker, text)


# ------------------------------------------------------------------ conversion

# The reference passage for voice conversion (Seed-VC, which clones a
# voice's timbre onto a performance from 1 to 30 seconds of it), the same
# for every character, short enough that the slowest voice reads it in
# VC_MAX_SECONDS: Seed-VC uses only a reference's first 25 seconds (v1's
# inference.py and v2's vc_wrapper.py both cut it there). Every English
# consonant (three, ninth; measuring, usually; machine, fish; chair;
# jacket; measuring; yellow; quick) and vowel (coins, loud, rain, home,
# pull, view, worth, near, chair, grab, cups, started, floor, tea, ninth,
# yen), a falling statement, a rising question, an exclamation, a list
# with numbers, and a calm close.
VC_PASSAGE = [
    "I started home at midnight, in the rain.",
    "Would you believe the ninth floor machine takes coins?",
    "Quick, grab the yellow jacket and measuring tape!",
    "Four hundred yen, three cups of tea, one loud fish.",
    "Pull the chair near the window; the view is usually worth it.",
]
VC_MAX_SECONDS = 24.5
VC_REFS = REFS / "vc"
VC_GAP = 0.3            # seconds of silence between the passage's sentences
VC_MAX_WER = 0.15       # a sentence Whisper hears worse than this is retaken
VC_RATE = 44100


_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen " \
        "fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def spelled(n):
    """A whole number under ten thousand in words, as a passage says it."""
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    if n < 1000:
        return _ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + spelled(n % 100))
    return spelled(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + spelled(n % 1000))


def words_spelled(text):
    """Text with its numerals in words (Whisper writes "400" for "four
    hundred") and hyphens as spaces, for comparing transcripts."""
    text = re.sub(r"(\d),(\d{3})", r"\1\2", text).replace("-", " ")
    return re.sub(r"\d+", lambda m: spelled(int(m.group())) if int(m.group()) < 10000
                  else m.group(), text)


def make_vc_refs(only):
    """assets/voices/vc/CHAR.wav: every voiced character reading
    VC_PASSAGE in its kept voice, each sentence a separate take (retaken
    with the next seed when Whisper mishears it), joined by VC_GAP of
    silence, loudness normalized, without the cast's effect chain: a
    conversion targets the clean voice, and the effects go on after it,
    as render applies them. vc/index.json records each clip's length and
    the seeds and word errors of its sentences."""
    VC_REFS.mkdir(parents=True, exist_ok=True)
    (VC_REFS / "passage.txt").write_text("\n".join(VC_PASSAGE) + "\n")
    index_path = VC_REFS / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    for cid, who in cast().items():
        if not voiced(who) or (only and cid not in only):
            continue
        parts, notes = [], []
        for sentence in VC_PASSAGE:
            best = None
            for seed in (1, 2, 3, 4):
                wav = trim(decode(raw_take(cid, sentence, seed)))
                text = heard(wav)
                score = wer(words_spelled(sentence), words_spelled(text)) \
                    if text is not None else 0.0
                if best is None or score < best[0]:
                    best = (score, seed, wav, text)
                if score <= VC_MAX_WER:
                    break
            parts.append(best[2])
            notes.append({"seed": best[1], "word_error": round(best[0], 3)})
            if best[0] > VC_MAX_WER:
                print(f"{cid}: best take of {sentence!r} still misheard ({best[0]:.2f}):"
                      f" {best[3]!r}", flush=True)
        # A slow voice gets shorter gaps, down to a tenth of a second, to
        # keep the whole passage within what Seed-VC reads.
        speech = sum(len(p) for p in parts) / SR
        gap_s = min(VC_GAP, max(0.1, (VC_MAX_SECONDS - speech) / (len(parts) - 1)))
        gap = np.zeros(int(gap_s * SR), np.float32)
        joined = np.concatenate([x for p in parts for x in (p, gap)][:-1])
        out = VC_REFS / f"{cid}.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR),
                        "-ac", "1", "-i", "-", "-af", LOUDNORM, "-ar", str(VC_RATE), "-ac", "1",
                        "-c:a", "pcm_s16le", str(out)],
                       input=joined.tobytes(), check=True)
        index[cid] = {"seconds": round(len(joined) / SR, 2), "sentences": notes}
        long = " (Seed-VC reads only 25 s of it)" if len(joined) / SR > 25 else ""
        print(f"{cid}: {index[cid]['seconds']} s{long}", flush=True)
        index_path.write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")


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
    if not args or args[0] not in ("refs", "render", "vcref"):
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
    elif args[0] == "vcref":
        make_vc_refs(set(rest))
    else:
        render(set(rest), workers)


if __name__ == "__main__":
    main()
