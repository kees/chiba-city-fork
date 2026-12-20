# Licensing policy

The goal is a game anyone can play, study, modify, and rebuild from
source, made partly from openly licensed third-party art and audio.
These rules keep that combination legal.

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
2. CC BY (any version).
3. CC BY-SA (any version; 2.0 through 3.0 allow adaptations under 4.0).
4. SIL Open Font License (fonts only).

Rejected:

- **NC (NonCommercial), in any combination.** NC cannot be combined
  with BY-SA in one adapted work, it would keep the game out of free
  software archives such as Debian main, and tracking which files are
  safe to adapt is not worth the trouble.
- ND (No Derivatives), "personal use only," "free for games but do not
  redistribute," store-bought "royalty free" packs, assets ripped from
  other games, and anything without a clear license.

## Voice and generated audio

Voice lines come from a text-to-speech engine: VoxCPM2 (OpenBMB; code
and weights Apache-2.0, which places no restriction on its output; its
terms forbid impersonation and fraud, and our voices are invented from
descriptions of fictional characters). Before switching engines, check
both the engine's license and the voice model's license: some voice
models restrict use of their output. The output must be usable under
CC BY-SA, or the lines stay out of the repo.

## Bookkeeping

- Every third-party file gets an entry in `assets/CREDITS.md`: path,
  title, author, source URL, license, and what we changed.
- Keep the original download untouched under `assets/thirdparty/` next
  to any modified version.
- The in-game credits screen is generated from `assets/CREDITS.md`.
- Source files for our own assets (`.blend`, layered images, synth
  patches, music scripts) are committed, since BY-SA work should be
  rebuildable from source.
