# SPDX-License-Identifier: Apache-2.0
# Asset pipeline and helpers. Put machine-specific settings, such as
# KOKORO_URL, in local.mk (git-ignored).
-include local.mk

GODOT ?= godot
BLENDER ?= blender
PYTHON ?= python3
RES ?= 2560x1440
SAMPLES ?= 384
export KOKORO_URL

SCENES := $(filter-out lib,$(basename $(notdir $(wildcard assets/blender/*.py))))
BACKGROUNDS := $(SCENES:%=game/art/bg/%.png)
DIALOG_SRC := $(wildcard assets/dialog/*.dlg) assets/dialog/cast.json

.PHONY: all dialog voice art audio import run shots check clean
all: dialog art audio import

dialog: $(DIALOG_SRC) tools/dialog.py
	$(PYTHON) tools/dialog.py tag
	$(PYTHON) tools/dialog.py build

voice: dialog tools/voice.py
	$(PYTHON) tools/voice.py

art: $(BACKGROUNDS)

build/render/%.png: assets/blender/%.py assets/blender/lib.py
	@mkdir -p build/render
	$(BLENDER) -b --factory-startup --python $< -- --out $@ \
		--hotspots game/data/locations/$*.regions.json \
		--res $(RES) --samples $(SAMPLES) > build/render/$*.log 2>&1 \
		|| { tail -20 build/render/$*.log; exit 1; }

game/art/bg/%.png: build/render/%.png tools/paint.py
	@mkdir -p game/art/bg
	$(PYTHON) tools/paint.py $< $@

audio: tools/audio.py
	$(PYTHON) tools/audio.py game/audio

import:
	$(GODOT) --headless --path game --import

run:
	$(GODOT) --path game

shots:
	tools/shots.sh

check:
	@! git grep -nI '[[:space:]]$$' -- ':!*.import' || { echo "trailing whitespace"; exit 1; }
	@echo "ok"

clean:
	rm -rf build game/.godot
