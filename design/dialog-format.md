# Dialog format

Dialog lives in `assets/dialog/*.dlg`, one file per location or
character. `make dialog` tags new lines with IDs and compiles every file
to `game/data/dialog/*.json`. `make voice` then renders placeholder voice
lines for every voiced speaker.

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
$ set flag                         commands: set, clear, money N,
$ jack_in housing_registry         jack_in TARGET
```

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

## Speakers

`assets/dialog/cast.json` lists each speaker's display name, color, and
voice (an official Kokoro voice, speed, and effect chain). Its
`pronounce` table maps hard words to IPA for the TTS engine.

Each speaker also has a `voice_description`: a prose description of how
the voice should sound (age, timbre, pace, accent, emotional color, and
how it changes under pressure), for TTS models that take a description
instead of a preset voice. Describe the character's voice in its own
terms; never name or imitate a real person. A voice may be an even blend
of official Kokoro voices (`"af_nicole+am_echo"`, the copy's), and the
`copy` effect chain makes it sound synthetic. When an effect chain does
the processing, an optional `voice_design` gives the plain voice for
description-based TTS to generate (`tools/voxcpm_voices.py` prefers it),
so the sound is not processed twice.
