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

Playable prototype covering most of Act 1 (`design/story.md`, "Act 1
as built"). Title and character setup; four street locations (the
Starlight Capsule Inn's 9F corridor, the Faraday in its basement,
Hoshikuzu Pachinko across the street, and Gonda's noodle stand under the
expressway, in rain drawn by the game; linked with the dialog command
`$ goto <location>`); voiced dialog for SUNNY, Mr. Kuroda, Juno, Ms.
Tokiwa, and Gonda; two turn-based ICE fights in 3D cyberspace (the housing
registry from the hotel's NetBooth, and the Kawase Mutual bank ledger
from Tokiwa's booth) whose outcomes change the street; and Tokiwa's
prize-window shop (`$ shop tokiwa`, stock in `game/data/shops.json`).
Characters are MakeHuman people built by the character pipeline
(`design/characters.md`): Kuroda stands in the corridor as a separate
layer and leaves when the story says so, speakers have dialog portraits,
and the player picks one of eight portrait presets on the title screen.
The copy appears as a glitched version of the player's portrait. The
game autosaves after every conversation and run (`user://save.json`)
and has three manual slots (`user://slotN.json`); the title screen has
Continue (latest save) and Load. Esc opens a pause menu with the deck,
save, load, and settings (volume per bus, text speed, fullscreen,
stored in `user://settings.cfg`). Every pipeline (art, characters, music and
effects, voice, dialog) runs from `make`.

The user is away and asked for autonomous progress; questions and
preference calls for them accumulate in `agentic/questions-for-user.md`
(each with the default chosen meanwhile). Keep adding to it.

Combat reads programs and ICE from `game/data/programs.json` and
`game/data/ice.json`. The player has a deck (memory, cycles, integrity),
owned programs with levels, and a loadout chosen in the deck panel
(pause menu, or automatically before a jack-in when not everything is
loaded).

Next steps:

1. The rest of the combat growth plan (`design/combat.md`): SUNNY's ICE
   tiers (Juno's job), copy fights, street consequences of being traced.
2. Act 2: the Mizuchi auction house (lot 44, `knows_auction`), the
   clinic, and a street map or hub now that exits list several
   destinations (each exit node repeats the choices today).
3. Facial expressions from MakeHuman's `faceunits01` pack
   (https://files.makehumancommunity.org/functional/faceunits01.zip,
   sha256 d113107bd7eb59f3af4df6fc0ec29bfcc593f496d0b336aec14f086a80ce7146;
   needs MPFB 2.0.16+, we pin 2.0.18). Neither the zip nor its asset page
   states a license; the user judged it follows MakeHuman's CC0, and
   CREDITS must say exactly that.
4. Playtest on the user's laptop; tune combat, voices, and music.

Known issues: player_05's top stays blue because tints multiply the
texture and keep its hue (`design/characters.md`); hair picks up strong
rim colors in some portraits; small neon and kanji signs blur at game
resolution.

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
  CC BY-SA 4.0 (`LICENSE-ASSETS`); third-party assets must be CC0,
  CC BY, CC BY-SA, or OFL (fonts). No NC or ND assets: NC cannot mix
  with BY-SA and is not worth the bookkeeping. Read
  `design/licensing.md` before adding any third-party file; every one
  needs an `assets/CREDITS.md` entry.
- **Story:** "Fork" is the base, with SUNNY (from "Five Stars") as the
  B-plot and registry recovery plus the repo agent (from "Repossessed")
  as the cyberspace goals. `design/story.md` is the canonical outline.
- **Length:** 5 to 10 hours; about 5 on the critical path, the rest
  optional. Adjust content after measuring a playable slice.
- **Player character:** customizable name, pronouns, and portrait.
  Street scenes are first person, so the player is never drawn in them.
  The player is unvoiced.
- **Voice:** NPC dialog is built for voice acting from the start: every
  line has a stable ID, and audio files are keyed by it, with a text
  fallback. Placeholder lines come from a Kokoro TTS server (URL in
  `local.mk` as `KOKORO_URL`). Use only the 54 official Kokoro-82M v1.0
  voices (Apache-2.0); the server also offers unofficial voices, some
  apparently cloned from real people, and `tools/voice.py` rejects them.
- **Dialog:** custom `.dlg` script format compiled to JSON by
  `tools/dialog.py`; see `design/dialog-format.md`. Voiced lines must
  never contain `{name}`; pronoun tokens get one recording per pronoun
  set.
- **Combat (prototype rules):** three cycles per turn spent on programs
  (PROBE, DRILL, SPIKE, MIRROR, PATCH, GHOST); ICE has shell and core
  and telegraphs its next action, which PROBE reveals; trace rises 10 per
  round and ends the run at 100. Rules live in `game/scripts/combat.gd`.
- **Combat direction (user, 2026-12-20):** about 6 rounds per fight, one
  encounter per jack-in, mostly deterministic (chess-like, readable ICE
  patterns). The "Proposed growth" plan in `design/combat.md` (deck
  memory and loadouts, programs bought, earned, or pulled from ICE,
  program levels, ICE families per corporation, copy boss fights,
  street consequences of being traced) is approved.
- **Faces:** realistic MakeHuman faces with the painterly finish (user,
  2026-12-20). Juno's casting (she/her, early forties, `af_bella`) is
  confirmed.
- **Binary assets** (images, audio, fonts, .blend) are stored with Git
  LFS (`.gitattributes`). Generated outputs are committed so the game
  runs from a clone without the toolchain or the TTS server.

## Open questions

- Whether a soft deadline (Kuroda's notice period) drives Act 2, or
  pressure comes only from the copy's escalation.
- Windows export: Debian ships only Linux templates; official Windows
  templates matching the Godot version will be needed. Wine is not
  currently installable on this Debian (forky/sid).

## Toolchain

Build host is Debian forky/sid, headless, no GPU, no audio device. Godot
and Blender renders run under `xvfb-run -a` with Mesa software rendering
(llvmpipe for OpenGL, lavapipe for Vulkan); Godot's Forward+ renderer
works this way. Blender renders with Cycles on the CPU (128 cores).
Screenshots from here are slow and only approximate GPU output; the
user's laptop is the real test. Godot falls back to a dummy audio
driver here, so audio is rendered offline and checked as files.

Debian packages:

- Engine: `godot`, `godot-template-debug`, `godot-template-release`
- Art: `blender`, `imagemagick`, `optipng`
- Audio: `sox`, `ffmpeg`, `python3-scipy`, `python3-numpy`,
  `python3-mido`, `fluidsynth`, `fluid-soundfont-gm`, `csound`
- Headless and diagnostics: `xvfb`, `xauth`, `mesa-vulkan-drivers`,
  `mesa-utils`, `vulkan-tools`
- Repo: `git-lfs`

### Pipeline

`make` targets (combine several in one invocation):

- `dialog`: tag and compile `assets/dialog/*.dlg`.
- `voice`: render voice lines from Kokoro (needs `KOKORO_URL`).
- `art`: `tools/art.sh` renders each `assets/blender/<scene>.py` with
  Cycles to `build/render/` (a clean background plus one cropped layer
  per character), exports hotspot regions and layer rectangles to
  `game/data/locations/<scene>.regions.json`, then paints everything into
  `game/art/bg/`. About four minutes per scene at 1440p. Use
  `RES=1280x720 SAMPLES=48` for quick layout checks.
- `characters`: build MakeHuman characters from
  `assets/characters/*.json` and paint their portraits (about 15 seconds
  each). Needs `tools/fetch_mpfb.sh` run once. See
  `design/characters.md`.
- `audio`: synthesize music and effects (`tools/audio.py`, about two
  minutes; `tools/audio.py game/audio sfx` does effects only).
- `import`: Godot headless import, needed after adding assets.
- `export-linux`: standalone release build in `build/export/linux/`
  (`chiba-city.x86_64` plus `chiba-city.pck`; copy both), using
  Debian's templates in `/usr/bin`. The exported binary takes the same
  test arguments, so `tools/shots.sh`-style checks work on it too.
- `shots`: screenshots of key game states into `build/shots/` via
  `tools/shots.sh`; check them, and the `.err` files, after changes.
  `ONLY=regex tools/shots.sh` runs a subset.
- `test`: headless scripted fights (`game/tests/combat_test.gd`) with
  expected outcomes; run after any combat or ICE change.

Scenes accept test arguments after `--` (see `game/scripts/game.gd`):
`--scene=street|cyberspace`, `--target=ICE`, `--location=ID`,
`--flags=a,b`, `--portrait=N`, `--money=N`, `--programs=ID:LEVEL,...`,
`--loadout=ID,...`, `--action=...` (handled by each scene's
`test_action`; street has pause, settings, deck, jack:TARGET, goto:ID,
hover:ID, talk:ID, regions, and dump), `--shot=PATH`, `--wait=S`,
`--delay=S`, `--save`.

### Gotchas

- Debian's Blender lacks OpenImageDenoise; the paint pass hides noise.
  Its `bl_pkg` addon prints a harmless `cattrs` traceback.
- Blender text objects face the opposite way from boxes; use
  `lib.text_rot()` and `lib.facing_rot()`.
- Godot `unshaded` spatial shaders ignore `EMISSION`; write glow to
  `ALBEDO` (values above 1 feed the glow pass).
- Controls built in code need `set_anchors_and_offsets_preset()`;
  `set_anchors_preset()` alone leaves them zero-sized. Root Control
  scenes need anchors in the `.tscn`.
- MPFB runs only with `BLENDER_USER_RESOURCES=cache/blender` and without
  `--factory-startup` (which disables extensions). Location renders use
  `--factory-startup` and just append the packed character `.blend`.
- MPFB's default eyes are matte dark brown and render as black holes in
  portraits; `character.py` gives them a clear coat and a lighter iris.
  Keep bone tweaks on top of a BVH pose to a few degrees, and check the
  full-body layer after changing a pose.
- `make` treats character `.blend` files as intermediates; they are
  marked `.PRECIOUS` so locations can still append them.
- `cast.json` changes reach the game only through `make dialog`.
- Data read with `FileAccess` (all `*.json`) is not a resource; the
  export preset includes it with `include_filter="*.json"`.
- Release exports log many "Attempt to disconnect a nonexistent
  connection ... size_flags_changed" errors while scenes load. This is
  upstream godotengine/godot#94868 (release builds with `canvas_items`
  stretch), harmless; debug exports and the editor do not print them.

## Repository layout

```
CLAUDE.md        project guide (this file)
LICENSE          Apache-2.0, for code
LICENSE-ASSETS   CC BY-SA 4.0, for our own assets
Makefile         asset pipeline entry points; local.mk for machine settings
design/          design docs: story, pitches, licensing, dialog format,
                 characters
assets/          asset sources: blender/ scenes (portraits/ for emblems),
                 characters/ specs, dialog/ scripts, fonts/, CREDITS.md
game/            Godot project: scripts/, scenes/, shaders/, data/, art/
                 (bg/, portraits/), audio/, fonts/
tools/           pipeline: dialog.py, voice.py, paint.py, audio.py, art.sh,
                 character.sh, fetch_mpfb.sh, shots.sh
build/           render intermediates and screenshots (git-ignored)
cache/           MPFB, MakeHuman assets, downloads (git-ignored)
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
