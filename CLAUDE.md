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

Playable from start to finish: Acts 1 to 3, with the decision about the
copy, the raid on Kanshin Customer Futures (a chained finale), SUNNY's
fate, and an epilogue (`game/scripts/ending.gd`). Progression follows
`design/progression.md` (teach, then branch, then combine); the rest of
the plot is planned in `design/plot-plan.md`. The opening is confined to
floor 9 and the Faraday until the first run (the combat tutorial, with
hints) returns the lease and opens the street map (`$ map`,
`game/data/map.json`). Ten street locations: the Starlight's 9F
corridor, the Faraday, Hoshikuzu Pachinko (Tokiwa's shop, `$ shop
tokiwa`), Gonda's noodle stand, the Mizuchi Auction House (Ebara),
Harbor Customs (Fuse), Encore karaoke (Mama Sakurai, a singing scene),
the Mizuchi Repossession Depot (Kuroda's office, three ways to settle
the claim), and the Makuhari data center (the duel with the copy, end of
Act 2). Twelve ICE targets in `game/data/ice.json`, each teaching a rule
(deflect, quizzes, multi-turn locks, seizing, mimicry, the copy
countering the player's most used program). Items
(`game/data/items.json`) are flags named `item_ID`, shown in the pause
menu's ITEMS panel. Every NPC line is voiced with VoxCPM2, and the copy
speaks through a synthetic filter.
Characters are MakeHuman people built by the character pipeline
(`design/characters.md`): Kuroda stands in the corridor as a separate
layer and leaves when the story says so, speakers have dialog portraits,
and the player picks one of eight portrait presets on the title screen.
The copy appears as a glitched version of the player's portrait. The
game autosaves after every conversation and run (`user://save.json`)
and has three manual slots (`user://slotN.json`); the title screen has
Continue (latest save) and Load. Esc opens a pause menu with items, the
notebook (every fact learned, trivia included, from
`game/data/notes.json`; see `design/dialog-format.md`), the deck, save,
load, and settings (volume per bus, text speed, fullscreen, stored in
`user://settings.cfg`). Scene changes go through `Game.goto_scene()`,
which loads on background threads with a progress bar when slow; while
the player is in a location, `Game.prefetch_nearby()` loads the art of
every place on the map, so travel is usually instant. A boot splash
(`game/art/splash.png`) covers engine startup. Every pipeline (art, characters, music and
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

1. Playtest the whole game on the user's laptop; tune combat, prices,
   voices, and music, and measure playtime against the 5 to 10 hour
   target.
2. Street consequences of being traced (`design/combat.md`), and the
   unbuilt extras in `design/plot-plan.md` (Director Mizuchi, Inspector
   Wada, the ex's letters).
3. Keep `make graph` (the puzzle dependency chart) and
   `design/progression.md` current with every dialog change.

Characters can have facial expressions (`"face"` in their specs) from
MakeHuman's `faceunits01` pack, which states no license; the user judged
it follows MakeHuman's CC0, and `assets/CREDITS.md` says exactly that.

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
- **Engine:** Godot 4 (Debian `godot` package, 4.6.x), GDScript, with
  the Mobile renderer (falling back to OpenGL without Vulkan). Forward+
  spent most of the first launch on the user's laptop compiling shaders
  for features the game never uses; Mobile draws cyberspace (unshaded
  geometry, glow, fog) the same.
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
  fallback. The game's voices are VoxCPM2 (OpenBMB, Apache-2.0; user,
  2026-12-20, chosen over the earlier Kokoro placeholders, which are
  gone). Each character's voice is designed once from its
  `voice_description` in `cast.json` and kept as a reference clip in
  `assets/voices/`; every line is cloned from it, which is what keeps a
  voice consistent from quote to quote. Voices are invented from
  descriptions, never cloned from a real person.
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
- Windows export: the official Windows templates are already in
  `cache/godot-templates/` (from `tools/fetch_godot_templates.sh`); a
  Windows preset is still to add. Wine is not currently installable on
  this Debian (forky/sid), so testing needs a Windows machine.

## Toolchain

Build host is Debian forky/sid, headless, no GPU, no audio device. Godot
and Blender renders run under `xvfb-run -a` with Mesa software rendering
(llvmpipe for OpenGL, lavapipe for Vulkan); Godot's Mobile renderer
works this way. `game/tests/load_time.gd` times loading each location's
art (`godot --path game -s res://tests/load_time.gd` under `xvfb-run`). Blender renders with Cycles on the CPU (128 cores).
Screenshots from here are slow and only approximate GPU output; the
user's laptop is the real test. Godot falls back to a dummy audio
driver here, so audio is rendered offline and checked as files.

Debian packages:

- Engine: `godot` (exports use official templates; see `export-linux`)
- Art: `blender`, `imagemagick`, `optipng`
- Audio: `sox`, `ffmpeg`, `python3-scipy`, `python3-numpy`,
  `python3-mido`, `fluidsynth`, `fluid-soundfont-gm`, `csound`
- Headless and diagnostics: `xvfb`, `xauth`, `mesa-vulkan-drivers`,
  `mesa-utils`, `vulkan-tools`
- Repo: `git-lfs`

### Pipeline

`make` targets (combine several in one invocation):

- `dialog`: tag and compile `assets/dialog/*.dlg`.
- `voice`: render the game's voice lines with VoxCPM2
  (`tools/voxcpm_voices.py render`) into `game/audio/voice/`. The user
  is building a VoxCPM2 JSON server to replace the local CPU renders; until `tools/voxcpm_voices.py` talks to it, do not
  start full local renders. Only lines whose text, reference, or
  effects changed re-render; lines cut from the dialog are removed.
  About 10x slower than real time per worker on CPU, so the whole
  script takes hours: run it in the background. The
  first run sets up `cache/voxcpm-venv` with `tools/fetch_voxcpm.sh` (a
  Python 3.12 venv with CPU PyTorch 2.8; newer PyTorch breaks VoxCPM).
  A new speaker gets a reference voice designed automatically
  (`tools/voxcpm_voices.py refs CHAR` redesigns one: best of three seeds
  by Whisper word error, into `assets/voices/`; commit it, or the voice
  changes on the next render). Cloning is what keeps a character
  consistent: lines cloned from one reference scored 0.82 speaker
  similarity to each other, against 0.29 when each line was designed
  from the description, at the same 3.8% word error. Each sentence is
  rendered alone and joined with a pause, since VoxCPM runs sentences
  together. Lines not rendered yet play as text only.
  `tools/voice_gallery.py` writes `build/voices_gallery/index.html`:
  every voiced line, playable, by location and conversation.
- `art`: `tools/art.sh` renders each `assets/blender/<scene>.py` with
  Cycles to `build/render/` (a clean background plus one cropped layer
  per character), exports hotspot regions and layer rectangles to
  `game/data/locations/<scene>.regions.json`, then paints everything into
  `game/art/bg/`. About four minutes per scene at 1440p. Use
  `RES=1280x720 SAMPLES=48` for quick layout checks. A Cycles render
  already uses all 128 threads, but scene setup and the paint pass are
  single threaded, so run batches as `make -j4 characters art` to
  overlap them. Start long renders in the background and wait for the
  notification; never poll them with a foreground sleep loop.
  Movable props (chairs, stools, bottles, papers, stacked crates, hung
  frames) are built inside `with lib.prop(seed, ...)`, which sets the
  whole group a little off true, deterministically; fixed fittings
  (racks, pods, counters) are built outside it and stay square.
- Look gallery: `tools/gallery.sh` renders every location photorealistic
  and photorealistic with textures into `build/gallery/index.html`, next
  to the shipped painted art (about an hour). The textured look
  (`CHIBA_TEXTURES`) gives every material a treatment from `SURFACES` in
  `assets/blender/lib.py`: a Poly Haven CC0 set at true scale with
  height-map bump, or a procedural finish; `tools/fetch_textures.py`
  downloads the sets it names. Check new materials with a render: an
  unlisted name falls through to the matte procedural finish.
- `characters`: build MakeHuman characters from
  `assets/characters/*.json` and paint their portraits (about 15 seconds
  each). Needs `tools/fetch_mpfb.sh` run once. See
  `design/characters.md`.
- `audio`: synthesize music and effects (`tools/audio.py`, about two
  minutes; `tools/audio.py game/audio sfx` does effects only).
- `import`: Godot headless import, needed after adding assets.
- `export-linux`: standalone release build in `build/export/linux/`
  (`chiba-city.x86_64` plus `chiba-city.pck`; copy both), using Godot's
  official templates, which `tools/fetch_godot_templates.sh` downloads
  (checksum verified) into `cache/godot-templates/` on first use. They
  depend only on glibc. Debian's templates link against sid's own
  shared libraries (Embree, Recast, ENet, OpenXR, libturbojpeg 3) and
  failed to run on the user's laptop. The exported binary takes the
  same test arguments, so `tools/shots.sh`-style checks work on it too.
- `shots`: screenshots of key game states into `build/shots/` via
  `tools/shots.sh`; check them, and the `.err` files, after changes.
  `ONLY=regex tools/shots.sh` runs a subset.
- `test`: headless scripted fights (`game/tests/combat_test.gd`) with
  expected outcomes; run after any combat or ICE change.
- `sim`: `tools/simulate.py` plays the story from the game's own data
  (compiled dialog, locations, map, ICE, shops, items) with the game's
  rules: a best-first solver proves the ending reachable, and adversarial
  random playthroughs (wasting money, giving items away, settling things
  early) check the ending stays reachable from every state they reach.
  It also reports conversations that cannot end and unreachable content.
  It reads the starting location, dialog commands, and computed flag
  prefixes from the game scripts and refuses to run if they no longer
  match what it models. Run after every dialog change; `--exhaustive`
  enumerates every state but does not scale to the whole game.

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
                 characters/ specs, dialog/ scripts, voices/ (reference
                 voice clips), fonts/, CREDITS.md
game/            Godot project: scripts/, scenes/, shaders/, data/, art/
                 (bg/, portraits/), audio/ (voice/ for dialog), fonts/
tools/           pipeline: dialog.py, voxcpm_voices.py, voice_gallery.py,
                 paint.py, audio.py, art.sh, character.sh,
                 fetch_*.sh, gallery.sh, shots.sh, simulate.py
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
