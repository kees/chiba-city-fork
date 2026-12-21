#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Turn a 3D render into a stylized painted background.

Steps:
1. Generalized Kuwahara filter (Papari et al. 2007): for each pixel, the
   means of several overlapping wedge-shaped neighborhoods are blended,
   favoring the wedges with the least variance. Flat areas become
   brush-like patches, edges stay sharp, and render noise disappears.
   Two passes at different radii give broad strokes plus finer detail.
2. Light ink: darkens strong luminance edges a little, like a drawn line.
3. Grade: lifts shadows toward a cool tone, warms highlights, adds a
   vignette and a fine canvas grain.

--photo skips steps 1 and 2 for the textured photographic look.

Output is an 8-bit sRGB PNG. All randomness is seeded, so the same input
always produces the same output.
"""

import argparse
import json

import numpy as np
from PIL import Image
from scipy import fft, ndimage


def load(path):
    """Return (rgb, alpha); alpha is None for opaque images."""
    img = Image.open(path)
    arr = np.asarray(img).astype(np.float64)
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    scale = 65535.0 if arr.max() > 255 else 255.0
    arr = arr / scale
    alpha = arr[..., 3] if arr.shape[2] == 4 else None
    return arr[..., :3], alpha


def sector_kernels(radius, sectors=8):
    """Smooth wedge kernels, each normalized to sum to one."""
    size = 2 * radius + 1
    yy, xx = np.mgrid[-radius:radius + 1, -radius:radius + 1].astype(np.float64)
    ang = np.arctan2(yy, xx)
    dist = np.hypot(xx, yy)
    radial = np.exp(-(dist ** 2) / (2 * (radius / 2.0) ** 2))
    radial[dist > radius] = 0
    kernels = []
    for i in range(sectors):
        center = 2 * np.pi * i / sectors
        d = np.angle(np.exp(1j * (ang - center)))
        hard = (np.abs(d) <= np.pi / sectors).astype(np.float64)
        hard[radius, radius] = 1.0
        soft = ndimage.gaussian_filter(hard, sigma=max(radius / 6.0, 0.8))
        k = soft * radial
        kernels.append(k / k.sum())
    return kernels, size


def kuwahara(img, radius, q=8.0, sectors=8):
    h, w, nch = img.shape
    kernels, size = sector_kernels(radius, sectors)
    shape = (h + size, w + size)
    pad = radius
    padded = np.pad(img, ((pad, pad), (pad, pad), (0, 0)), mode="reflect")
    ph, pw = padded.shape[:2]
    shape = (fft.next_fast_len(ph + size - 1), fft.next_fast_len(pw + size - 1))

    def spectrum(a):
        return fft.rfft2(a, s=shape, workers=-1)

    f_img = [spectrum(padded[..., c]) for c in range(nch)]
    f_sq = [spectrum(padded[..., c] ** 2) for c in range(nch)]
    num = np.zeros_like(img)
    den = np.zeros((h, w))
    for k in kernels:
        fk = spectrum(k)
        means = []
        var = np.zeros((h, w))
        for c in range(nch):
            m = fft.irfft2(f_img[c] * fk, s=shape, workers=-1)
            s = fft.irfft2(f_sq[c] * fk, s=shape, workers=-1)
            # Full convolution offset: the kernel center sits at index radius.
            m = m[2 * pad:2 * pad + h, 2 * pad:2 * pad + w]
            s = s[2 * pad:2 * pad + h, 2 * pad:2 * pad + w]
            means.append(m)
            var += np.maximum(s - m * m, 0)
        std = np.sqrt(var) * 255.0
        weight = 1.0 / (1.0 + std ** q)
        for c in range(nch):
            num[..., c] += weight * means[c]
        den += weight
    return num / den[..., None]


def luminance(img):
    return img @ np.array([0.2126, 0.7152, 0.0722])


def ink(img, strength):
    lum = ndimage.gaussian_filter(luminance(img), 1.0)
    gx = ndimage.sobel(lum, axis=1)
    gy = ndimage.sobel(lum, axis=0)
    edge = np.hypot(gx, gy)
    edge = np.clip((edge - 0.08) / 0.4, 0, 1)
    # Light sources glow rather than get outlined.
    dim = 1.0 - np.clip((ndimage.maximum_filter(lum, 5) - 0.6) / 0.25, 0, 1)
    return img * (1.0 - strength * (edge * dim)[..., None])


def glow(img):
    """Bloom from the brightest parts of the unfiltered render."""
    h, w, _ = img.shape
    lum = luminance(img)
    mask = np.clip((lum - 0.72) / 0.25, 0, 1)[..., None] * img
    out = np.zeros_like(img)
    for sigma, gain in ((w / 400, 0.45), (w / 120, 0.4), (w / 40, 0.3)):
        for c in range(3):
            out[..., c] += gain * ndimage.gaussian_filter(mask[..., c], sigma)
    return out


def grade(img, seed, frame=None):
    """frame: (full_w, full_h, x0, y0) when img is a crop of a larger frame,
    so the vignette lines up with the background's."""
    h, w, _ = img.shape
    fw, fh, ox, oy = frame or (w, h, 0, 0)
    lum = luminance(img)[..., None]
    shadow_tint = np.array([0.02, 0.035, 0.06])
    highlight_tint = np.array([1.04, 1.0, 0.95])
    img = img + shadow_tint * (1 - lum) ** 3
    img = img * (1 + (highlight_tint - 1) * lum)
    yy, xx = np.mgrid[0:h, 0:w]
    xx = xx + ox
    yy = yy + oy
    r = np.hypot((xx - fw / 2) / (fw / 2), (yy - fh / 2) / (fh / 2))
    vignette = 1 - 0.28 * np.clip(r - 0.45, 0, None) ** 1.6
    img = img * vignette[..., None]
    rng = np.random.default_rng(seed)
    grain = ndimage.gaussian_filter(rng.standard_normal((h, w)), 0.7)
    canvas = ndimage.gaussian_filter(rng.standard_normal((h // 4 + 1, w // 4 + 1)), 1.2)
    canvas = np.kron(canvas, np.ones((4, 4)))[:h, :w]
    img = img * (1 + 0.025 * grain[..., None] + 0.03 * canvas[..., None])
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src")
    ap.add_argument("dest")
    ap.add_argument("--radius", type=int, default=0,
                    help="broad stroke radius in pixels (default: width / 280)")
    ap.add_argument("--q", type=float, default=8.0)
    ap.add_argument("--ink", type=float, default=0.35)
    ap.add_argument("--seed", type=int, default=9)
    ap.add_argument("--glow", type=float, default=0.8)
    ap.add_argument("--exposure", type=float, default=1.12)
    ap.add_argument("--layer", help="sidecar JSON of a cropped layer render "
                    "({frame: [w, h], crop: [x0, y0, x1, y1]})")
    ap.add_argument("--photo", action="store_true",
                    help="keep the render photographic: grade and bloom only, "
                         "no brush strokes or ink")
    args = ap.parse_args()
    img, alpha = load(args.src)
    frame = None
    width = img.shape[1]
    if args.layer:
        with open(args.layer, encoding="utf-8") as f:
            meta = json.load(f)
        frame = (*meta["frame"], meta["crop"][0], meta["crop"][1])
        width = meta["frame"][0]
    radius = args.radius or max(3, round(width / 280))

    if args.photo:
        a = alpha if alpha is not None else np.ones(img.shape[:2])
        if alpha is None:
            bloom = glow(img)
        img = grade(img * args.exposure, args.seed, frame)
        if alpha is None:
            img = 1 - (1 - np.clip(img, 0, 1)) * (1 - np.clip(bloom * args.glow, 0, 1))
        out = np.clip(img, 0, 1)
        if alpha is not None:
            out = np.concatenate([out, a[..., None]], axis=-1)
        out = (out * 255 + 0.5).astype(np.uint8)
    elif alpha is None:
        bloom = glow(img)
        img = kuwahara(img, radius, args.q)
        img = kuwahara(img, max(2, radius // 2), args.q)
        img = ink(img, args.ink)
        img = grade(img * args.exposure, args.seed, frame)
        img = 1 - (1 - np.clip(img, 0, 1)) * (1 - np.clip(bloom * args.glow, 0, 1))
        out = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    else:
        # Filter premultiplied color with alpha as a fourth channel, so
        # edges blend toward transparent rather than toward black.
        rgba = np.concatenate([img * alpha[..., None], alpha[..., None]], axis=-1)
        rgba = kuwahara(rgba, radius, args.q)
        rgba = kuwahara(rgba, max(2, radius // 2), args.q)
        a = np.clip(rgba[..., 3], 0, 1)
        rgb = rgba[..., :3] / np.maximum(a, 1e-4)[..., None]
        rgb = ink(rgb * a[..., None], args.ink) / np.maximum(a, 1e-4)[..., None]
        rgb = grade(rgb * args.exposure, args.seed, frame)
        out = np.concatenate([np.clip(rgb, 0, 1), a[..., None]], axis=-1)
        out = (out * 255 + 0.5).astype(np.uint8)
    Image.fromarray(out).save(args.dest, optimize=True)


if __name__ == "__main__":
    main()
