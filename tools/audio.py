#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Synthesize the game's music loops and sound effects.

Everything is generated from code with numpy and scipy, seeded, and
encoded to Ogg Vorbis with ffmpeg. Usage: tools/audio.py OUTPUT_DIR [WHAT]
(writes OUTPUT_DIR/music/*.ogg and OUTPUT_DIR/sfx/*.ogg; WHAT is music,
sfx, or one location loop's name).
"""

import pathlib
import subprocess
import sys
import tempfile
import wave
import zlib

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


# ---------------------------------------------------------------- more instruments

def melody(buf, notes, t0, beat, inst, pan=0.0, gain=1.0, shift=0):
    """Place (midi, beats) pairs one after another; None is a rest."""
    t = t0
    for m, b in notes:
        if m is not None:
            place(buf, inst(m + shift, b * beat), t, pan=pan, gain=gain)
        t += b * beat
    return t


def place_stereo(buf, st, at, gain=1.0):
    """Add a stereo sound into buf at time 'at', wrapping past the end."""
    idx = (int(at * SR) + np.arange(st.shape[1])) % buf.shape[1]
    for ch in range(2):
        np.add.at(buf[ch], idx, gain * st[ch])


def loopable(make, total, fade=1.0):
    """A continuous sound of length total whose end runs into its start:
    make(seconds) renders a little extra, which is crossfaded over the head."""
    n, f = int(total * SR), int(fade * SR)
    x = make(total + fade + 0.01)
    out = x[:n].copy()
    ramp = np.linspace(0, 1, f)
    out[:f] = out[:f] * ramp + x[n:n + f] * (1 - ramp)
    return out


def drift(dur, rate=1.0, lo=0.0, hi=1.0):
    """A slowly wandering control signal between lo and hi."""
    k = max(int(dur * rate) + 2, 2)
    pts = RNG.uniform(lo, hi, k)
    return np.interp(t_of(dur), np.linspace(0, dur, k), pts)


def pink(dur):
    x = np.fft.rfft(noise(dur))
    f = np.fft.rfftfreq(int(dur * SR), 1 / SR)
    x /= np.sqrt(np.maximum(f, 20.0))
    y = np.fft.irfft(x, int(dur * SR))
    return y / (np.std(y) or 1.0)


def mains_hum(dur, level=1.0):
    """Mains hum: Chiba is on the 50 Hz grid."""
    t = t_of(dur)
    x = sum(a * np.sin(2 * np.pi * 50 * k * t) for k, a in ((1, 0.5), (2, 0.35), (3, 0.2), (4, 0.1)))
    return np.tanh(1.5 * x) * level


def bell(midi, dur, ratio=3.5, index=3.0, decay=1.2):
    """FM bell: inharmonic partials that fade to a pure tone."""
    t = t_of(dur)
    f = hz(midi)
    i = index * np.exp(-t * decay * 2) + 0.3
    x = np.sin(2 * np.pi * f * t + i * np.sin(2 * np.pi * f * ratio * t))
    return x * np.exp(-t * decay) * env(len(t), 0.002, 0.05, 1.0, 0.1) * 0.2


def marimba(midi, dur):
    t = t_of(dur)
    f = hz(midi)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 5) \
        + 0.25 * np.sin(2 * np.pi * 3.9 * f * t) * np.exp(-t * 18)
    click = highpass(noise(dur), 2000) * np.exp(-t * 300) * 0.1
    return (x + click) * env(len(t), 0.001, 0.05, 1.0, 0.03) * 0.3


def vibes(midi, dur):
    """Vibraphone: a soft bar with the motor's tremolo."""
    t = t_of(dur)
    f = hz(midi)
    x = np.sin(2 * np.pi * f * t) + 0.2 * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 8)
    x *= np.exp(-t * 1.4) * (1 + 0.25 * np.sin(2 * np.pi * 5.5 * t))
    return x * env(len(t), 0.003, 0.05, 1.0, 0.2) * 0.2


def musicbox(midi, dur):
    t = t_of(dur)
    f = hz(midi)
    x = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 6) \
        + 0.12 * np.sin(2 * np.pi * 5.9 * f * t) * np.exp(-t * 14)
    return x * np.exp(-t * 2.2) * env(len(t), 0.001, 0.05, 1.0, 0.1) * 0.2


def guitar(midi, dur, decay=0.996, bright=3500):
    """Karplus-Strong plucked string, computed one period at a time."""
    p = max(int(round(SR / hz(midi) - 0.5)), 2)
    n = int(dur * SR)
    y = np.zeros(n + p + 1)
    y[:p + 1] = lowpass(RNG.uniform(-1, 1, p + 1), bright)
    k = p + 1
    while k < len(y):
        e = min(k + p, len(y))
        y[k:e] = decay * 0.5 * (y[k - p:e - p] + y[k - p - 1:e - p - 1])
        k = e
    x = y[p + 1:p + 1 + n]
    return x * env(len(x), 0.001, 0.05, 1.0, 0.08) * 0.35


def lead(midi, dur, square_wave=True, vib=5.0, depth=0.007, bright=2200, gain=0.15):
    """A held melody voice whose vibrato grows in after the attack."""
    t = t_of(dur)
    base = hz(midi)
    f = base * (1 + depth * np.sin(2 * np.pi * vib * t) * np.clip((t - 0.2) / 0.3, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.zeros_like(t)
    k = 1
    while k * base * 1.03 < SR / 2.2 and k < 40:
        x += np.sin(k * ph) / k
        k += 2 if square_wave else 1
    x = lowpass(x, bright)
    return x * env(len(t), 0.03, 0.1, 0.8, 0.12) * gain


def horn(dur, midi=31):
    """A ship's horn: two detuned low saws and a fifth, swelling."""
    x = saw(hz(midi), dur) + saw(hz(midi) * 1.004, dur) + 0.6 * saw(hz(midi + 7), dur)
    x = lowpass(x, 600, order=4)
    return x * env(len(x), 0.35, 0.2, 0.9, 0.9) * 0.3


def swell(dur, lo, hi, gain=0.2):
    """A band of noise that rises and falls: breath, a washer's slosh."""
    t = t_of(dur)
    return bandpass(noise(dur), lo, hi) * np.sin(np.pi * t / dur) ** 2 * gain


def pass_by(dur=4.0):
    """A truck on the expressway overhead, moving across the stereo field."""
    t = t_of(dur)
    # The engine note rises a little as the truck approaches and passes.
    phase = np.cumsum(38 + 6 * t / dur) / SR
    engine = lowpass(2 * (phase % 1.0) - 1, 200)
    body = lowpass(noise(dur), 300) + 0.5 * engine
    left = body * np.exp(-((t - dur * 0.4) / (dur * 0.22)) ** 2)
    right = body * np.exp(-((t - dur * 0.6) / (dur * 0.22)) ** 2)
    return np.stack([left, right]) * 0.25


# ---------------------------------------------------------------- location music
#
# Every location has its own loop. Where music would really be playing
# there (the parlor, the karaoke bar, the call center's speakers, a radio
# on the noodle cart), the loop is that music; elsewhere it scores the
# place. All melodies are written here, for this game.

def starlight():
    """Floor nine of the capsule hotel at 3 a.m.: fluorescent buzz, a
    vending machine's hum, slow minor chords, and a few bell notes."""
    beat = 1.0
    chords = [(36, [55, 62, 63, 67]),   # Cm(add9)
              (44, [55, 60, 63, 68]),   # Abmaj7
              (41, [56, 60, 63, 67]),   # Fm9
              (43, [55, 60, 62, 65])]   # G7sus4
    total = 2 * len(chords) * 8 * beat
    buf = np.zeros((2, int(total * SR)))
    t = 0.0
    for rep in range(2):
        for bass, pad in chords:
            dur = 8 * beat
            for i, m in enumerate(pad):
                place(buf, pad_note(m, dur + 1.5, bright=1200), t, pan=-0.5 + i / 3, gain=0.6)
            place(buf, bass_note(bass, dur * 0.95, 200), t, gain=0.45)
            for s in range(8):
                if RNG.random() < (0.15 if rep == 0 else 0.25):
                    m = int(RNG.choice([72, 75, 77, 79, 82, 84]))
                    place(buf, bell(m, 3.0, decay=0.9), t + s * beat,
                          pan=RNG.uniform(-0.6, 0.6), gain=0.7)
            t += dur
    buf = delay(buf, beat * 0.75, feedback=0.4, mix=0.2)
    buf = reverb(buf, seconds=3.0, mix=0.35, seed=11)

    def tube(d):
        x = sum(a * np.sin(2 * np.pi * 100 * k * t_of(d)) for k, a in ((1, 1), (2, 0.6), (3, 0.4), (5, 0.2)))
        flicker = 1 - 0.8 * (drift(d, 3.0) > 0.93)
        return highpass(x, 150) * flicker * 0.004
    buzz = loopable(tube, total)
    fridge = loopable(lambda d: mains_hum(d, 0.012) * drift(d, 0.2, 0.4, 1.0), total)
    buf += np.stack([buzz + fridge * 0.6, buzz * 0.6 + fridge])
    return buf


def pachinko_parlor():
    """Hoshikuzu's machines: a bright square-wave jingle over a drum
    machine, played on every floor speaker, under a hail of steel balls."""
    beat = 0.4
    e = 0.5   # an eighth note, in beats
    r = None
    tune = [  # phrase A, then B; eighth notes
        74, 78, 81, 78, 83, 81, 78, r, 79, 81, 83, 86, 83, r, 81, r,
        78, 81, 85, 81, 88, 86, 85, r, 83, 85, 86, 85, 81, r, r, r,
        86, 85, 83, 81, 83, 81, 78, 76, 79, r, 83, r, 86, r, 83, r,
        81, 83, 85, 86, 88, r, 86, 85, 86, r, 74, r, 86, r, r, r]
    roots = [38, 43, 45, 47, 38, 43, 45, 38]
    voicings = {38: [62, 66, 69], 43: [59, 62, 67], 45: [61, 64, 69], 47: [59, 62, 66]}
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    for rep in range(2):
        t0 = rep * 8 * 4 * beat
        melody(buf, [(m, e) for m in tune], t0, beat,
               lambda m, d: lead(m, d, bright=3200, depth=0.003, gain=0.13), pan=0.1)
        if rep == 1:
            melody(buf, [(m, e) for m in tune], t0, beat,
                   lambda m, d: bell(m, 0.6, ratio=2.0, index=1.5, decay=4), shift=12,
                   pan=-0.3, gain=0.5)
        for bar in range(8):
            tb = t0 + bar * 4 * beat
            root = roots[bar]
            for b in range(8):
                place(buf, bass_note(root + 12 * (b % 2), beat * 0.45, 900), tb + b * beat / 2, gain=0.5)
                if b % 2:
                    for m in voicings[root]:
                        place(buf, pluck(m + 12, 0.25, 5000), tb + b * beat / 2, pan=0.4, gain=0.35)
            for b in range(4):
                place(buf, kick(), tb + b * beat, gain=0.8)
                place(buf, hat(), tb + b * beat + beat / 2, pan=0.3)
                if b % 2:
                    place(buf, snare(), tb + b * beat, gain=0.6)
    # The balls: thousands of tiny steel clicks, never quite stopping.
    for _ in range(int(total * 45)):
        f = RNG.uniform(2800, 6500)
        d = 0.02
        click = sine(f, d) * np.exp(-t_of(d) * 300) * RNG.uniform(0.01, 0.05)
        place(buf, click, RNG.uniform(0, total), pan=RNG.uniform(-1, 1))
    return reverb(buf, seconds=1.2, mix=0.15, seed=13)


def noodle_radio():
    """A transistor radio on Gonda's cart playing an old ballad (a minor
    pentatonic, heavy vibrato), under the expressway's traffic."""
    beat = 60 / 66
    r = None
    tune = [(64, 1), (69, 1), (71, 1), (72, 1),
            (71, 1.5), (69, 0.5), (69, 2),
            (72, 1), (76, 1), (77, 1), (76, 1),
            (72, 2), (71, 1), (69, 1),
            (77, 1.5), (76, 0.5), (72, 1), (71, 1),
            (71, 2), (64, 1), (65, 1),
            (64, 1), (69, 1), (72, 1), (71, 1),
            (69, 3), (r, 1)]
    chords = [[57, 60, 64], [57, 60, 64], [57, 62, 65], [57, 60, 64],
              [57, 60, 65], [56, 59, 62, 64], [57, 60, 64], [56, 59, 64]]
    roots = [45, 45, 50, 45, 41, 40, 45, 40]
    bars = 16
    total = bars * 4 * beat
    song = np.zeros((2, int(total * SR)))
    for rep in range(2):
        t0 = rep * 8 * 4 * beat
        melody(song, tune, t0, beat,
               lambda m, d: lead(m, d, square_wave=False, vib=5.5, depth=0.014, bright=1800, gain=0.12))
        for bar in range(8):
            tb = t0 + bar * 4 * beat
            ch = chords[bar]
            for s in range(8):
                place(song, guitar(ch[[0, 1, 2, 1][s % 4]] + 12 * (s == 4), beat), tb + s * beat / 2,
                      gain=0.5)
            for b in (0, 2):
                place(song, upright(roots[bar], beat * 1.8), tb + b * beat)
    song = reverb(song, seconds=1.6, mix=0.25, seed=17)
    # Through a small speaker: narrow band, a little crunch, static.
    mono = bandpass(song[0] + song[1], 350, 3200)
    mono = np.tanh(2.5 * mono / (np.max(np.abs(mono)) or 1)) * 0.5
    static = loopable(lambda d: highpass(noise(d), 2000) * 0.015 * drift(d, 2.0, 0.3, 1.0), total)
    mono = mono + static
    buf = np.stack([mono * 0.85, mono * 0.55])
    rumble = loopable(lambda d: lowpass(noise(d), 120) * 0.25, total)
    buf += np.stack([rumble, np.roll(rumble, 4321)])
    for k in range(int(total / 7)):
        place_stereo(buf, pass_by(RNG.uniform(3.5, 5.5)), k * 7 + RNG.uniform(0, 3),
                     gain=RNG.uniform(0.6, 1.0))
    return buf


def auction_lobby():
    """The Mizuchi Auction House lobby: polite bossa muzak from ceiling
    speakers, vibraphone over electric piano, and the air handling."""
    beat = 60 / 96
    r = None
    tune = [(76, 1), (72, 0.5), (69, 0.5), (72, 2),
            (74, 1), (72, 1), (69, 1.5), (65, 0.5),
            (70, 1), (74, 1), (77, 1), (74, 1),
            (76, 3), (r, 1),
            (81, 1), (79, 0.5), (77, 0.5), (76, 2),
            (77, 1), (76, 1), (74, 2),
            (70, 1), (72, 1), (74, 1), (70, 1),
            (72, 2), (67, 1), (r, 1)]
    chords = [(41, [53, 57, 60, 64]), (38, [50, 53, 57, 60]),
              (43, [55, 58, 62, 65]), (36, [52, 55, 58, 62])]
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    for rep in range(2):
        melody(buf, tune, rep * 8 * 4 * beat, beat, vibes, pan=0.2)
    for bar in range(bars):
        tb = bar * 4 * beat
        root, voicing = chords[bar % 4]
        for i, m in enumerate(voicing):
            place(buf, epiano(m, 2.5 * beat, 0.6), tb + i * 0.01, pan=-0.3)
            place(buf, epiano(m, 1.2 * beat, 0.4), tb + 2.5 * beat, pan=-0.3)
        place(buf, upright(root, beat * 1.4), tb)
        place(buf, upright(root + 7, beat * 1.4), tb + 2 * beat)
        # A 3-2 clave on the rim, in eighth notes, across each pair of bars.
        for s in ((0, 3, 6) if bar % 2 == 0 else (2, 4)):
            rim = bandpass(noise(0.03), 1500, 5000) * np.exp(-t_of(0.03) * 150) * 0.25
            place(buf, rim, tb + s * beat / 2, pan=0.35)
        for s in range(8):
            place(buf, hat() * 0.5, tb + s * beat / 2, pan=0.5)
    buf = reverb(buf, seconds=2.2, mix=0.3, seed=19)
    buf = np.stack([bandpass(ch, 150, 6000) for ch in buf])
    air = loopable(lambda d: bandpass(pink(d), 100, 1500) * 0.02, total)
    buf += np.stack([air, np.roll(air, 2222)])
    return buf


def depot_storage():
    """The repossession depot's storage floor, where debtors sleep off
    their debts: a cold drone, a ventilator breathing, glass bells."""
    total = 48.0
    buf = np.zeros((2, int(total * SR)))
    for k in range(2):
        for m, pan in ((38, -0.3), (45, 0.3), (50, 0.0)):
            place(buf, pad_note(m, total / 2 + 4, bright=380), k * total / 2, pan=pan, gain=0.9)
    for k in range(int(total / 6)):
        t0 = k * 6.0
        click = lowpass(noise(0.05), 800) * np.exp(-t_of(0.05) * 80) * 0.3
        place(buf, click, t0, pan=-0.2)
        place(buf, swell(2.6, 400, 2200, 0.12), t0 + 0.05, pan=-0.2)
        place(buf, swell(2.8, 250, 1400, 0.08), t0 + 2.9, pan=-0.1)
    steps = [74, 69, 72, 65, 74, 77, 72, 69]
    for k in range(int(total / 3)):
        place(buf, bell(steps[k % len(steps)], 4.0, ratio=2.4, index=1.2, decay=0.7),
              k * 3.0 + 1.5, pan=0.4 * (-1) ** k, gain=0.5)
    buf = reverb(buf, seconds=4.0, mix=0.45, seed=23)
    vent = loopable(lambda d: bandpass(pink(d), 60, 600) * 0.04, total)
    buf += np.stack([vent, np.roll(vent, 3333)])
    return buf


def encore_backing():
    """"Last Ferry," the song everyone at Encore sings: a karaoke backing
    track with a ferry horn, a slow guitar, strings in the chorus, and the
    guide melody. Words and tune are the game's own."""
    beat = 60 / 76
    r = None
    tune = [(64, 1), (67, 1), (71, 1.5), (69, 0.5),
            (67, 2), (64, 1), (r, 1),
            (62, 1), (67, 1), (71, 1), (74, 1),
            (72, 1.5), (71, 0.5), (69, 2),
            (71, 1), (71, 0.5), (72, 0.5), (74, 1), (71, 1),
            (72, 2), (67, 1), (64, 1),
            (69, 1), (72, 1), (71, 1), (69, 1),
            (66, 1.5), (63, 0.5), (71, 2),
            # chorus
            (74, 1.5), (74, 0.5), (76, 1), (74, 1),
            (72, 1), (71, 1), (69, 2),
            (67, 1), (71, 1), (76, 2),
            (76, 1), (74, 0.5), (72, 0.5), (67, 2),
            (71, 1), (74, 1), (79, 1.5), (76, 0.5),
            (74, 2), (72, 1), (69, 1),
            (67, 1), (69, 1), (72, 1), (71, 1),
            (71, 2), (69, 1), (66, 1)]
    em, c, g, d = [52, 55, 59, 64], [48, 52, 55, 60], [55, 59, 62, 67], [50, 54, 57, 62]
    am, b7 = [57, 60, 64, 69], [59, 63, 66, 69]
    chords = [em, c, g, d, em, c, am, b7, g, d, em, c, g, d, c, b7]
    roots = [40, 36, 43, 38, 40, 36, 45, 47, 43, 38, 40, 36, 43, 38, 36, 47]
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    place(buf, horn(3.0), 0.0, pan=-0.5, gain=0.5)
    melody(buf, tune, 0.0, beat, lambda m, dur: lead(m, dur, bright=2000, gain=0.11), pan=0.05)
    arp = [0, 1, 2, 3, 2, 1, 2, 1]
    for bar in range(bars):
        tb = bar * 4 * beat
        ch = chords[bar]
        for s in range(8):
            place(buf, guitar(ch[arp[s]], beat * 1.5, decay=0.997), tb + s * beat / 2,
                  pan=-0.35, gain=0.55)
        if bar >= 8:
            for i, m in enumerate(ch):
                place(buf, pad_note(m + 12, 4 * beat + 1.0, bright=2400), tb,
                      pan=-0.6 + 0.4 * i, gain=0.45)
        for b, gain in ((0, 0.6), (2, 0.4)):
            place(buf, bass_note(roots[bar], beat * 1.8, 350), tb + b * beat, gain=gain)
        place(buf, bass_note(roots[bar], beat * 0.4, 350), tb + 3.5 * beat, gain=0.3)
        for b in range(4):
            if b in (0,) or (b == 2 and bar % 2):
                place(buf, kick(), tb + b * beat, gain=0.55)
            if b % 2:
                place(buf, snare(), tb + b * beat, gain=0.5)
            place(buf, hat() * 0.6, tb + b * beat + beat / 2, pan=0.4)
    buf = delay(buf, beat * 0.5, feedback=0.25, mix=0.1)
    return reverb(buf, seconds=2.2, mix=0.28, seed=29)


def clinic_laundry():
    """Imai's surgery behind the laundromat: washers churning, a patient
    monitor keeping time, and a music box lullaby in a bright, odd mode."""
    beat = 0.75   # 80 bpm, in three
    tune = [(74, 1), (78, 1), (81, 1), (80, 2), (78, 1), (76, 1), (78, 1), (74, 1), (73, 3),
            (74, 1), (78, 1), (81, 1), (83, 2), (80, 1), (81, 1), (78, 1), (76, 1), (74, 3)]
    bars = 16
    total = bars * 3 * beat
    buf = np.zeros((2, int(total * SR)))
    melody(buf, tune, 0.0, beat, musicbox, shift=12, pan=0.15)
    melody(buf, tune, 8 * 3 * beat, beat, musicbox, shift=12, pan=0.15)
    for bar in range(8, 16):
        place(buf, musicbox([62, 62, 64, 61, 62, 64, 66, 62][bar - 8], 3 * beat), bar * 3 * beat,
              pan=-0.15, gain=0.6)
    for k in range(int(total / beat)):
        beep = sine(1000, 0.07) * env(int(0.07 * SR), 0.003, 0.02, 0.8, 0.02) * 0.05
        place(buf, beep, k * beat, pan=0.6)
    for k in range(int(total / (2 * beat))):
        place(buf, swell(1.3, 180, 1100, 0.1), k * 2 * beat, pan=-0.5 + 0.3 * (k % 2))
    for _ in range(4):
        d = 0.12
        f = 1500 * np.exp(-t_of(d) * 8)
        drop = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t_of(d) * 30) * 0.05
        place(buf, drop, RNG.uniform(0, total), pan=RNG.uniform(-0.5, 0.5))
    buf = reverb(buf, seconds=1.4, mix=0.25, seed=31)
    drum = loopable(lambda d: lowpass(noise(d), 160) * 0.12
                    * (0.6 + 0.4 * np.sin(2 * np.pi * t_of(d) / (2 * beat))), total)
    buf += np.stack([drum, drum * 0.7])
    return buf


def hold_music():
    """Kanshin Customer Care's floor speakers: hold music, relentlessly
    cheerful, on marimba, with SUNNY's three-note chime at the top."""
    beat = 60 / 112
    e = 0.5
    r = None
    tune = [72, 76, 79, 76, 84, r, 79, r, 74, 79, 83, 79, 86, r, 83, r,
            76, 72, 69, 72, 76, 79, 81, r, 77, 76, 74, 72, 69, r, r, r,
            79, r, 79, 81, 79, 76, 72, r, 74, r, 74, 76, 79, r, 83, r,
            81, 79, 76, 72, 74, 76, 77, r, 76, 74, 72, r, 72, r, r, r]
    roots = [36, 43, 45, 41, 36, 43, 45, 41]
    voicings = {36: [60, 64, 67], 43: [59, 62, 67], 45: [60, 64, 69], 41: [60, 65, 69]}
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    for i, m in enumerate((84, 88, 91)):
        place(buf, bell(m, 1.5, ratio=2.0, index=1.2, decay=2.0), i * 0.18, pan=0.2, gain=0.8)
    for rep in range(2):
        t0 = rep * 8 * 4 * beat
        melody(buf, [(m, e) for m in tune], t0, beat, marimba, pan=0.15)
        if rep == 1:
            melody(buf, [(m, e) for m in tune], t0, beat,
                   lambda m, d: bell(m, 0.5, ratio=2.0, index=1.0, decay=5), shift=12,
                   pan=-0.25, gain=0.35)
        for bar in range(8):
            tb = t0 + bar * 4 * beat
            root = roots[bar]
            for b in range(4):
                place(buf, bass_note(root + 12 * (b % 2), beat * 0.8, 700), tb + b * beat, gain=0.45)
                for m in voicings[root]:
                    place(buf, pluck(m + 12, 0.2, 4000), tb + b * beat + beat / 2, pan=-0.3, gain=0.3)
                if b % 2 == 0:
                    place(buf, kick(), tb + b * beat, gain=0.5)
                else:
                    place(buf, snare() * 0.8, tb + b * beat, pan=0.1, gain=0.45)
            for s in range(16):
                place(buf, hat() * 0.35, tb + s * beat / 4, pan=0.45)
    return reverb(buf, seconds=1.0, mix=0.14, seed=37)


def datacenter_hum():
    """Makuhari Digital Harbor: fans, mains hum, and status lights blinking
    in E minor, the key the copy's cyberspace is in."""
    beat = 60 / 90
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    notes = [76, 79, 83, 86, 88, 71]
    pattern = [int(RNG.integers(0, len(notes))) if RNG.random() < 0.45 else -1 for _ in range(16)]
    for bar in range(bars):
        tb = bar * 4 * beat
        for s, n in enumerate(pattern):
            if n >= 0 and (bar % 4 != 3 or s % 2 == 0):
                blip = sine(hz(notes[n]), 0.09) * env(int(0.09 * SR), 0.002, 0.03, 0.4, 0.04) * 0.06
                place(buf, blip, tb + s * beat / 4, pan=((s * 7) % 11) / 5.5 - 1)
        place(buf, sine(42, 0.5) * np.exp(-t_of(0.5) * 7) * 0.25, tb)
        place(buf, sine(42, 0.5) * np.exp(-t_of(0.5) * 7) * 0.15, tb + 2 * beat)
        if bar % 4 == 0:
            for i, m in enumerate([52, 59, 62, 66]):
                place(buf, pad_note(m, 16 * beat + 1, bright=900), tb, pan=-0.5 + i / 3, gain=0.4)
    buf = delay(buf, beat * 0.75, feedback=0.45, mix=0.25)
    buf = reverb(buf, seconds=3.0, mix=0.3, seed=41)
    fans = loopable(lambda d: bandpass(pink(d), 150, 6000) * 0.05, total)
    whine = loopable(lambda d: (sine(2350, d) + sine(2357, d)) * 0.0015, total)
    hum = loopable(lambda d: mains_hum(d, 0.015), total)
    buf += np.stack([fans + whine + hum, np.roll(fans, 5555) + whine + hum])
    return buf


def onboarding():
    """Kanshin Customer Futures' wellness programme for three thousand
    pods: slow major-seventh pads, singing bowls, guided breathing, and
    SUNNY's chime. Halfway through, one voice of the pad drifts sharp."""
    beat = 1.2
    bars = 16
    total = bars * 4 * beat
    buf = np.zeros((2, int(total * SR)))
    cmaj7, fmaj7 = [48, 55, 59, 64, 67], [41, 57, 60, 64, 69]
    for k in range(4):
        tb = k * 4 * 4 * beat
        chord = cmaj7 if k % 2 == 0 else fmaj7
        for i, m in enumerate(chord):
            m = m + 0.3 if k >= 2 and i == 3 else m
            place(buf, pad_note(m, 16 * beat + 2.0, bright=1400), tb, pan=-0.6 + 0.3 * i, gain=0.7)
    for k in range(int(total / (8 * beat))):
        place(buf, bell(60 if k % 2 == 0 else 67, 7.0, ratio=2.76, index=0.8, decay=0.4),
              k * 8 * beat, pan=-0.2, gain=0.8)
        place(buf, swell(4.0, 300, 3000, 0.05), k * 8 * beat + 0.5, pan=0.0)
        place(buf, swell(5.0, 200, 2000, 0.04), k * 8 * beat + 4.8, pan=0.0)
    for s in range(int(total / (2 * beat))):
        if RNG.random() < 0.35:
            place(buf, bell(int(RNG.choice([72, 74, 76, 79, 81])), 4.0, ratio=2.0, index=1.0,
                            decay=0.8), s * 2 * beat, pan=RNG.uniform(-0.7, 0.7), gain=0.5)
    for i, m in enumerate((84, 88, 91)):
        place(buf, bell(m, 1.5, ratio=2.0, index=1.2, decay=2.0), 2.0 + i * 0.18, pan=0.2, gain=0.5)
    return reverb(buf, seconds=4.0, mix=0.45, seed=43)


def harbor_night():
    """Harbor Customs after dark: water against the quay, a low drone, a
    bell buoy, low plucked notes, and a foghorn out in the bay."""
    total = 60.0
    buf = np.zeros((2, int(total * SR)))
    for k in range(2):
        for m, pan in ((38, -0.4), (45, 0.4)):
            place(buf, pad_note(m, total / 2 + 5, bright=300), k * total / 2, pan=pan, gain=0.8)
    # The buoy rocks slowly: a strike every twelve to twenty seconds.
    t = 1.0
    while t < total - 4:
        clapper = bell(int(RNG.choice([79, 81])), 3.0, ratio=2.4, index=1.5, decay=0.9)
        place(buf, lowpass(clapper, 3000), t, pan=0.6, gain=0.45)
        t += RNG.uniform(12.0, 20.0)
    for at in (8.0, 38.0):
        place(buf, lowpass(horn(3.5, midi=33), 450), at, pan=-0.6, gain=0.6)
    for s in range(int(total / 2.5)):
        if RNG.random() < 0.3:
            place(buf, guitar(int(RNG.choice([50, 53, 55, 57, 60, 62])), 3.0, decay=0.998, bright=1500),
                  s * 2.5, pan=RNG.uniform(-0.4, 0.4), gain=0.4)
    buf = reverb(buf, seconds=4.5, mix=0.45, seed=47)

    def lapping(d):
        return lowpass(noise(d), 700) * drift(d, 2.0, 0.05, 1.0) ** 2 * 0.25
    water = np.stack([loopable(lapping, total), loopable(lapping, total)])
    wind = loopable(lambda d: bandpass(noise(d), 300, 1200) * drift(d, 0.3, 0.2, 1.0) * 0.05, total)
    buf += water + np.stack([wind, np.roll(wind, 7777)])
    return buf


# Location loops, in the order they render, with their loudness (LUFS):
# music that plays in the room sits at -16, ambient scores lower.
LOCATION_MUSIC = (
    ("starlight", starlight, -19),
    ("pachinko_parlor", pachinko_parlor, -16),
    ("noodle_radio", noodle_radio, -18),
    ("auction_lobby", auction_lobby, -18),
    ("depot_storage", depot_storage, -20),
    ("encore_last_ferry", encore_backing, -16),
    ("clinic_laundry", clinic_laundry, -19),
    ("hold_music", hold_music, -17),
    ("datacenter_hum", datacenter_hum, -19),
    ("onboarding", onboarding, -19),
    ("harbor_night", harbor_night, -19),
)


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
    # Each location loop gets its own seeded generator, so adding or
    # changing one leaves the others (and everything above) unchanged.
    global RNG
    for name, fn, loudness in LOCATION_MUSIC:
        if only in (None, "music", name):
            RNG = np.random.default_rng(zlib.crc32(name.encode()))
            write_ogg(fn(), root / "music" / f"{name}.ogg", loudness=loudness)
            print(f"music/{name}.ogg")


if __name__ == "__main__":
    main()
