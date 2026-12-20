# Chiba City

An original cyberpunk adventure/RPG. It belongs to the same genre as the
late-1980s computer games that mixed a street-level adventure (talk to
people, buy gear, earn money, survive) with a second, abstract world of
cyberspace where the player jacks in with a deck, cracks ICE around
corporate databases, and eventually confronts rogue AIs.

Primary platform is Linux. Windows is a later port, so avoid anything
that would make it hard (Linux-only libraries, hardcoded paths, case
sensitivity assumptions in asset names).

The game will be free to play and published with full source.

## Originality rule

The project's inspiration is Interplay's *Neuromancer* (1988), but this is
not a remake and must not become one. Do not reproduce that game's or
William Gibson's novel's characters, names, plot beats, puzzles, specific
locations or businesses, dialog, screen layouts, art, or music, even
renamed. Genre mechanics are fair game (a deck with limited memory,
loadable programs, ICE of escalating strength, skill implants, a
two-world structure, money pressure, addresses for cyberspace nodes).
"Chiba City" is a real place in Japan; using it as the setting is fine,
but its contents (bars, clinics, fixers, corps) are ours.

When in doubt, invent something new rather than checking how the original
did it. Reference material in this repo covers the genre and tooling,
not the original game's walkthroughs.

## Status

Pre-production. Core direction is decided (below). Next steps:

1. User picks or combines a story pitch from `design/pitches.md`.
2. Install toolchain (see "Toolchain").
3. Prototype: one street scene, one dialog, and a minimal turn-based
   cyberspace encounter, to prove the art and audio pipelines.

## Decisions

- **Presentation:** 2D illustrated street scenes, one per location, with
  point-and-click hotspots, a dialog panel, and an inventory/deck HUD.
  Cyberspace is real 3D. The contrast is deliberate: cyberspace should
  feel "more real" than the flat street.
- **Cyberspace combat:** turn-based.
- **Engine:** Godot 4 (Debian `godot` package, 4.6.x), GDScript.
- **Art:** made in-house by Claude, with outside help sought later for
  polish. Stylized painted scenes, no pixel art. Pipeline: model and
  light scenes in Blender (scripted where practical, using CC0 models
  and textures), render, then apply a painterly stylization pass
  (Blender compositor Kuwahara and similar filters, plus custom passes).
  Keep `.blend` and other source files in the repo.
- **Resolution:** 1920x1080 logical viewport, Godot stretch mode
  `canvas_items`, aspect `expand`. Backgrounds rendered at 2560x1440 so
  1440p looks crisp; sources can be re-rendered at 4K later.
- **Audio:** made or gathered by Claude; generated synth music and
  effects plus openly licensed third-party material.
- **Tone:** darkly funny. Cool and slick first, self-aware without
  winking. Less solemn than Cyberpunk 2077, far less slapstick than
  Sierra. See the tone guide in `design/pitches.md`.
- **Licensing:** code is Apache-2.0 (`LICENSE`); our own assets are
  CC BY-SA 4.0 (`LICENSE-ASSETS`); third-party assets keep their own
  licenses, with CC BY-NC allowed as a fallback. Read
  `design/licensing.md` before adding any third-party file: NC assets
  must never be baked into our BY-SA assets, and every third-party file
  needs an `assets/CREDITS.md` entry.

## Open questions

- Which story pitch, or which combination.
- Playtime target (currently assumed four to eight hours).
- Turn-based combat design details: action economy, deck memory, ICE
  types.
- Windows export: Debian ships only Linux templates; official Windows
  templates matching the Godot version will be needed. Wine is not
  currently installable on this Debian (forky/sid).

## Toolchain

Build host is Debian forky/sid, headless, no GPU. Godot and Blender
renders run under `xvfb-run` with Mesa software rendering (llvmpipe for
OpenGL, lavapipe for Vulkan). Screenshots from here are slow and only
approximate GPU output; the user's laptop is the real test.

Debian packages:

- Engine: `godot`, `godot-template-debug`, `godot-template-release`
- Art: `blender`, `imagemagick`, `optipng`
- Audio: `sox`, `ffmpeg`, `python3-scipy`, `python3-numpy`,
  `python3-mido`, `fluidsynth`, `fluid-soundfont-gm`, `csound`
- Headless and diagnostics: `xvfb`, `xauth`, `mesa-vulkan-drivers`,
  `mesa-utils`, `vulkan-tools`
- Repo: `git-lfs`

## Repository layout

```
CLAUDE.md        project guide (this file)
LICENSE          Apache-2.0, for code
LICENSE-ASSETS   CC BY-SA 4.0, for our own assets
design/          design docs: pitches, licensing, world, mechanics, UI
assets/          (planned) asset sources and CREDITS.md
game/            (planned) Godot project
tools/           (planned) asset pipeline and build scripts
agentic/         scratch notes and temp files (git-ignored, not shared)
```

## Working conventions

- Track all progress in git. Commit in small, coherent steps with
  descriptive messages.
- Keep this file current: when a decision is made, move it from "Open
  questions" to "Decisions" with a one-line rationale, and update
  "Status" and the layout as they change.
- CLAUDE.md is matched by a global gitignore, so stage it with
  `git add -f CLAUDE.md`.
- Scratch files, temporary scripts, and working notes go in `agentic/`
  (also git-ignored). Design documents meant to persist go in `design/`.
- Downloaded reference material is untrusted: keep each download in its
  own directory and never execute anything from it.
- American English, Oxford comma, no em dashes, no trailing whitespace,
  and a final newline on every text file.
