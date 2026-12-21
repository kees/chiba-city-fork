# SPDX-License-Identifier: Apache-2.0
# Asset pipeline and helpers. Put machine-specific settings, such as
# server URLs, in local.mk (git-ignored).
-include local.mk

GODOT ?= godot
BLENDER ?= blender
PYTHON ?= python3
RES ?= 2560x1440
# The locations' finish (tools/art.sh): textured (photographic, CC0
# materials) or painted. With no brush strokes to hide render noise, the
# textured look needs more samples.
LOOK ?= textured
SAMPLES ?= $(if $(filter textured,$(LOOK)),512,384)
# Changes whenever LOOK does, so switching looks re-renders every location.
LOOK_STAMP := build/look.$(LOOK)
$(shell mkdir -p build; [ -e $(LOOK_STAMP) ] || { rm -f build/look.*; touch $(LOOK_STAMP); })

SCENES := $(filter-out lib character fx,$(basename $(notdir $(wildcard assets/blender/*.py))))
BACKGROUNDS := $(SCENES:%=game/art/bg/%.png)
CHARACTERS := $(basename $(notdir $(wildcard assets/characters/*.json)))
EMBLEMS := $(basename $(notdir $(wildcard assets/blender/portraits/*.py)))
PORTRAITS := $(CHARACTERS:%=game/art/portraits/%.png) $(EMBLEMS:%=game/art/portraits/%.png)
DIALOG_SRC := $(wildcard assets/dialog/*.dlg) assets/dialog/cast.json

FX := $(patsubst assets/fx/%.json,game/data/locations/%.fx.json,$(wildcard assets/fx/*.json))

.PHONY: all dialog voice art fx characters audio import run export-linux shots graph sim test check clean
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

art: $(BACKGROUNDS) game/art/splash.png

# The boot splash, shown while the engine starts: the title screen's look.
SPLASH_FONT := game/fonts/chakrapetch/ChakraPetch-SemiBold.ttf
MONO_FONT := game/fonts/sharetechmono/ShareTechMono-Regular.ttf
# Not a prerequisite on the background: make would re-render it whenever
# a scene script changes. Rebuild with `make -B game/art/splash.png`.
game/art/splash.png: $(SPLASH_FONT) $(MONO_FONT)
	magick game/art/bg/hotel_corridor.png -resize 1920x1080^ -gravity center -extent 1920x1080 \
		-fill '#05070c' -colorize 62% \
		-gravity west -font $(SPLASH_FONT) -pointsize 132 -fill '#e6edf3' \
		-annotate +140-40 'CHIBA CITY' \
		-font $(MONO_FONT) -pointsize 30 -fill '#33d9ff' \
		-annotate +146+70 'LOADING' $@
	optipng -quiet $@

# Scene effects (tools/fx.sh): each location's effects, declared in
# assets/fx/SCENE.json, projected from its scene; light groups are
# rendered dark in a crop (through the render queue) and finished into
# game/art/fx/SCENE.ID.png, what the game subtracts to dim them. Built
# from the background, never the other way around: a new background
# rebuilds its effects, but editing effects never re-renders a scene.
fx: $(FX)

game/data/locations/%.fx.json: assets/fx/%.json assets/blender/fx.py tools/fx.sh \
		tools/fx_finish.py tools/paint.py game/art/bg/%.png
	RES=$(RES) SAMPLES=$(SAMPLES) LOOK=$(LOOK) BLENDER=$(BLENDER) tools/fx.sh $*

characters: $(PORTRAITS)

# Each location renders a background plus one layer per character it places
# with lib.add_character(), so it depends on those characters' .blend files.
# Blender runs one at a time at full width, whatever make's -j: every
# call waits its turn on a render queue (tools/render_queue.sh). The
# paint pass runs outside the queue, so make -j still overlaps it with
# the next render.
game/art/bg/%.png: assets/blender/%.py assets/blender/lib.py tools/paint.py tools/art.sh $(LOOK_STAMP)
	RES=$(RES) SAMPLES=$(SAMPLES) LOOK=$(LOOK) BLENDER=$(BLENDER) tools/art.sh $*
scene_chars = $(shell grep -oP 'add_character[^"]*"\K[a-z0-9_]+' assets/blender/$(1).py)
$(foreach s,$(SCENES),$(eval game/art/bg/$(s).png: \
	$(patsubst %,build/characters/%.blend,$(call scene_chars,$(s)))))

# Characters need MPFB and the CC0 MakeHuman assets: tools/fetch_mpfb.sh.
build/characters/%.blend: assets/characters/%.json assets/blender/character.py assets/blender/lib.py
	BLENDER=$(BLENDER) tools/character.sh $*

# Radius 4 keeps eyes legible; larger radii smear them into dark blots.
game/art/portraits/%.png: build/characters/%.blend tools/paint.py
	@mkdir -p game/art/portraits
	$(PYTHON) tools/paint.py --radius 4 build/characters/$*.portrait.png $@.tmp.png
	magick $@.tmp.png -resize 480x600 $@ && rm $@.tmp.png

# Portraits for speakers without a body (SUNNY), modeled directly.
game/art/portraits/%.png: assets/blender/portraits/%.py assets/blender/lib.py tools/paint.py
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
cache/godot-templates/linux_release.x86_64:
	tools/fetch_godot_templates.sh

export-linux: import cache/godot-templates/linux_release.x86_64
	@mkdir -p build/export/linux
	$(GODOT) --headless --path game --export-release Linux \
		../build/export/linux/chiba-city.x86_64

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

check:
	@! git grep -nI '[[:space:]]$$' -- ':!*.import' ':!*/OFL.txt' || { echo "trailing whitespace"; exit 1; }
	@echo "ok"

clean:
	rm -rf build game/.godot
