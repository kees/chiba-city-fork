#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthesize the game's music loops and sound effects.

Everything is generated from code with numpy and scipy, seeded, and
encoded to Ogg Vorbis with ffmpeg. Usage: tools/audio.py OUTPUT_DIR
(writes OUTPUT_DIR/music/*.ogg and OUTPUT_DIR/sfx/*.ogg).
"""

import pathlib
import subprocess
import sys
import tempfile
import wave

import numpy as np
from scipy import signal

SR = 44100
RNG = np.random.default_rng(2077)


# ---------------------------------------------------------------- basics

def t_of(dur):
    return np.arange(int(dur * SR)) / SR


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def saw(freq, dur, phase=0.0):
    """Band-limited sawtooth by additive synthesis (fine for short notes)."""
    t = t_of(dur)
    out = np.zeros_like(t)
    n = 1
    while n * freq < SR / 2.2 and n < 64:
        out += np.sin(2 * np.pi * n * freq * t + phase * n) / n
        n += 1
    return out * (2 / np.pi)


def square(freq, dur):
    t = t_of(dur)
    out = np.zeros_like(t)
    n = 1
    while n * freq < SR / 2.2 and n < 64:
        out += np.sin(2 * np.pi * n * freq * t) / n
        n += 2
    return out * (4 / np.pi)


def sine(freq, dur):
    return np.sin(2 * np.pi * freq * t_of(dur))


def env(n, a=0.01, d=0.1, s=0.7, r=0.2):
    """ADSR envelope over n samples; release happens at the end."""
    a_n, d_n, r_n = int(a * SR), int(d * SR), int(r * SR)
    s_n = max(n - a_n - d_n - r_n, 0)
    e = np.concatenate([
        np.linspace(0, 1, a_n, endpoint=False),
        np.linspace(1, s, d_n, endpoint=False),
        np.full(s_n, s),
        np.linspace(s, 0, r_n),
    ])
    return np.pad(e, (0, max(n - len(e), 0)))[:n]


def lowpass(x, cutoff, order=2):
    sos = signal.butter(order, min(cutoff, SR / 2.1), "low", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def highpass(x, cutoff, order=2):
    sos = signal.butter(order, cutoff, "high", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def bandpass(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], "band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def sweep_lowpass(x, start, end, block=512):
    """Lowpass whose cutoff moves exponentially from start to end."""
    out = np.zeros_like(x)
    zi = None
    blocks = max(len(x) // block, 1)
    for i in range(0, len(x), block):
        frac = min(i / block / blocks, 1.0)
        cut = start * (end / start) ** frac
        sos = signal.butter(2, min(cut, SR / 2.1), "low", fs=SR, output="sos")
        if zi is None:
            zi = signal.sosfilt_zi(sos) * 0
        out[i:i + block], zi = signal.sosfilt(sos, x[i:i + block], zi=zi)
    return out


def noise(dur):
    return RNG.standard_normal(int(dur * SR))


def place(buf, x, at, pan=0.0, gain=1.0):
    """Add mono x into stereo buf at time 'at', wrapping past the end."""
    start = int(at * SR)
    left = gain * x * np.sqrt(0.5 * (1 - pan))
    right = gain * x * np.sqrt(0.5 * (1 + pan))
    for ch, sig in ((0, left), (1, right)):
        idx = (start + np.arange(len(sig))) % buf.shape[1]
        np.add.at(buf[ch], idx, sig)


def reverb(stereo, seconds=2.5, mix=0.3, seed=1):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    decay = np.exp(-6.0 * np.arange(n) / n)
    out = np.zeros_like(stereo)
    for ch in range(2):
        ir = rng.standard_normal(n) * decay
        ir = lowpass(ir, 6000)
        ir /= np.sqrt(np.sum(ir ** 2))
        wet = signal.fftconvolve(stereo[ch], ir)
        # Wrap the tail so loops stay seamless.
        full = wet[:stereo.shape[1]].copy()
        tail = wet[stereo.shape[1]:]
        full[:len(tail)] += tail[:stereo.shape[1]]
        out[ch] = full
    return (1 - mix) * stereo + mix * out


def delay(stereo, seconds, feedback=0.4, mix=0.3, taps=6):
    out = stereo.copy()
    n = int(seconds * SR)
    for k in range(1, taps + 1):
        g = mix * feedback ** (k - 1)
        shifted = np.roll(stereo, n * k, axis=1)
        if k % 2:  # ping-pong
            shifted = shifted[::-1]
        out += g * shifted
    return out


def write_ogg(stereo, path, quality=6, loudness=-16, peak_db=-1.0):
    """Encode; loudness=None means peak-normalize only (for short sounds)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if stereo.ndim == 1:
        stereo = np.stack([stereo, stereo])
    peak = np.max(np.abs(stereo)) or 1.0
    pcm = (stereo / peak * 10 ** (peak_db / 20) * 32767).astype(np.int16).T
    filters = f"loudnorm=I={loudness}:TP=-1.5:LRA=11" if loudness else "anull"
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        with wave.open(tmp.name, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", tmp.name,
             "-af", filters,
             "-ar", str(SR), "-c:a", "libvorbis", "-q:a", str(quality), str(path)],
            check=True)


# ---------------------------------------------------------------- instruments

def pad_note(midi, dur, bright=1800):
    x = sum(saw(hz(midi) * d, dur, RNG.uniform(0, 6)) for d in (0.995, 1.0, 1.006))
    x = lowpass(x, bright)
    return x * env(len(x), a=1.2, d=0.5, s=0.8, r=1.5) * 0.18


def pluck(midi, dur=0.6, bright=3500):
    x = saw(hz(midi), dur) + 0.5 * square(hz(midi) * 2, dur)
    x = sweep_lowpass(x, bright, 300)
    return x * env(len(x), a=0.002, d=0.25, s=0.0, r=0.05) * 0.25


def bass_note(midi, dur, cutoff=500):
    x = saw(hz(midi), dur) + 0.6 * sine(hz(midi) / 2, dur)
    x = lowpass(x, cutoff, order=4)
    return x * env(len(x), a=0.005, d=0.12, s=0.6, r=0.06) * 0.5


def kick():
    t = t_of(0.4)
    f = 45 + 110 * np.exp(-t * 30)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    return x * np.exp(-t * 9) * 0.9


def hat(open_=False):
    d = 0.25 if open_ else 0.05
    x = highpass(noise(d), 7000)
    return x * np.exp(-t_of(d) * (12 if open_ else 70)) * 0.18


def snare():
    d = 0.25
    x = bandpass(noise(d), 1200, 6000) * np.exp(-t_of(d) * 18) * 0.35
    return x + sine(190, d) * np.exp(-t_of(d) * 25) * 0.3


# ---------------------------------------------------------------- music

def street_night():
    """Slow noir pad with a sparse plucked line and city hiss."""
    bpm = 72
    beat = 60 / bpm
    chords = [  # bass, pad voicing
        (45, [60, 64, 67, 71]),   # Am9
        (41, [57, 60, 64, 67]),   # Fmaj7
        (38, [53, 57, 60, 64]),   # Dm9
        (40, [56, 59, 62, 65]),   # E7(b9)
    ]
    bars_per_chord = 2
    total = len(chords) * bars_per_chord * 4 * beat * 2
    buf = np.zeros((2, int(total * SR)))
    t = 0.0
    for rep in range(2):
        for bass, pad in chords:
            dur = bars_per_chord * 4 * beat
            for i, m in enumerate(pad):
                place(buf, pad_note(m, dur + 1.5), t, pan=-0.5 + i / 3)
            place(buf, bass_note(bass, dur * 0.95, 300) * 0.8, t)
            # Sparse plucks on chord tones, a little busier the second time.
            steps = int(dur / (beat / 2))
            for s in range(steps):
                if RNG.random() < (0.22 if rep == 0 else 0.35):
                    note = int(RNG.choice(pad)) + 12 * int(RNG.integers(0, 2))
                    place(buf, pluck(note), t + s * beat / 2,
                          pan=RNG.uniform(-0.6, 0.6), gain=0.8)
            t += dur
    buf = delay(buf, beat * 0.75, feedback=0.45, mix=0.25)
    buf = reverb(buf, seconds=3.5, mix=0.35)
    hiss = lowpass(noise(total), 2500) * 0.012
    crackle = (RNG.random(len(hiss)) > 0.99997) * RNG.uniform(-0.25, 0.25, len(hiss))
    crackle = lowpass(crackle, 3000)
    buf += np.stack([hiss + crackle, np.roll(hiss, 999) + crackle])
    return buf


def cyberspace():
    """Driving arpeggio, four-on-the-floor, cold bright pad."""
    bpm = 112
    beat = 60 / bpm
    prog = [(40, [64, 67, 71]), (36, [64, 67, 71, 72]),
            (33, [60, 64, 69]), (35, [63, 66, 71])]   # Em, Cmaj7, Am, B
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    arp_pattern = [0, 12, 7, 12, 0, 12, 10, 7]
    for bar in range(bars):
        root, pad = prog[(bar // 2) % len(prog)]
        t0 = bar * 4 * beat
        if bar % 2 == 0:
            for i, m in enumerate(pad):
                place(buf, pad_note(m + 12, 8 * beat + 1, bright=3200) * 0.6, t0,
                      pan=-0.6 + 1.2 * i / max(len(pad) - 1, 1))
        for s in range(16):
            m = root + 12 + arp_pattern[s % 8]
            cut = 400 + 1600 * (0.5 + 0.5 * np.sin(2 * np.pi * (bar * 16 + s) / 64))
            place(buf, bass_note(m, beat / 4 * 0.9, cut) * 0.7, t0 + s * beat / 4)
        for b in range(4):
            if bar >= 2:
                place(buf, kick(), t0 + b * beat)
            place(buf, hat(), t0 + b * beat + beat / 2, pan=0.3)
            if bar >= 4 and b % 2 == 1:
                place(buf, snare(), t0 + b * beat, gain=0.8)
        if bar >= 8:
            for s in range(0, 16, 3):
                place(buf, pluck(pad[s % len(pad)] + 24, 0.3, 6000) * 0.5,
                      t0 + s * beat / 4, pan=RNG.uniform(-0.8, 0.8))
    buf = delay(buf, beat * 0.75, feedback=0.35, mix=0.18)
    return reverb(buf, seconds=2.0, mix=0.22, seed=3)


def epiano(midi, dur, vel=1.0):
    """Two-operator FM electric piano: bright attack, mellow decay."""
    t = t_of(dur)
    f = hz(midi)
    index = 1.8 * np.exp(-t * 6) + 0.3
    mod = np.sin(2 * np.pi * f * 1.0 * t) * index
    x = np.sin(2 * np.pi * f * t + mod) + 0.25 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 3)
    return x * np.exp(-t * 1.6) * env(len(t), 0.004, 0.1, 1.0, 0.15) * 0.16 * vel


def upright(midi, dur):
    t = t_of(dur)
    f = hz(midi)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    thump = lowpass(noise(dur), 300) * np.exp(-t * 40) * 0.3
    return (x * np.exp(-t * 3.5) + thump) * env(len(t), 0.005, 0.05, 1.0, 0.08) * 0.45


def brush(dur=0.35):
    t = t_of(dur)
    return bandpass(noise(dur), 2000, 7000) * np.sin(np.pi * np.clip(t / dur, 0, 1)) * 0.035


def faraday_lounge():
    """Slow jazz in a copper room: ii-V-I-VI on electric piano, walking
    upright bass, brushes, and a little room hiss."""
    bpm = 68
    beat = 60 / bpm
    swing = beat * 0.16
    prog = [  # root, voicing (rootless), walking line
        (38, [53, 57, 60, 64], [38, 41, 45, 44]),   # Dm9
        (43, [53, 57, 59, 64], [43, 47, 50, 49]),   # G13
        (36, [52, 55, 59, 62], [36, 40, 43, 45]),   # Cmaj9
        (45, [55, 58, 61, 64], [45, 44, 43, 40]),   # A7(b9)
    ]
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    for bar in range(bars):
        root, voicing, walk = prog[bar % 4]
        t0 = bar * 4 * beat
        # Comping: chord on beat 1, a pushed stab on the and-of-2.
        for i, m in enumerate(voicing):
            place(buf, epiano(m, 3.0 * beat, 0.9), t0 + i * 0.012, pan=-0.3 + 0.2 * i)
        if bar % 2 == 1:
            for m in voicing[1:]:
                place(buf, epiano(m + 12 * (m < 57), 1.0 * beat, 0.5),
                      t0 + 1.5 * beat + swing, pan=0.25)
        # A sparse right-hand melody note now and then.
        if RNG.random() < 0.6:
            m = int(RNG.choice(voicing)) + 12
            place(buf, epiano(m, 1.5 * beat, 0.7),
                  t0 + int(RNG.integers(2, 4)) * beat + swing, pan=0.4)
        for b in range(4):
            place(buf, upright(walk[b], beat * 0.95), t0 + b * beat, pan=-0.1)
            if b % 2 == 1:
                place(buf, brush(0.45), t0 + b * beat, pan=0.35)
            place(buf, brush(0.12) * 0.5, t0 + b * beat + beat / 2 + swing, pan=0.5)
    buf = reverb(buf, seconds=1.8, mix=0.25, seed=5)
    hiss = lowpass(noise(total), 3000) * 0.006
    buf += np.stack([hiss, np.roll(hiss, 777)])
    return buf


# ---------------------------------------------------------------- effects

def fade_out(x, frac=0.15):
    n = int(len(x) * frac)
    x = x.copy()
    x[-n:] *= np.linspace(1, 0, n)
    return x


def sfx_all():
    out = {}
    out["hover"] = sine(2400, 0.03) * np.exp(-t_of(0.03) * 120) * 0.25
    t = t_of(0.08)
    out["click"] = (square(1200, 0.08) * 0.3 + sine(600, 0.08)) * np.exp(-t * 50) * 0.4
    # Jack in: rising filtered noise and saw, then a digital stutter.
    d = 1.6
    t = t_of(d)
    rise = sweep_lowpass(noise(d) * 0.5 + saw(55, d) * 0.6, 150, 9000)
    rise *= np.clip(t / d, 0, 1) ** 2
    stutter = np.zeros_like(t)
    for k in range(10):
        s = int((1.0 + k * 0.05) * SR)
        stutter[s:s + int(0.02 * SR)] += sine(800 + 200 * k, 0.02) * 0.4
    out["jack_in"] = fade_out(rise + stutter)
    out["jack_out"] = fade_out(sweep_lowpass(noise(1.0) * 0.6 + saw(80, 1.0), 8000, 100))
    t = t_of(0.5)
    chirp = signal.chirp(t, 600, 0.5, 3200) * 0.4
    out["probe"] = chirp * np.exp(-t * 4) + delay(np.stack([chirp, chirp]) * 0.3,
                                                  0.09)[0] * 0.5
    d = 0.6
    t = t_of(d)
    wobble = np.cumsum(70 + 20 * np.sin(2 * np.pi * 30 * t)) / SR
    buzz = np.tanh(4 * np.sin(2 * np.pi * wobble)) * 0.4
    out["drill"] = fade_out(lowpass(buzz + noise(d) * 0.2, 3000)) * env(len(t), 0.01, 0.1, 0.8, 0.2)
    t = t_of(0.25)
    out["spike"] = (sine(1800, 0.25) * np.exp(-t * 25)
                    + highpass(noise(0.25), 3000) * np.exp(-t * 40) * 0.5) * 0.6
    t = t_of(0.8)
    shimmer = sum(sine(f, 0.8) for f in (880, 1320, 1760, 2640)) / 4
    out["mirror"] = shimmer * env(len(t), 0.05, 0.2, 0.5, 0.5) * 0.5
    t = t_of(0.7)
    out["patch"] = sum(sine(hz(m), 0.7) * np.exp(-t * 4) * (t > i * 0.1)
                       for i, m in enumerate((72, 76, 79))) * 0.4
    out["ghost"] = fade_out(bandpass(noise(0.7), 300, 2500)
                            * np.sin(np.pi * t_of(0.7) / 0.7) * 0.5)
    d = 0.5
    t = t_of(d)
    hit = np.tanh(6 * (saw(60, d) + noise(d) * 0.6)) * np.exp(-t * 7)
    out["ice_hit"] = lowpass(hit, 2500) * 0.7
    d = 0.6
    t = t_of(d)
    crunch = highpass(noise(d), 2500) * np.exp(-t * 10)
    tinkles = sum(sine(RNG.uniform(3000, 7000), d) * np.exp(-t * RNG.uniform(8, 20))
                  * (t > RNG.uniform(0, 0.2)) for _ in range(12)) / 6
    out["shell_break"] = (crunch * 0.6 + tinkles * 0.5)
    d = 2.0
    t = t_of(d)
    freq = 220 * np.exp(-t * 1.8)               # falling pitch
    phase = np.cumsum(freq) / SR
    falling_saw = 2 * (phase % 1.0) - 1          # naive; the lowpass tames it
    out["ice_die"] = fade_out(sweep_lowpass(np.tanh(3 * falling_saw + noise(d)),
                                            6000, 80) * np.exp(-t * 1.5)) * 0.7
    t = t_of(0.6)
    out["trace_warn"] = square(880, 0.6) * ((t % 0.2) < 0.1) * 0.25
    win = sum(pad_note(m, 2.0, 4000) for m in (64, 68, 71, 76)) * 2.5
    sting = pluck(88, 1.0, 8000)
    win[:len(sting)] += sting
    out["win"] = win
    out["lose"] = lowpass(saw(41, 1.5) + saw(41.5, 1.5), 400) * np.exp(-t_of(1.5) * 2) * 0.7
    return out


# Relative loudness of each effect, in dB below full scale.
SFX_LEVEL = {"hover": -18, "click": -10, "trace_warn": -10}


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    root = pathlib.Path(sys.argv[1])
    only = sys.argv[2] if len(sys.argv) == 3 else None
    for name, fn in (("street_night", street_night), ("cyberspace", cyberspace),
                     ("faraday_lounge", faraday_lounge)):
        if only in (None, "music"):
            write_ogg(fn(), root / "music" / f"{name}.ogg")
            print(f"music/{name}.ogg")
    for name, x in (sfx_all().items() if only in (None, "sfx") else ()):
        x = np.asarray(x, dtype=np.float64)
        write_ogg(np.stack([x, x]), root / "sfx" / f"{name}.ogg", loudness=None,
                  peak_db=SFX_LEVEL.get(name, -4))
        print(f"sfx/{name}.ogg")


if __name__ == "__main__":
    main()
