# Chiba City

An original cyberpunk adventure/RPG. It belongs to the same genre as the
late-1980s computer games that mixed a street-level adventure (talk to
people, buy gear, earn money, survive) with a second, abstract world of
cyberspace where the player jacks in with a deck, cracks ICE around
corporate databases, and eventually confronts rogue AIs.

Primary platform is Linux. Windows is a later port, so avoid anything
that would make it hard (Linux-only libraries, hardcoded paths, case
sensitivity assumptions in asset names).

## Originality rule

The project's inspiration is Interplay's *Neuromancer* (1988), but this is
not a remake and must not become one. Do not reproduce that game's or
William Gibson's novel's characters, names, plot beats, puzzles, specific
locations or businesses, dialog, screen layouts, art, or music, even
renamed. Genre mechanics are fair game (a deck with limited memory,
loadable programs, ICE of escalating strength, skill implants, a
two-world structure, money pressure, link codes or addresses for
cyberspace nodes). "Chiba City" is a real place in Japan; using it as the
setting is fine, but its contents (bars, clinics, fixers, corps) are ours.

When in doubt, invent something new rather than checking how the original
did it. Reference material in this repo covers the genre and tooling,
not the original game's walkthroughs.

## Status

Pre-production. No engine or code yet. See "Open questions" below; the
answers become entries in "Decisions."

## Proposed direction (pending confirmation)

- **Engine:** Godot 4 (MIT licensed, native Linux editor, Windows export
  from Linux with export templates, GDScript or C#). Alternatives under
  consideration: Love2D, raylib, Bevy.
- **Presentation:** hand-composed 2D scenes, one per location, with
  point-and-click hotspots, a dialog panel, and an inventory/deck HUD.
  The location count is small, so each scene can be lavishly illustrated
  rather than spread thin across a 3D world. Cyberspace is a separate
  mode with its own look: a navigable wireframe grid of nodes, possibly
  real 3D, where the contrast with the flat street scenes is part of the
  point.
- **Rationale against full 3D walk-around for the street:** much larger
  art and animation cost, more time spent walking than deciding, and a
  weaker match for a dialog- and puzzle-driven game.

## Decisions

(none yet)

## Open questions

- Presentation style: 2D scenes vs. 2.5D vs. full 3D.
- Engine and language.
- Art pipeline: who makes the art, pixel art vs. painted vs. 3D-rendered
  stills, resolution, palette.
- Story: protagonist, premise, scope (hours of play), tone.
- Combat or failure model in cyberspace: real-time, turn-based, or
  resource race.
- Audio and music sourcing.
- License for code and assets.

## Repository layout (planned)

```
CLAUDE.md        project guide (this file)
design/          game design docs: world, story, mechanics, UI
assets/          source art, audio, fonts (large binaries via git LFS?)
game/            engine project
tools/           asset pipeline and build scripts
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
