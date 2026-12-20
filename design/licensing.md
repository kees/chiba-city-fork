# Licensing policy

The goal is a game anyone can play, study, and rebuild from source, made
partly from openly licensed third-party art and audio. These rules keep
that combination legal.

## What we license

| What | License | File |
|---|---|---|
| Code, shaders, scripts, build tooling | Apache-2.0 | `LICENSE` |
| Art, audio, writing, and level data we create | CC BY-SA 4.0 | `LICENSE-ASSETS` |
| Third-party assets | their own licenses | `assets/CREDITS.md` |

Godot itself is MIT, which imposes nothing on the game's own license.
Apache-2.0 is a normal choice for a Godot game (MIT is the most common).

## Code rules

- MIT, BSD, zlib, Apache-2.0, and CC0 code or Godot addons are fine.
- Avoid GPL and LGPL addons: GPLv3 code would force the combined game
  to GPLv3, and GPLv2-only code is incompatible with Apache-2.0 outright.

## Third-party asset rules

Accepted, in order of preference:

1. CC0 or public domain (Poly Haven, ambientCG, Kenney, many Freesound
   and OpenGameArt items).
2. CC BY 4.0 or 3.0.
3. CC BY-SA 4.0 or 3.0.
4. SIL Open Font License (fonts only).
5. CC BY-NC or CC BY-NC-SA, as a fallback when nothing freer fits.

Rejected: anything ND (No Derivatives), "personal use only," "free for
games but do not redistribute," store-bought "royalty free" packs, assets
ripped from other games, and anything without a clear license.

### The NC and SA conflict

CC BY-SA requires adaptations to be shared under BY-SA and forbids added
restrictions; NC adds a restriction. A single work adapted from both
therefore cannot be licensed at all. In practice:

- An NC asset stays its own file. If we modify it, the result carries
  the NC asset's license, never CC BY-SA.
- Never composite, bake, paint over, or render an NC asset into one of
  our BY-SA assets. That includes NC textures or models in a Blender
  scene whose render becomes a background.
- 3D models, textures, HDRIs, and brushes that feed our painted renders
  must be CC0, CC BY, or CC BY-SA.
- Shipping NC files alongside BY-SA files in one game is aggregation and
  is fine.

### Consequences of using any NC asset

- The game as a whole may not be sold (fine: it will be free).
- It cannot enter Debian main or other strictly free repositories.
  Keeping NC use small and isolated lets us swap those files out later.

## Bookkeeping

- Every third-party file gets an entry in `assets/CREDITS.md`: path,
  title, author, source URL, license, and what we changed.
- Keep the original download untouched under `assets/thirdparty/` next
  to any modified version.
- The in-game credits screen is generated from `assets/CREDITS.md`.
- Source files for our own assets (`.blend`, layered images, synth
  patches, music scripts) are committed, since BY-SA work should be
  rebuildable from source.
