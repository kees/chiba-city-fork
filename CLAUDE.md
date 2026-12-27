# Chiba City Fork

An original cyberpunk adventure/RPG. It belongs to the same genre as the
late-1980s computer games that mixed a street-level adventure (talk to
people, buy gear, earn money, survive) with a second, abstract world of
cyberspace where the player jacks in with a deck, cracks ICE around
corporate databases, and eventually confronts rogue AIs.

Primary platform is Linux. Windows is supported too, so avoid anything
that would make it hard (Linux-only libraries, hardcoded paths, case
sensitivity assumptions in asset names). Android phones are supported
too (user, 2026-12-21; `make export-android`): on a phone (or with
`--mobile`), taps act when the finger lifts, a long press toggles every
hotspot's label in a location (phones have no hover) and shows a
program's description in cyberspace (without running it; test action
`hold:PROGRAM`), a swipe left or right cycles the browsers as Tab does,
the back gesture is Esc, text is 1.4 times larger (`Game.fs`, plus a
hook that scales every control's font size overrides; the street map
instead scales as a whole, so its labels keep their places, and marks
them `phone_text` so the hook skips them), panels that can outgrow the
screen (shop, deck) scroll, and only the current location's art stays
loaded.
Cyberspace on a phone draws its 3D world without MSAA at 0.6 of the
screen's resolution: the desktop's 4x MSAA on the glow's HDR frame took
over 100 MB at phone resolution, ran at a frame a second on the user's
phone, and crashed. Cyberspace's `perf` test action prints draw calls,
primitives, and video memory.

The game will be free to play and published with full source.

The title is *Chiba City Fork* (user, 2026-12-22; it was *Chiba City*):
the title screen, splash, credits, window, and Android label. The repo,
export file names (`chiba-city.*`), and Android package
(`org.chibacity.game`, which must never change, or phones cannot update
over it) keep the old name. Godot names the desktop `user://` folder
after the project, so `project.godot` pins it to the old one
(`custom_user_dir_name="godot/app_userdata/Chiba City"`) and saves
survive the rename; Android ignores it and keeps saves by package.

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
fate, and an epilogue (`game/scripts/ending.gd`: one card per outcome,
then the credits, each waiting for a click). Progression follows
`design/progression.md` (teach, then branch, then combine); the rest of
the plot is planned in `design/plot-plan.md`. The opening is confined to
floor 9 and the Faraday until a run on the housing registry returns the
lease and opens the street map (`$ map`, `game/data/map.json`). The
player starts broke, and the booth costs ¥200: Juno's parking job, from
the NetBooth, pays for it (it replaced her loan, user, 2026-12-22), so
that is usually the first run and the combat tutorial, with hints. Ten street locations: the Starlight's 9F
corridor, the Faraday, Hoshikuzu Pachinko (Tokiwa's shop, `$ shop
tokiwa`), Gonda's noodle stand, the Mizuchi Auction House (Ebara),
Harbor Customs (Fuse), Encore karaoke (Mama Sakurai, a singing scene),
the Mizuchi Repossession Depot (Kuroda's office, three ways to settle
the claim), and the Makuhari data center (the duel with the copy, end of
Act 2). Twelve ICE targets in `game/data/ice.json`, each teaching a rule
(deflect, quizzes, multi-turn locks, seizing, mimicry, the copy
countering the player's most used program). No fight closes until it is
won (`won_TARGET`; user, 2026-12-27): a goal met another way (the
records fee, Fuse's stamp, Kuroda withdrawing the claim, the copy keeping
the name) leaves its run open, and its win says so and changes nothing
more (`variants` in a fight's `win`, `Game.win_spec`; the cyberspace test
action `win` shows a win panel at once). Upgrades are required (user,
2026-12-21): from the bank on, the starting deck loses every fight, and
each era's fights need that era's purchases, and SUNNY's Legal tier and
the finale need a fourth cycle, from the RAIJU or Imai's cycle splitter
(user, 2026-12-24; Juno pays ¥2,000 to ¥5,000 for tiers one to four,
each harder than the last; `design/combat.md`); Juno's parking tickets
(`parking_authority`, ¥250 a run, on her tab) are a repeatable job so
money can always be earned; Juno assigns each run, at random, to a
different jack-in point the player can use, whose jack opens only until
the run is won (`game/data/jobs.json`, `$ job parking`, `{job_parking}`
in narration; `design/progression.md`). A lost run costs something:
traced, the jack bills up to ¥500; flatlined, the player wakes in Imai's
clinic once it is on the map, or before that on the floor beside their
deck in pieces (`design/combat.md`, "Consequences on the street").
Tokiwa's window buys programs
pulled from ICE and sells each one back at twice what she paid
(`game/data/resale.json`, kept apart from the files `make difficulty`
measures, since no fight depends on a pulled program; user,
2026-12-22), and sells at that price a program a won run did not pull
(its ICE broke unexposed: `missed_ID`, set by `Game.jack_out`; saves
before version 4 get it for fights no dialog route can stand in for;
user, 2026-12-27); selling REDIRECT closes the finale's "Make it rate itself"
until it is bought back. The deck can be upgraded from the TANUKI MK2
to the leaky RAIJU PROTO-1 (+2 memory, +1 cycle, +3 trace every
round): with the Director's job, or at the prize window after his call
(`design/combat.md`). Items
(`game/data/items.json`) are flags named `item_ID`, shown in the ITEMS
browser. Every NPC line is voiced with VoxCPM2, and the copy
speaks through a synthetic filter.
Characters are MakeHuman people built by the character pipeline
(`design/characters.md`): Kuroda stands in the corridor as a separate
layer, arrives once the hatch has turned the player away, and leaves
when the story says so, speakers have dialog portraits,
and the player picks one of eight portrait presets on the title screen.
Generic extras (`extra_*`, no portraits) fill scenes as one crowd layer
(`lib.add_crowd`): the call center's seated agents, gone after the fire
drill.
The copy appears as a glitched version of the player's portrait. The
game autosaves after every conversation and run (`user://save.json`)
and has three manual slots (`user://slotN.json`); the title screen has
Continue (latest save) and Load. Nothing saves once the finale is won
(`sunny_beaten`), the epilogue included, so every save loads before
the jack-in at Kanshin's console and playing the finale again shows the
epilogue again (user, 2026-12-22); loading an older save made past that
point clears `Game.FINALE_FLAGS` and starts at the console. Esc opens
a pause menu with save,
load, settings (volume per bus, text speed, fullscreen, and scene
effects, stored in `user://settings.cfg`), and achievements (builds
without Steam); items, knowledge (the
player's notebook: everything learned, trivia included, from
`game/data/notes.json`; see `design/dialog-format.md`), and the deck
are browsers instead (user, 2026-12-22, out of the pause menu). Every street location has
animated scene effects (`make fx`; `game/scripts/scene_fx.gd`): lights
that flicker, buzz, breathe, or blink with their spill, blinking LEDs
and chasing lamps, live screens, steam, mirror-ball spots, and wet-ground
shimmer; the "Scene effects" setting (default on) turns them all off for
slow machines. Scene changes go through `Game.goto_scene()`,
which loads on background threads with a progress bar when slow (the
street map stays over the old place until the new one is on screen;
test action `map:ID` picks and travels); while
the player is in a location, `Game.prefetch_nearby()` loads the art of
every place on the map, so travel is usually instant. A boot splash
(`game/art/splash.png`) covers engine startup. In a location, Tab cycles
the items browser, the knowledge browser, the deck, goals, and none (all
four also open from the HUD buttons at top right). GOALS
(`goals_panel.gd`, user, 2026-12-23) names the player's high-level
targets from `game/data/goals.json`, each shown and completed by flag
conditions in a scene effect's `when` syntax (`Game.holds`): active ones
first, completed ones greyed out below (a goal can be marked optional,
though none is); `make
sim` fails if a goal can never be shown or completed, or if any state it
visits before the finale is won has no active goal. The HUD marks items
and knowledge with a badge while each
holds something the player has not opened it on (`Game.read_items`,
`read_notes`, saved). Every pipeline (art, characters, music and
effects, voice, dialog) runs from `make`.

Combat reads programs and ICE from `game/data/programs.json` and
`game/data/ice.json`. The player has a deck (memory, cycles, integrity),
owned programs with levels, and a loadout chosen in the deck panel
(the DECK browser, or automatically before a jack-in when not everything
is loaded).

In cyberspace (`game/scripts/cyberspace.gd`) the ICE
(`game/scripts/ice_model.gd`) hangs in front of the target, a gold data
tower standing apart behind it and tethered to it. The ICE's core is a
faceted heart whose size and glow follow core HP (it beats faster and
reddens once PROBE reveals an attack; `core_color` in `ice.json`
overrides its color), and its shell is a cage of hexagonal plates whose
count follows shell HP: plates break off nearest the camera first and
grow back on REINFORCE. The tower is dim behind a full shell and
brightens as plates fall. The HUD's SHELL and CORE bars use the plate
and core colors. Each target's `backdrop` picks a theme from
`game/data/cyber_themes.json`, built by `game/scripts/cyber_backdrop.gd`
with MultiMeshes: civic blocks, the bureau's colonnades, the bank's
spires and coins, Mizuchi's warehouses and serpent, customs containers
and cranes, Encore's forty-step laundry ladder, clinic wards, SUNNY's
star-rating columns (taller with `tier`), KCF's pods, and the data
center's racks.

Next steps:

1. Playtest the whole game on the user's laptop; tune combat, prices,
   voices, and music, and measure playtime against the 5 to 10 hour
   target.
2. Street consequences of being traced (`design/combat.md`), and the
   unbuilt extras in `design/plot-plan.md` (Director Mizuchi, Inspector
   Wada, the ex's letters).
3. Keep `make graph` (the puzzle dependency chart) and
   `design/progression.md` current with every dialog change.
4. Nice to have (user, 2026-12-22): an iOS export. Godot 4.6 exports
   iOS, and the official template bundle includes it
   (`fetch_godot_templates.sh` keeps only Linux, Windows, and Android
   today), but from Linux it only writes an Xcode project: building,
   signing, and installing need a Mac with Xcode and an Apple account
   (a free one signs for seven days). The phone work for Android
   applies; the back gesture would need an iPhone equivalent.
5. Nice to have (user, 2026-12-22): Google TV. It is Android TV, so it
   sideloads APKs, but four things stand in the way. Many TV devices
   run a 32-bit Android (the Chromecast with Google TV does), so the
   export needs armeabi-v7a beside arm64. The TV launcher lists only
   apps that declare its category and carry a banner, which needs a
   custom manifest in a Gradle build. A remote has a D-pad and no
   pointer, so playing without a mouse or gamepad needs a way to step
   between hotspots and choices. And the hardware is weaker than the
   phone that needed the cyberspace fixes. First experiment: the 32-bit
   build, sideloaded, with a mouse paired, to measure performance.
6. The GOALS browser (built 2026-12-23) holds seven goals: the
   capsule, who bought the backup, the claim, where the copy hides,
   facing it (the data center, the duel, and the decision), investigating
   SUNNY (done once Juno has all four tiers' proof, or the finale is won;
   user, 2026-12-24), and stopping SUNNY (Kanshin
   and the name included). Goals considered and left out for now (user):
   the operator license, the bank, the medical record, the two routes to
   the data center, getting into the data center or Kanshin, the
   decision, taking the name back, Kuroda's and Mama Sakurai's
   messages, Haru's letters, and Juno's parking errands. The HUD shows
   only the name and money (`street.gd`); the records the copy took
   stay off it.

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
  the Compatibility (OpenGL) renderer. The Vulkan renderers compile
  every built-in shader before the window opens: Forward+ and then
  Mobile kept the user's laptop waiting at startup, and a cold start
  here measured 4.6 s to the first script under Mobile against 0.75 s
  under Compatibility, which draws cyberspace (unshaded geometry, glow,
  fog) nearly the same.
- **Art:** made in-house by Claude, with outside help sought later for
  polish. No pixel art. Pipeline: model and light scenes in Blender
  (scripted where practical, using CC0 models and textures) and render.
  Locations ship in the textured photographic look (user, 2026-12-20):
  CC0 photographed materials, graded and bloomed but not painted; the
  earlier painterly pass (`tools/paint.py`, Kuwahara strokes and ink)
  remains as `LOOK=painted` and still finishes the dialog portraits.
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
  gone), rendered by the user's VoxCPM2 voice server. Each character's
  voice is designed once on the server from its `voice_description` in
  `cast.json`, kept, and saved in `assets/voices/`; every line is cloned
  from it, which keeps a voice and its pacing consistent from quote to
  quote. VoxCPM2 sometimes runs sentences together whatever the
  punctuation, so sentence breaks shorter than 0.4 s are widened with
  silence, placed by Whisper's word timings (user, 2026-12-20).
  Voices are invented from descriptions, never cloned from a
  real person. Everything about voices (method, measurements, server
  API) is in `design/voices.md`; keep it current.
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

## Toolchain

Build host is Debian forky/sid in a Docker container, headless, no audio
device, on a 64-core Threadripper with an AMD Radeon RX 6700 XT (gfx1031,
12 GB; user, 2026-12-26). The container gets the GPU through `/dev/kfd`
and `/dev/dri` with the `render` and `video` groups, and the ROCm HIP
runtime is Debian's `libamdhip64-6` (`rocminfo`, `rocm-smi`, and
`nvtop` show it; Debian gives `nvtop` `cap_perfmon`, which Docker's
capability bounding set refuses at exec, so the user cleared it with
`setcap -r`). Godot still runs under `xvfb-run -a` with Mesa software
rendering (llvmpipe for OpenGL, lavapipe for Vulkan), which its
Compatibility renderer handles. `agentic/startup_trace.py`-style timing (run
the export with `--verbose` under `stdbuf -oL`, since Godot buffers
piped output) shows where startup goes; move
`user://shader_cache` aside to time a cold start. `game/tests/load_time.gd` times loading each location's
art (`godot --path game -s res://tests/load_time.gd` under `xvfb-run`). Location renders and their light effects run Cycles on the GPU
(HIP, with HIP-RT) in the official Blender build, `RENDER_BLENDER`
(`tools/fetch_blender.sh`, 5.2.3, the same version as Debian's, checksum
pinned): Debian's Blender has the HIP backend but no precompiled GPU
kernels. `assets/blender/gpu.py` picks the device, loaded before the
scene with `--python-expr` because `lib.scene_name()` reads the first
`--python` argument (a hook passed with `--python` first renders every
scene-specific surface as the generic one); it falls back to the CPU
without a GPU, and `RENDER_DEVICE=CPU` forces it. It also sets the
location renders' quality (user, 2026-12-27): OpenImageDenoise (on the
GPU, with albedo and normal guides) over 128 samples instead of 512
undenoised, which kept the wood grain and fine patterns and cleared the
speckle and fireflies (64 and 32 samples visibly softened detail), and
no scattering bounces inside the haze (`volume_bounces` 0), which looked
the same, even at the noodle stand's dense haze. The Faraday at 512
undenoised samples took 155 s on the GPU against 245 s on the CPU,
images matching within render noise; at the current settings, about
55 s. Adding the CPU to the GPU gained nothing, and the haze is about
half of each sample's cost. Character layers and light effects were
checked after the switch: no halo at a figure's edge, no ghost where a
light goes out. Characters, portraits, and emblems stay on Debian's
Blender (`BLENDER`) on the CPU, where MPFB runs.
Screenshots from here are slow and only approximate GPU output; the
user's laptop is the real test. Godot falls back to a dummy audio
driver here, so audio is rendered offline and checked as files.

Debian packages:

- Engine: `godot` (exports use official templates; see `export-linux`)
- Art: `blender`, `imagemagick`, `optipng`, and for GPU renders
  `libamdhip64-6` (plus `rocminfo`, `rocm-smi`, `nvtop` to watch it)
- Audio: `sox`, `ffmpeg`, `python3-scipy`, `python3-numpy`,
  `python3-mido`, `fluidsynth`, `fluid-soundfont-gm`, `csound`
- Headless and diagnostics: `xvfb`, `xauth`, `mesa-vulkan-drivers`,
  `mesa-utils`, `vulkan-tools`
- Repo: `git-lfs`

### Pipeline

`make` targets (combine several in one invocation):

- `dialog`: tag and compile `assets/dialog/*.dlg`.
- `voice`: render the game's voice lines on the VoxCPM2 voice server
  (`VOXCPM_URL` in `local.mk`) into `game/audio/voice/`, through
  `tools/voxcpm_voices.py render`. Only changed lines re-render, cut
  lines are removed, and a new speaker gets a voice designed and kept
  first (`tools/voxcpm_voices.py refs --redo CHAR` redesigns one; commit
  `assets/voices/CHAR.*`). The first run sets up Whisper for auditioning
  voices (`tools/fetch_whisper.sh`). Every line is playable on the
  site's gallery page (`tools/site.py --gallery` rebuilds only
  `build/site/gallery/`, in seconds). Details and
  the server API: `design/voices.md`.
- `voice-vcref`: every voice reading one phonetically complete passage,
  under Seed-VC's 25-second reference limit, into `assets/voices/vc/`:
  the targets for converting lines the user performs (planned, user,
  2026-12-24; `design/voices.md`, "Performed takes").
- `art`: `tools/art.sh` renders each `assets/blender/<scene>.py` with
  Cycles to `build/render/` in one full run (a clean background plus one
  cropped layer per character) and exports hotspot regions and layer
  rectangles to `game/data/locations/<scene>.regions.json`; separate
  Makefile rules then finish each raw render into `game/art/bg/` with
  `tools/paint.py`. The rules are precise (user, 2026-12-20: no
  needless re-renders, and no shortcuts that could change a render):
  editing `paint.py` refinishes without rendering, retuning portraits
  never touches characters or locations, editing effects never
  re-renders, and `.SECONDARY` keeps a fresh clone (no `build/`) from
  re-rendering committed art. `make -n -W FILE` shows what an edit
  would rebuild (it does not show the steps after a grouped target,
  though real builds run them). A location always renders whole:
  rendering its background or one layer alone was tried and did not
  reproduce a full render's pixels, so a character change re-renders its
  location. Renders are nondeterministic, and that is accepted (user,
  2026-12-24): two runs of the same scene differ in a quarter to two
  fifths of their pixels, faintly, mostly through the world haze and a
  little through Embree's parallel BVH build. So a "no-op" pipeline
  change cannot be checked pixel for pixel: compare old and new against
  two runs of the same code, and keep the committed art when they match.
  `LOOK` (Makefile, default
  `textured`) picks the finish: `textured` applies the CC0 materials
  and only grades the render (`paint.py --photo`, 128 samples,
  denoised); `painted` is the older painterly pass (384
  samples). Switching `LOOK` re-renders every location (a stamp in
  `build/`). About a minute per scene at 1440p on the GPU (all twelve
  locations and their effects: 19 minutes, most of it the effects'
  passes). Use
  `RES=1280x720 SAMPLES=48` for quick layout checks. A hotspot's screen
  rect covers only the part of its box the camera sees, and the export
  fails if any hotspot is out of view or too small to click, so a
  layout change cannot strand the player (an exit nobody can click).
  Building a scene with `--no-render --hotspots PATH` checks this in
  seconds. Blender exits 0 when a script raises unless given
  `--python-exit-code 1`; every pipeline call passes it. A Cycles render
  already uses all 128 threads, so renders run serially (user,
  2026-12-20): every Blender call in the pipeline goes through
  `tools/render_queue.sh`, a lock on `build/blender.lock`, and waits its
  turn at full width. Four renders side by side under `make -j4` drove
  the load average to 450, and capping each to a share of the threads
  would leave the last one clamped once the others finish. `make -j`
  still helps: the paint pass runs outside the queue, overlapping the
  next render. The queue serves the GPU the same way: one render holds
  the card at a time. With location renders on the GPU, the CPU stays
  mostly free during a batch, but avoid starting other heavy work (Godot
  screenshots, the simulator) during a long CPU render batch (characters,
  or `RENDER_DEVICE=CPU`). Start long renders in the background and wait for the
  notification; never poll them with a foreground sleep loop.
  Movable props (chairs, stools, bottles, papers, stacked crates, hung
  frames) are built inside `with lib.prop(seed, ...)`, which sets the
  whole group a little off true, deterministically; fixed fittings
  (racks, pods, counters) are built outside it and stay square.
  Shared scene parts live in `assets/blender/parts/` (a scene imports
  one with `from parts import X`): `sunny_logo`, SUNNY's sun from its
  portrait, on its screens and signs. The Makefile re-renders, and
  `fx.sh` re-keys, exactly the scenes that import a changed part; keep
  parts out of `lib.py`, which every scene depends on.
- `fx`: scene effects, `tools/fx.sh SCENE` per location. Effects are
  declared in `assets/fx/SCENE.json`, by the Blender object names the
  scene script gives: `light` (a group of emitters and lights that
  flickers, buzzes, breathes, blinks, or wavers), `points` (LEDs, ring
  lamps), `screen` (quads with a canvas shader: snow, scan, crawl,
  flicker, wipe, pulse, spin, sweep, rain of glyphs, fill, which
  relights a lamp in another color, and picture, an image as a bad
  signal; `allow_hidden` keeps a screen whose center is covered by text
  printed on it), `shimmer` (wet ground), `steam`, and `spots`
  (mirror-ball reflections ray cast from the ball). An effect with
  `"when": FLAG` (or `"!FLAG"`, or several separated by spaces, all of
  which must hold) shows only while those story flags hold, checked
  every frame, so a scene changes the moment a conversation sets them:
  the data center's turnstile light turns green once SUNNY lets the
  player in (`dc_inside`), and the copy's glitched face is on the
  Faraday's television between the duel and the decision
  (`"act2_done !copy_decided"`, the picture `@copy`).
  `assets/blender/fx.py` runs after the scene script (`--no-render`, so
  it applies the textures itself) and projects every position and quad
  through the camera. For a light group it turns the group dark (emitters
  at zero strength, copying a material other objects share; lights
  hidden) and renders only the crop its light lands in (the declared
  world box, projected and padded), at the background's seed, RES,
  SAMPLES, and LOOK, with the clean background's view layer.
  `tools/fx_finish.py` pastes that crop into a copy of
  `build/render/SCENE.png`, finishes the whole frame as `art.sh` does
  (so bloom matches), and subtracts it from the shipped background:
  the difference, smoothed of the off render's own noise, is the group's
  light, spill and bloom included (`game/art/fx/SCENE.ID.png`). The game
  draws it over the background with a subtractive blend and varies how
  much it takes away, so the light dims or goes out along with its glow
  on walls and floor; at zero the scene is exactly the background. It
  also writes `game/data/locations/SCENE.fx.json`. The Blender calls go
  through the render queue; a scene with light groups takes a few
  minutes. Changing only an effect's `style`, `params`, or `over` skips
  Blender (`fx.sh` keys the pass on everything else) and takes seconds.
  `fx` depends on the background, never the reverse: editing
  effects never re-renders a location. Check a group with
  `--fx=off`/`--fx=full` (or `--action=fx:off`) screenshots, which hold
  every light group dark or as rendered; `--fx=none` builds no effects.
- Gallery: `build/site/gallery/index.html` (see `site`), the game as it
  ships: every location with its characters, the street map with every
  place known, and the portraits (`tools/shipped_gallery.py`), then the
  music and every voiced line (`tools/voice_gallery.py`). `tools/site.py
  --gallery` rebuilds only it, in seconds, from game art plus one map
  screenshot.
- Textures: the textured look
  (`CHIBA_TEXTURES`) gives every material a treatment from `SURFACES` in
  `assets/blender/surfaces.py`: a Poly Haven CC0 set at true scale with
  height-map bump, or a procedural finish; `tools/fetch_textures.py`
  downloads the sets it names and checks every map against
  `assets/textures.sha256` (user, 2026-12-27), so a set Poly Haven
  changes stops the fetch instead of quietly changing the renders; a new
  set's checksums are recorded on its first fetch (commit the file), and
  `--update SET` accepts a change on purpose. Check new materials with a render: an
  unlisted name falls through to the matte procedural finish. Each
  render lists the materials it treated in its regions file
  (`materials`), and `tools/surface_stamp.py`, run as the Makefile
  starts, keeps one stamp per scene, `build/surfaces/SCENE.json`, of
  those materials' treatments: renders and effects depend on the stamp,
  so editing an entry re-renders only the scenes it changes (user,
  2026-12-24). Keep `surfaces.py` free of anything else.
- `characters`: build MakeHuman characters from
  `assets/characters/*.json` (`tools/character.sh`, `character.py`, into
  `build/characters/ID.blend`), render each dialog portrait from that
  `.blend` (`tools/portrait.sh`, `portrait.py`, the camera and lights),
  and paint it (about 15 seconds each). Needs `tools/fetch_mpfb.sh` run
  once. See `design/characters.md`.
- `audio`: synthesize music and effects (`tools/audio.py`; `tools/audio.py
  game/audio sfx` does effects only, and `tools/audio.py game/audio NAME`
  one location loop). Every location has its own loop
  (`LOCATION_MUSIC`, set as `music` in its location file): where music
  would really be playing it is that music (pachinko parlor jingle,
  "Last Ferry" as a karaoke backing track at Encore, hold music on the
  call center floor, a radio ballad on Gonda's cart, lobby muzak at the
  auction house, wellness music at KCF, jazz at the Faraday); elsewhere
  it scores the place (the Starlight's 3 a.m. hallway, the depot's
  sleepers, the clinic's washers, the data center's fans, the harbor at
  night). Every tune is written in `tools/audio.py`, for this game.
- `import`: Godot headless import, needed after adding assets.
- `export-linux`: standalone release build in `build/export/linux/`
  (`chiba-city.x86_64` plus `chiba-city.pck`; copy both), using Godot's
  official templates, which `tools/fetch_godot_templates.sh` downloads
  (checksum verified) into `cache/godot-templates/` on first use. They
  depend only on glibc. Debian's templates link against sid's own
  shared libraries (Embree, Recast, ENet, OpenXR, libturbojpeg 3) and
  failed to run on the user's laptop. The exported binary takes the
  same test arguments, so `tools/shots.sh`-style checks work on it too.
- Versions (user, 2026-12-22): `release.json` holds the version
  (MAJOR.MINOR, bumped by hand, with `build` set back to 0), the build
  number, the Android version code, and the fingerprint of the last
  build's game. Every export runs `tools/release.py stamp`, which
  fingerprints `game/` as it stands (git's tree hash, made in a
  throwaway index, so committing the exported contents changes nothing)
  and makes a new build only when the game changed: commits to the site
  or tools never bump it, and every export of one game shares one
  number. The export presets are a committed template,
  `game/export_presets.in.cfg`, with `@VERSION@`, `@WINDOWS_VERSION@`,
  and `@CODE@` where the build goes; each stamp writes the project's
  `export_presets.cfg` from it (the .exe's version resource, Android's
  versionName and version code) and `game/data/build.json` (the
  "PROTOTYPE 0.1.N // work in progress" line at the bottom of Settings),
  both git-ignored. (The editor ignores
  `override.cfg`, so a project-setting override never reached the
  exporters.) Edit presets in the template; a fresh clone has no
  `export_presets.cfg` until an export writes one. Android's version
  code rises with every build and never resets. The site's file names
  and the Steam build description use the build too. Commit
  `release.json` after an export that bumped it, then run
  `tools/release.py tag`, which tags that commit `vVERSION.BUILD`
  (annotated; from v0.1.15 on, user, 2026-12-27) once HEAD's `game/` is
  the very tree the build fingerprinted, and never moves an existing tag.
  The user pushes tags (`git push origin vVERSION.BUILD`).
- `export-windows`: the 64-bit Windows build in `build/export/windows/`
  (`chiba-city.exe` plus `chiba-city.pck`), from the official template:
  the folder a zip ships. Godot writes the icon and version resources
  (product Chiba City Fork, company Saturnian Press) into the .exe
  itself, without rcedit. Unsigned, so SmartScreen asks first. Wine is
  not installable on this Debian (forky/sid), so it cannot run here;
  0.1.3 ran well on the user's Windows machine (2026-12-22).
- `export-steam`: the Steam builds (`design/steam.md`), Windows and Linux
  from GodotSteam's export templates (`tools/fetch_godotsteam.sh`,
  Steamworks compiled into the engine; only copied, never run here) with
  the custom feature `steam`, beside Valve's Steamworks runtime, in
  `build/export/steam-windows/` and `steam-linux/`, plus the SteamPipe
  upload script `build/steam/app_build.vdf` (`tools/steam_build.py`).
  `game/scripts/steam.gd` (autoload `Steamworks`) wakes only there: it
  unlocks the achievements of `game/data/steam.json` from flags, and
  `make sim` fails if one cannot be earned. Each achievement's name,
  description, two icons, and whether it is hidden are set on the
  Steamworks site; the icons (256x256, achieved and `_locked`) come from
  `tools/achievement_icons.py`, cut from the game's art, into
  `game/art/achievements/`. Every other build keeps the same achievements
  itself (user, 2026-12-24; autoload `Achievements`,
  `game/scripts/achievements.gd`): earned once for every save in
  `user://achievements.json`, announced by a notice sliding in at the top
  right (street test action `achievement:ID`; loading a save records what
  it earned unannounced; screenshot runs record nothing), and listed on
  an Achievements screen from the pause menu (`achievements_panel.gd`, street
  test action `achievements`), hidden ones as "Hidden achievement" until
  earned. Collections (`Game.check_collections()`) and being traced or
  flatlined are flags too (`design/steam.md`). Cloud saves are Steam
  Auto-Cloud on the save folder, no code. Valve's runtime stays in
  `cache/`, never in the repo; never enable Steam's DRM wrapper, which
  CC BY-SA 4.0 forbids.
- `licenses`: the license texts every build carries. `game/licenses/`
  (copied from `LICENSE`, `LICENSE-ASSETS`, `assets/CREDITS.md`, and the
  fonts' `OFL.txt`; committed, packed by the presets' `licenses/*`
  filter) feeds the in-game Licenses screen (Settings, LICENSES;
  `game/scripts/licenses_panel.gd`), which also shows the Godot
  Engine's license and its bundled components' notices straight from the
  running engine (`licenses.gd`, `Engine.get_license_text()` and
  friends). The desktop exports copy those texts, plus the engine's
  notices written by `tools/godot_licenses.gd`
  (`build/licenses/GODOT-LICENSES.txt`), into `LICENSES/` beside the
  game, and the site's archives include it.
- `site`: the game's website in `build/site/` (`tools/site.py`, from
  `site/index.html` and `site/style.css`), to upload as is to
  https://saturnianpress.com/chiba-city-fork/ (every link is relative):
  the game's fonts and palette, the corridor as backdrop (cropped to
  the top of its doorway) with the copy's glitch over it every 15
  seconds, give or take 4 (none for reduced motion; user, 2026-12-23),
  screenshots from `build/shots/`, an AI disclosure, and a download per
  export present in `build/export/` (Linux tar.gz, Windows zip, Android
  APK) with `SHA256SUMS.txt`. It names nothing that needs the game to
  make sense, such as SUNNY (user, 2026-12-22). For a release, build
  the exports and screenshots first. It also builds `gallery/`, which
  nothing links to (user, 2026-12-22): the art of
  `tools/shipped_gallery.py` and the audio of `tools/voice_gallery.py`
  on one page (each module's `sections()`; neither writes a page of its
  own), with copies of the files they show, about 50 MB. It spoils the
  whole story.
- `export-android`: a signed release APK for arm64 phones,
  `build/export/android/chiba-city.apk`, sideloaded by copying it to the
  phone. Without root or Google's SDK installer: Godot's official
  Android template (`fetch_godot_templates.sh`), Debian's apksigner
  unpacked into `cache/android-sdk/` with a placeholder adb
  (`tools/fetch_android_tools.sh`), the system JDK (OpenJDK 25 works),
  and a release key, `keys/android-release.keystore`, whose password is
  in `local.mk` (`tools/android_keystore.sh`; both git-ignored). Android
  installs updates only over the same key, and uninstalling loses the
  saves, so the user backs up both. It exports a staged copy,
  `build/android/game/`, whose location art is resized to 1920x1080
  (`tools/android_stage.sh`; the desktop build keeps 2560x1440), from
  `ANDROID_SRC` (default `game`; a clean checkout's `game/` builds a
  release without uncommitted work). Godot reads the SDK path only from
  editor settings, so the export uses its own settings directory.
  `--mobile --resolution 2400x1080` screenshots preview the phone build
  on the desktop; the street's `touch:X,Y,X2,Y2,HOLD` test action
  sends a real press, move, and release (also `swipe:1`, `longpress`,
  and `back`).
- `shots`: screenshots of key game states into `build/shots/` via
  `tools/shots.sh`; check them, and the `.err` files, after changes.
  `ONLY=regex tools/shots.sh` runs a subset.
- `test`: headless checks of each ICE's rule, every era's typical
  purchases winning its fights, and the starting deck losing every fight
  after the opening (`game/tests/combat_test.gd`); run after any combat
  or ICE change.
- `difficulty`: `tools/difficulty.py` runs one Godot per target in
  parallel (`game/tests/difficulty_test.gd`, `difficulty.gd`): each ICE
  against the starting deck, the previous era's purchases, and its own
  era's typical purchases (`game/tests/eras.json`), autopilot to beam
  search, then searches down from those purchases for the cheapest sets
  that still win. It writes `game/tests/difficulty.json` for `sim`, and
  fails if the starting deck wins a fight after the opening or no set
  within the era's budget wins a required fight. The table is in
  `design/combat.md` ("Difficulty by progression"). Run after any change
  to `ice.json`, `programs.json`, `shops.json`, `combat.gd`, or
  `eras.json`; `sim` refuses stale results. Each target runs as three
  parallel parts (the base measurements and the two cheapest-set
  searches, `difficulty_test.gd --part`), and each part's result is
  cached in `build/difficulty/cache/`, keyed on the shared rule files and
  that target's own ICE entries, so tuning one ICE re-measures only its
  fight and an unchanged re-run takes a second (`--fresh` ignores the
  cache). Copying a fight skips its setup (`Combat.new()` with no target),
  the beam scores each position once, and repeated measurements are
  memoized; a full fresh run took 14 minutes (2026-12-22, down from 40),
  with results identical to the old analyzer's. Start it in the
  background. `tools/difficulty.py --only=TARGET,...` measures some
  targets without writing the file.
  A script error leaves headless Godot idling, so each target has a
  timeout.
- `sim`: `tools/simulate.py` plays the story from the game's own data
  (compiled dialog, locations, map, ICE, shops, items) with the game's
  rules: a best-first solver proves the ending reachable, and adversarial
  random playthroughs (wasting money, giving items away, settling things
  early) check the ending stays reachable from every state they reach.
  Random play rarely gets everywhere, so ten more playthroughs start from
  each repeatable job place, at a state the solver finds where the job's
  run is first assigned there (`directed`), and a place no state assigns
  is reported.
  It tracks what the player buys (`bought_ID`, `program_ID`, and its own
  `upgrade_ID_LEVEL` flags) and wins a fight only if those cover a
  winning set from `make difficulty`; otherwise the fight is lost, with
  the trace fine. Juno's repeatable parking job lets it grind for money
  up to the dearest price in the game. It clicks only hotspots whose
  screen rect (from the regions files) is big enough to click, and fails
  on any that are not. It also reports
  conversations that cannot end and unreachable content,
  and fails if a visible choice names something the player has not
  learned yet (its `KNOWLEDGE` table maps each concept's text pattern
  to the flags that teach it; extend it when dialog adds a new name).
  It reads the starting location, dialog commands, and computed flag
  prefixes from the game scripts and refuses to run if they no longer
  match what it models. Run after every dialog change; `--exhaustive`
  enumerates every state but does not scale to the whole game.
  Within a run it caches successors by state and stops any search that
  reaches a state an earlier search proved can reach the ending, and
  it runs the playthroughs in one worker process per core (`--jobs=N`;
  each playthrough has its own seed, so results do not depend on the
  worker count). Single-threaded and without the caches it took 77
  minutes (2026-12-22). Conclusions are not kept between runs: whether
  a state can reach the ending depends on every location's dialog, so
  a small edit anywhere can change any of them.

Scenes accept test arguments after `--` (see `game/scripts/game.gd`):
`--scene=street|cyberspace`, `--target=ICE`, `--location=ID`,
`--flags=a,b`, `--parts=ID,...` (deck parts, installed as if bought),
`--portrait=N`, `--money=N`, `--programs=ID:LEVEL,...`,
`--loadout=ID,...`, `--action=...` (handled by each scene's
`test_action`; street has pause, settings, deck, jack:TARGET, goto:ID,
hover:ID, talk:ID, regions, fx:MODE, flatline (as if a run from here
flatlined), and dump), `--fx=off|full|none`,
`--shot=PATH`, `--wait=S`, `--delay=S`, `--save`.

### Gotchas

- Debian's Blender lacks OpenImageDenoise; the painted look hides noise
  and the textured look renders more samples.
  Its `bl_pkg` addon prints a harmless `cattrs` traceback.
- Blender text objects face the opposite way from boxes; use
  `lib.text_rot()` and `lib.facing_rot()`.
- An object can carry its rotation in its mesh (its transform applied),
  so its `bound_box` is the world-aligned box around it, not its shape:
  `fx.py` reads a screen's face from the mesh's own largest face toward
  the camera. The auction terminal's tilted screen projected as an
  upright rectangle, and its text crawled level and off the glass,
  until it did.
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
assets/          asset sources: blender/ scenes (portraits/ for emblems,
                 fx.py for scene effects), fx/ effect declarations,
                 characters/ specs, dialog/ scripts, voices/ (reference
                 voice clips), fonts/, CREDITS.md
game/            Godot project: scripts/, scenes/, shaders/, data/, art/
                 (bg/, fx/, portraits/), audio/ (voice/ for dialog), fonts/
tools/           pipeline: dialog.py, voxcpm_voices.py, voice_gallery.py,
                 paint.py, audio.py, art.sh, fx.sh, fx_finish.py,
                 character.sh, fetch_*.sh, shipped_gallery.py, shots.sh,
                 simulate.py, android_stage.sh, android_keystore.sh,
                 site.py, godot_licenses.gd, fetch_godotsteam.sh,
                 steam_build.py, release.py
release.json     the version, build number, and Android version code
site/            the game's website: index.html template and style.css
build/           render intermediates and screenshots (git-ignored)
keys/            the APK signing key (git-ignored; back it up)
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
