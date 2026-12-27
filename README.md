# Chiba City Fork

*Your backup woke up without you.*

![The Starlight Capsule Inn, floor nine](game/art/bg/hotel_corridor.png)

Chiba City Fork is a free, original cyberpunk adventure and role-playing
game: a point-and-click street adventure in one world, and turn-based
duels against ICE in the other, cyberspace. It is made in the spirit of
the late-1980s games that put the two side by side, with its own story,
characters, city, and rules.

Fourteen months ago you paid a company called Second Wind to back up your
mind. Second Wind went bankrupt, its customers were sold at auction in one
lot, and somebody switched yours on. Now your copy has your passwords,
your lease, and a newer identity certificate than you do.

- **The street:** point and click through Chiba in the rain, a capsule
  hotel, a pachinko parlor with a prize window that sells software, a
  noodle stand under the expressway, a karaoke bar, a repossession depot.
  Every line is voiced, except yours.
- **Cyberspace:** a real-time 3D world for turn-based fights that read
  like chess: three cycles a turn, a deck with limited memory, and
  programs you buy, upgrade, and pull from the ICE you break.
- **The copy:** it is you, fourteen months ago, and it has been very busy.

This is a prototype: playable from start to finish, still being tuned.

## Play

Builds for Linux, Windows, and Android are at
<https://saturnianpress.com/chiba-city-fork/>. They are unsigned, so
Windows asks before running one, and Android has to be allowed to
install it.

To run it from this repository instead, you need only
[Godot 4.6](https://godotengine.org/) and [Git LFS](https://git-lfs.com/)
(images, audio, and fonts live in LFS). Everything the game needs,
rendered art and voice recordings included, is committed, so no other
tool is required:

```sh
git lfs install
git clone https://github.com/kees/chiba-city-fork.git
cd chiba-city-fork
godot --path game
```

## Spoilers

`design/` holds the whole story, every puzzle, and every ending, and the
dialog scripts in `assets/dialog/` are the game's entire script. Play
first if you mind.

## How it is made

Nearly everything is generated from source in this repository by scripts,
and `make` runs every pipeline:

| What | Source | Made by |
|---|---|---|
| Locations (2D scenes, rendered) | `assets/blender/*.py`, Blender scenes as code | `make art`: Blender's Cycles, with CC0 photographed materials from Poly Haven |
| Light effects in the scenes | `assets/fx/*.json` | `make fx`: each light rendered off and subtracted, so it can flicker with its glow |
| Characters and portraits | `assets/characters/*.json` | `make characters`: MakeHuman people through MPFB, in Blender |
| Dialog | `assets/dialog/*.dlg` | `make dialog`: a small script language compiled to JSON (`design/dialog-format.md`) |
| Voices | the dialog, plus each character's written voice description | `make voice`: VoxCPM2, one designed voice per character, cloned line by line |
| Music and sound effects | `tools/audio.py` | `make audio`: synthesized, every tune written for this game |
| The game | `game/` | Godot 4.6 and GDScript, with the Compatibility renderer |

The street is flat and illustrated; cyberspace is real 3D. The contrast
is deliberate.

### Checks

Because the game is generated, it is also checked by machine:

- `make test`: every ICE's rule, and whole fights played with the decks a
  player has at each point of the story.
- `make difficulty`: every fight measured with three policies, up to a
  beam search, and the cheapest purchases that win it
  (`design/combat.md`, "Difficulty by progression").
- `make sim`: plays the story from the game's own data with its rules. A
  solver proves the ending reachable, and hundreds of adversarial
  playthroughs (wasting money, giving items away) prove it stays
  reachable. It also checks that no conversation can trap the player,
  that every choice names only things the player has learned, that every
  achievement can be earned, and that the player always has a goal.
- `make graph`: the puzzle dependency chart, `design/progression.svg`.

### Building everything

The build host is Debian (testing/unstable). The packages each pipeline
needs are listed in `CLAUDE.md` ("Toolchain"); most fetch their own large
inputs into `cache/` on first use (`tools/fetch_*.sh`, each verified
against a checksum). Some pieces are machine-specific:

- **Location renders** use the official Blender 5.2.3 build
  (`tools/fetch_blender.sh`), which renders on an AMD GPU through HIP
  when the ROCm runtime and the device files are available, and on the
  CPU otherwise.
- **Voices** come from a VoxCPM2 server named in `local.mk` (not
  committed); the recordings are committed, so nobody else needs one.
- **The Android build** is signed with a key in `keys/`, also not
  committed; make your own with `tools/android_keystore.sh`.

Exports: `make export-linux export-windows export-android`, and
`make site` for the website.

## Repository layout

```
game/        the Godot project: scripts/, scenes/, shaders/, data/
             (dialog, ICE, shops, items, goals), art/, audio/, fonts/
assets/      sources: blender/ scene scripts, characters/, dialog/,
             fx/ light effects, voices/ (each character's designed voice)
tools/       the pipelines and checks (Python and shell)
design/      design documents: story, combat, progression, voices,
             characters, licensing (spoilers)
site/        the website's template
Makefile     every pipeline's entry point
CLAUDE.md    the detailed project guide: decisions, toolchain, gotchas
```

`build/`, `cache/`, `keys/`, and `agentic/` are local and not committed.

## How it was made, and who made it

Chiba City Fork is made by one person and an AI. I designed what it
should be and feel like, directed it, played it, and sent back every
puzzle that cheated. Claude, Anthropic's AI model, wrote the code, shaped
the dialog, wrote the Blender scripts that build and render the scenes,
and wrote the program that composes the music. `CLAUDE.md` is the guide
it works from. The voices are VoxCPM2, each designed from a written
description and cloned from nobody.

Collaborators are welcome: if you make music, draw, build scenes, model
faces, or perform voices, and would like to replace a machine's first
draft with something a person made, write to info@saturnianpress.com.

## License

- **Code, shaders, scripts, and build tooling:**
  [Apache License 2.0](LICENSE).
- **Art, audio, writing, and level data we create** (the rendered scenes,
  portraits, voices, music, dialog, and game data):
  [CC BY-SA 4.0](LICENSE-ASSETS).
- **Third-party assets** (CC0 textures and MakeHuman assets, OFL fonts,
  and others) are listed with their licenses in
  [`assets/CREDITS.md`](assets/CREDITS.md); `design/licensing.md` explains
  what may be added.

The Godot Engine is MIT licensed; the builds carry its notices, and the
game shows every license from its Settings screen.

© Saturnian Press.
