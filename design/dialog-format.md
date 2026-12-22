# Dialog format

Dialog lives in `assets/dialog/*.dlg`, one file per location or
character. `make dialog` tags new lines with IDs and compiles every file
to `game/data/dialog/*.json`. `make voice` then renders voice lines
(VoxCPM2) for every voiced speaker.

## Syntax

```
# A comment.
=== node_name                      a conversation entry point
speaker: Spoken line. #id:file.1a2b3c
: Narration has an empty speaker and is never voiced.
* Choice text #id:file.4d5e6f      choices; consecutive "*" lines form one menu
    speaker: Indented lines run when this choice is picked.
    -> other_node                  jump; "-> END" ends the conversation
* [flag] Shown only if flag is set
* [!flag] Shown only if flag is clear
if flag                            also "if !flag"
    speaker: Conditional block.
else
    speaker: Otherwise.
$ set flag                         a command (see below)
$ jack_in housing_registry
```

Commands: `set FLAG`, `clear FLAG`, `money N` (N may be negative),
`give ITEM`, `take ITEM` (items in `game/data/items.json`, held as flags
named `item_ID`), `note ID` (knowledge, for the notebook), `program
ID`, `deck STAT N`, `shop ID`, `map`, `goto LOCATION`, `jack_in TARGET`,
`job JOB` (assign a repeatable job's next run to a random place,
`game/data/jobs.json`; it sets `JOB_at_LOCATION`, which opens that
place's jack, and `JOB_active`, until the run is won), and `ending`.

Indent with four spaces. When a choice's block ends without a jump, the
conversation continues after the menu. When a node ends without a jump,
the conversation ends.

## Line IDs

Every spoken line and choice carries `#id:<file>.<hex>`. `tools/dialog.py
tag` adds missing IDs; `build` refuses untagged lines. Never edit or reuse
an ID: voice files, and later translations, are keyed by it. Changing a
line's text keeps its ID and regenerates its voice.

## The player in text

- `{name}` is the player's chosen name. A voiced line may not contain
  it; the build fails if one does. Rephrase so the voice never needs it.
- Pronoun tokens: `{they} {them} {their} {theirs} {themself}`,
  capitalized forms such as `{They}`, and agreement helpers `{is}`
  (is/are), `{was}` (was/were), `{has}` (has/have), `{s}` and `{es}`
  (verb endings). Example: `{They} {has} been informed of {their}
  options.` Voiced lines with pronoun tokens get one recording per
  pronoun set.
- `{job_JOB}` is where a repeatable job's current run is assigned (the
  place's `where` in `game/data/jobs.json`). It changes from run to run,
  so only narration and notebook text may use it.

## Knowledge

What the player learns is kept in their notebook, shown in game as
KNOWLEDGE. `game/data/notes.json` lists each piece of knowledge by id:
`topic`, `title`, `text`, and optionally `when`, a story flag that also
teaches it. Dialog records knowledge with `$ note ID` right after the
line that reveals it, so the notebook holds trivia and rumors as well
as plot. Learned knowledge is the flag `note_ID`, and knowledge is a
key: a condition can test one entry, or a combination (`* [note_a]
[note_b] ...`), to open an option only a player who pieced things
together sees. Knowledge carried by a story flag is set with it, so
either name works. The build rejects conditions on knowledge that does
not exist, the progression simulator models it like any flag (so its
solvability checks cover what it gates) and reports knowledge no
playthrough can learn, and the dependency chart shows knowledge that
opens something.

Places work the same way. Every location on the street map has a Places
entry (`place_ID`, learned through `when` from the flag the dialog sets
when someone first mentions it), and the map shows a place only once its
entry is learned (`"show_if": "note_place_ID"` in `game/data/map.json`).
The player never finds a place on the map that the notebook cannot
explain. The Kanshin Customer Futures entry is learned at the harbor,
but the map adds the place only once the copy is decided, for the
finale.

## Speakers

`assets/dialog/cast.json` lists each speaker's display name, color,
portrait, and effect chain (`fx`: `panel` for SUNNY's speakers, `copy`
for the copy's synthetic voice). A speaker with a `voice_description` is
voiced: a prose description of how the voice should sound (age, timbre,
pace, accent, emotional color, and how it changes under pressure), from
which VoxCPM2 designs the character's reference voice. Describe the
character's voice in its own terms; never name or imitate a real
person. When an effect chain does the processing, an optional
`voice_design` gives the plain voice to generate
(`tools/voxcpm_voices.py` prefers it), so the sound is not processed
twice. How voices are made and rendered: `design/voices.md`.
