# SPDX-License-Identifier: Apache-2.0
# Asset pipeline and helpers. Put machine-specific settings, such as
# server URLs, in local.mk (git-ignored).
-include local.mk

GODOT ?= godot
# Characters, portraits, and emblems: Debian's Blender (MPFB), on the CPU.
BLENDER ?= blender
# Locations and their light effects: the official build, whose GPU kernels
# render on the AMD card (tools/fetch_blender.sh, assets/blender/gpu.py).
RENDER_BLENDER ?= cache/blender-official/blender-5.2.3-linux-x64/blender
PYTHON ?= python3
RES ?= 2560x1440
# The locations' finish (tools/art.sh): textured (photographic, CC0
# materials) or painted. Location renders are denoised (assets/blender/
# gpu.py), so the textured look needs 128 samples where it took 512
# undenoised; fewer visibly softened its detail (user, 2026-12-27).
LOOK ?= textured
SAMPLES ?= $(if $(filter textured,$(LOOK)),128,384)
# Changes whenever LOOK does, so switching looks re-renders every location.
LOOK_STAMP := build/look.$(LOOK)
$(shell mkdir -p build; [ -e $(LOOK_STAMP) ] || { rm -f build/look.*; touch $(LOOK_STAMP); })

SCENES := $(filter-out lib character portrait render fx surfaces gpu,$(basename $(notdir $(wildcard assets/blender/*.py))))
# Each location's surfaces stamp (tools/surface_stamp.py, rewritten only
# when it changes): the textured look's treatment of the scene's own
# materials (assets/blender/surfaces.py), so editing an entry re-renders
# only the scenes whose materials it changes.
surface_stamp = build/surfaces/$(1).json
$(shell $(PYTHON) tools/surface_stamp.py $(SCENES))
# Each location's characters: the ids it places with lib.add_character(),
# and the extras ("extra_..." ids) its crowds use.
scene_chars = $(sort $(shell grep -oP 'add_character[^"]*"\K[a-z0-9_]+' assets/blender/$(1).py) \
	$(shell grep -oP '"\Kextra_[a-z0-9_]+(?=")' assets/blender/$(1).py))
# Each location's layers: one per lib.add_character() and one per
# lib.add_crowd(), named by its layer id.
scene_layers = $(shell grep -oP '(add_character|add_crowd)[^"]*"\K[a-z0-9_]+' assets/blender/$(1).py)
# The shared scene parts each location imports (`from parts import X`,
# assets/blender/parts/X.py), so changing one re-renders exactly the
# locations that use it.
scene_parts = $(patsubst %,assets/blender/parts/%.py,$(shell grep -oP '^from parts import \K[a-z0-9_, ]+' assets/blender/$(1).py | tr ',' ' '))
BACKGROUNDS := $(SCENES:%=game/art/bg/%.png)
LAYERS := $(foreach s,$(SCENES),$(foreach c,$(call scene_layers,$(s)),game/art/bg/$(s).$(c).png))
REGIONS := $(SCENES:%=game/data/locations/%.regions.json)
# The finish tools/paint.py gives each raw render, by look.
FINISH := $(if $(filter textured,$(LOOK)),--photo,)
# Extras (extra_*) are built like any character but never speak, so
# they get no portrait; build/characters/%.blend covers them.
CHARACTERS := $(filter-out extra_%,$(basename $(notdir $(wildcard assets/characters/*.json))))
EMBLEMS := $(basename $(notdir $(wildcard assets/blender/portraits/*.py)))
PORTRAITS := $(CHARACTERS:%=game/art/portraits/%.png) $(EMBLEMS:%=game/art/portraits/%.png)
DIALOG_SRC := $(wildcard assets/dialog/*.dlg) assets/dialog/cast.json

FX := $(patsubst assets/fx/%.json,game/data/locations/%.fx.json,$(wildcard assets/fx/*.json))

.PHONY: all dialog voice voice-vcref art fx characters audio import run export-linux export-windows export-android export-steam licenses site shots graph sim test difficulty check clean
# Locations append character .blend files; keep them between builds.
.PRECIOUS: build/characters/%.blend
all: dialog characters art fx audio import

dialog: $(DIALOG_SRC) tools/dialog.py
	$(PYTHON) tools/dialog.py tag
	$(PYTHON) tools/dialog.py build

# The game's voices, from the VoxCPM2 voice server (VOXCPM_URL in
# local.mk): one kept voice per character, every line cloned from it.
# Only changed lines re-render. Whisper auditions new voices locally.
export VOXCPM_URL
WHISPER_PY := cache/whisper-venv/bin/python
VOICE_JOBS ?= 2
$(WHISPER_PY):
	tools/fetch_whisper.sh

voice: dialog $(WHISPER_PY)
	$(WHISPER_PY) tools/voxcpm_voices.py render --jobs=$(VOICE_JOBS)

# Every voice reading one phonetically complete passage, the targets for
# converting performed takes (assets/voices/vc/, design/voices.md).
voice-vcref: dialog $(WHISPER_PY)
	$(WHISPER_PY) tools/voxcpm_voices.py vcref

art: $(BACKGROUNDS) $(LAYERS) $(REGIONS) game/art/splash.png

# The boot splash, shown while the engine starts: the title screen's look.
SPLASH_FONT := game/fonts/chakrapetch/ChakraPetch-SemiBold.ttf
MONO_FONT := game/fonts/sharetechmono/ShareTechMono-Regular.ttf
# Not a prerequisite on the background: make would re-render it whenever
# a scene script changes. Rebuild with `make -B game/art/splash.png`.
game/art/splash.png: $(SPLASH_FONT) $(MONO_FONT)
	magick game/art/bg/hotel_corridor.png -resize 1920x1080^ -gravity center -extent 1920x1080 \
		-fill '#05070c' -colorize 62% \
		-gravity west -font $(SPLASH_FONT) -pointsize 132 -fill '#e6edf3' \
		-annotate +140-40 'CHIBA CITY FORK' \
		-font $(MONO_FONT) -pointsize 30 -fill '#33d9ff' \
		-annotate +146+70 'LOADING' $@
	optipng -quiet $@

# Scene effects (tools/fx.sh): each location's effects, declared in
# assets/fx/SCENE.json, projected from its scene; light groups are
# rendered dark in a crop (through the render queue) and finished into
# game/art/fx/SCENE.ID.png, what the game subtracts to dim them. Built
# from the background, never the other way around: a new background
# rebuilds its effects, but editing effects never re-renders a scene.
# The prerequisites are what tools/fx.sh keys its Blender pass on, the
# scene script and lib.py included: a light group's dark render is a
# render of the scene, so a change there must reach it even when the
# background itself is not re-rendered.
fx: $(FX)

game/data/locations/%.fx.json: assets/fx/%.json assets/blender/fx.py tools/fx.sh \
		tools/fx_finish.py tools/paint.py game/art/bg/%.png \
		assets/blender/%.py assets/blender/lib.py assets/blender/gpu.py | $(RENDER_BLENDER)
	RES=$(RES) SAMPLES=$(SAMPLES) LOOK=$(LOOK) BLENDER=$(RENDER_BLENDER) tools/fx.sh $*

characters: $(PORTRAITS)

# Each location renders in one full run (tools/art.sh): the clean
# background, one layer per character it places with lib.add_character()
# and per crowd of extras it places with lib.add_crowd() (so it depends
# on those characters' .blend files), and its regions
# file, all made by one recipe (a grouped target). Each raw render in
# build/render/ is then finished into game/art/bg/ by tools/paint.py, a
# separate rule, so changing the finish never re-renders. Blender runs one
# render at a time at full width, whatever make's -j: every render waits
# its turn on the render queue (tools/render_queue.sh), and make -j
# overlaps the finish with the next render. Raw renders live in build/ and
# are not committed; .SECONDARY lets a fresh clone use the committed
# finished art without re-rendering, as long as nothing it depends on has
# changed.
RENDER_DEPS := assets/blender/lib.py assets/blender/gpu.py tools/art.sh $(LOOK_STAMP)
ART_ENV = RES=$(RES) SAMPLES=$(SAMPLES) LOOK=$(LOOK) BLENDER=$(RENDER_BLENDER)

# The official Blender, fetched and verified once; order-only, so a fresh
# unpack re-renders nothing.
$(RENDER_BLENDER):
	tools/fetch_blender.sh
char_blends = $(patsubst %,build/characters/%.blend,$(call scene_chars,$(1)))
scene_renders = build/render/$(1).png game/data/locations/$(1).regions.json \
	$(foreach c,$(call scene_layers,$(1)),build/render/$(1).$(c).png)

# Before a render, the surfaces stamp it starts from is kept, with its
# date, so undoing an edit to surfaces.py later finds the render current
# (tools/surface_stamp.py).
define scene_rules
$(call scene_renders,$(1)) &: assets/blender/$(1).py $(RENDER_DEPS) $(call char_blends,$(1)) \
		$(call scene_parts,$(1)) $(call surface_stamp,$(1)) | $(RENDER_BLENDER)
	cp -p $(call surface_stamp,$(1)) build/surfaces/$(1).rendered.json
	$$(ART_ENV) tools/art.sh $(1)
game/data/locations/$(1).fx.json: $(call scene_parts,$(1)) $(call surface_stamp,$(1))
game/art/bg/$(1).png: build/render/$(1).png tools/paint.py $(LOOK_STAMP)
	$(PYTHON) tools/paint.py $(FINISH) $$< $$@
endef

define layer_rules
game/art/bg/$(1).$(2).png: build/render/$(1).$(2).png tools/paint.py $(LOOK_STAMP)
	$(PYTHON) tools/paint.py $(FINISH) --layer build/render/$(1).$(2).json $$< $$@
endef

$(foreach s,$(SCENES),$(eval $(call scene_rules,$(s))))
$(foreach s,$(SCENES),$(foreach c,$(call scene_layers,$(s)),$(eval $(call layer_rules,$(s),$(c)))))

RAW_RENDERS := $(SCENES:%=build/render/%.png) \
	$(foreach s,$(SCENES),$(foreach c,$(call scene_layers,$(s)),build/render/$(s).$(c).png)) \
	$(CHARACTERS:%=build/characters/%.portrait.png)
.SECONDARY: $(RAW_RENDERS)

# Characters need MPFB and the CC0 MakeHuman assets: tools/fetch_mpfb.sh.
# The .blend depends only on the build (character.py); the portrait is a
# separate render from it (portrait.py), so retuning portraits never
# rebuilds characters or re-renders the locations that place them.
build/characters/%.blend: assets/characters/%.json assets/blender/character.py assets/blender/lib.py
	BLENDER=$(BLENDER) tools/character.sh $*

$(CHARACTERS:%=build/characters/%.portrait.png): build/characters/%.portrait.png: \
		build/characters/%.blend assets/characters/%.json assets/blender/portrait.py \
		assets/blender/lib.py
	BLENDER=$(BLENDER) tools/portrait.sh $*

# Radius 4 keeps eyes legible; larger radii smear them into dark blots.
$(CHARACTERS:%=game/art/portraits/%.png): game/art/portraits/%.png: \
		build/characters/%.portrait.png tools/paint.py
	@mkdir -p game/art/portraits
	$(PYTHON) tools/paint.py --radius 4 $< $@.tmp.png
	magick $@.tmp.png -resize 480x600 $@ && rm $@.tmp.png

# Portraits for speakers without a body (SUNNY), modeled directly.
$(EMBLEMS:%=game/art/portraits/%.png): game/art/portraits/%.png: \
		assets/blender/portraits/%.py assets/blender/lib.py tools/paint.py
	@mkdir -p game/art/portraits build/characters
	tools/render_queue.sh $(BLENDER) -b --factory-startup --python-exit-code 1 --python $< -- --out $(CURDIR)/build/characters/$*.portrait.png \
		--res 768x960 --samples 128 > build/characters/$*.log 2>&1 \
		|| { tail -20 build/characters/$*.log; exit 1; }
	$(PYTHON) tools/paint.py --radius 6 build/characters/$*.portrait.png $@.tmp.png
	magick $@.tmp.png -resize 480x600 $@ && rm $@.tmp.png

audio: tools/audio.py
	$(PYTHON) tools/audio.py game/audio

import:
	$(GODOT) --headless --path game --import

run:
	$(GODOT) --path game

# A standalone Linux build (binary plus .pck) in build/export/linux/.
# Official, self-contained templates: Debian's link against sid's own
# shared libraries and do not run on other distributions.
cache/godot-templates/linux_release.x86_64 cache/godot-templates/windows_release_x86_64.exe:
	tools/fetch_godot_templates.sh

# The license texts every build carries (make licenses): packed into the
# game from game/licenses/ for the Licenses screen (Settings, LICENSES;
# game/scripts/licenses_panel.gd), including on phones, and copied with
# the Godot Engine's notices into LICENSES/ beside each desktop build,
# which a zip or a Steam depot ships whole. The Godot notices come from
# the engine (tools/godot_licenses.gd), as the screen shows them.
LICENSE_TEXTS := game/licenses/LICENSE.txt game/licenses/LICENSE-ASSETS.txt \
	game/licenses/CREDITS.md $(patsubst %,game/licenses/OFL-%.txt,chakrapetch ibmplexsans \
	sharetechmono notosansjp)
SHIPPED_LICENSES := $(LICENSE_TEXTS) build/licenses/GODOT-LICENSES.txt
licenses: $(SHIPPED_LICENSES)
game/licenses/LICENSE.txt: LICENSE
	@mkdir -p $(@D)
	cp $< $@
game/licenses/LICENSE-ASSETS.txt: LICENSE-ASSETS
	@mkdir -p $(@D)
	cp $< $@
game/licenses/CREDITS.md: assets/CREDITS.md
	@mkdir -p $(@D)
	cp $< $@
game/licenses/OFL-notosansjp.txt: assets/fonts/notosansjp/OFL.txt
	@mkdir -p $(@D)
	cp $< $@
game/licenses/OFL-%.txt: game/fonts/%/OFL.txt
	@mkdir -p $(@D)
	cp $< $@
# A script error leaves headless Godot idling, hence the timeout.
build/licenses/GODOT-LICENSES.txt: tools/godot_licenses.gd game/scripts/licenses.gd
	@mkdir -p $(@D)
	@rm -f $@
	timeout 120 $(GODOT) --headless --path game -s $(abspath tools/godot_licenses.gd) -- $(abspath $@)
	@test -s $@
ship_licenses = mkdir -p $(1)/LICENSES && cp $(SHIPPED_LICENSES) $(1)/LICENSES/

# Every export stamps the build (tools/release.py, release.json): the
# version and a build number that goes up only when the game's contents
# changed since the last build. The stamp writes the project's
# export_presets.cfg from export_presets.in.cfg with it (the .exe's
# version, Android's versionName and version code) and data/build.json
# (the Settings screen); both are git-ignored. Commit release.json after an
# export that bumped it.
stamp_release = $(PYTHON) tools/release.py stamp $(1)

export-linux: import cache/godot-templates/linux_release.x86_64 $(SHIPPED_LICENSES)
	@mkdir -p build/export/linux
	$(call stamp_release,game)
	$(GODOT) --headless --path game --export-release Linux \
		../build/export/linux/chiba-city.x86_64
	$(call ship_licenses,build/export/linux)

# The Steam builds (design/steam.md): Windows and Linux exported with
# GodotSteam's templates (tools/fetch_godotsteam.sh: Steamworks compiled
# into the engine; never run here, only copied) and the custom feature
# "steam", which wakes game/scripts/steam.gd, each beside Valve's
# Steamworks runtime and the licenses, in build/export/steam-windows/ and
# steam-linux/: the content of the SteamPipe depots, whose upload script
# tools/steam_build.py writes into build/steam/. For Steam only: Valve's
# runtime may not be redistributed anywhere else.
STEAM_TEMPLATES := cache/godotsteam/godotsteam.463.template.win64.exe \
	cache/godotsteam/godotsteam.463.template.x86_64
$(STEAM_TEMPLATES) &: tools/fetch_godotsteam.sh
	tools/fetch_godotsteam.sh
export-steam: import $(STEAM_TEMPLATES) $(SHIPPED_LICENSES)
	@mkdir -p build/export/steam-windows build/export/steam-linux
	$(call stamp_release,game)
	$(GODOT) --headless --path game --export-release "Windows (Steam)" \
		../build/export/steam-windows/chiba-city.exe
	$(GODOT) --headless --path game --export-release "Linux (Steam)" \
		../build/export/steam-linux/chiba-city.x86_64
	cp cache/godotsteam/steam_api64.dll build/export/steam-windows/
	cp cache/godotsteam/libsteam_api.so build/export/steam-linux/
	$(call ship_licenses,build/export/steam-windows)
	$(call ship_licenses,build/export/steam-linux)
	$(PYTHON) tools/steam_build.py

# The game's website in build/site/ (tools/site.py, from site/): upload
# it as is. Downloads come from whichever exports exist in build/export/,
# screenshots from build/shots/; build those first for a release.
site:
	$(PYTHON) tools/site.py

# The Windows build (x86_64), chiba-city.exe plus chiba-city.pck, from the
# official template: the folder a Steam depot or a zip ships. Godot writes
# the icon and version resources into the .exe itself (no rcedit).
export-windows: import cache/godot-templates/windows_release_x86_64.exe $(SHIPPED_LICENSES)
	@mkdir -p build/export/windows
	$(call stamp_release,game)
	$(GODOT) --headless --path game --export-release Windows \
		../build/export/windows/chiba-city.exe
	$(call ship_licenses,build/export/windows)

# A signed release APK for phones (arm64) in build/export/android/, from
# the official template, Debian's apksigner (tools/fetch_android_tools.sh),
# and the release key (tools/android_keystore.sh; back up keys/ and
# local.mk). It exports a staged copy of the project with location art
# at 1920x1080 (tools/android_stage.sh), from ANDROID_SRC: the working
# tree's game/ by default, or a clean checkout's. Godot reads the SDK path
# only from editor settings, so the export gets its own settings
# directory, seeded from ANDROID_HOME and JAVA_HOME.
JAVA_HOME ?= $(patsubst %/bin/java,%,$(realpath $(shell command -v java)))
ANDROID_SRC ?= game

cache/godot-templates/android_release.apk:
	tools/fetch_godot_templates.sh

cache/android-sdk:
	tools/fetch_android_tools.sh

keys/android-release.keystore:
	tools/android_keystore.sh

export-android: cache/godot-templates/android_release.apk cache/android-sdk keys/android-release.keystore \
		$(LICENSE_TEXTS)
	@test -n "$(ANDROID_KEYSTORE_PASSWORD)" || { echo "no ANDROID_KEYSTORE_PASSWORD in local.mk"; exit 1; }
	@mkdir -p build/export/android build/android/config
	tools/android_stage.sh $(ANDROID_SRC)
	$(call stamp_release,build/android/game)
	$(GODOT) --headless --path build/android/game --import
	@echo "exporting build/export/android/chiba-city.apk"   # the recipe holds the key's password
	@XDG_CONFIG_HOME=$(abspath build/android/config) \
	ANDROID_HOME=$(abspath cache/android-sdk) \
	JAVA_HOME=$(JAVA_HOME) \
	GODOT_ANDROID_KEYSTORE_RELEASE_PATH=$(abspath keys/android-release.keystore) \
	GODOT_ANDROID_KEYSTORE_RELEASE_USER=chiba \
	GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD=$(ANDROID_KEYSTORE_PASSWORD) \
	$(GODOT) --headless --path build/android/game --export-release Android \
		$(abspath build/export/android/chiba-city.apk)

shots:
	tools/shots.sh

# The puzzle dependency chart, generated from the game data.
graph: dialog tools/depgraph.py
	@mkdir -p build/graph
	$(PYTHON) tools/depgraph.py build/graph/progression.dot
	dot -Tsvg build/graph/progression.dot -o design/progression.svg

# Play every way through the story: the ending must stay reachable from
# every state adversarial playthroughs reach (tools/simulate.py).
sim: dialog
	$(PYTHON) tools/simulate.py

# Headless rule checks (game/tests/).
test:
	$(GODOT) --headless --path game --script res://tests/combat_test.gd

# Every ICE against the decks of its era (design/combat.md, "Difficulty by
# progression"), one Godot per target in parallel. Writes
# game/tests/difficulty.json, which sim reads; rerun after any change to
# ice.json, programs.json, shops.json, combat.gd, or game/tests/eras.json.
difficulty:
	GODOT=$(GODOT) $(PYTHON) tools/difficulty.py

check:
	@! git grep -nI '[[:space:]]$$' -- ':!*.import' ':!*/OFL.txt' || { echo "trailing whitespace"; exit 1; }
	@echo "ok"

clean:
	rm -rf build game/.godot
