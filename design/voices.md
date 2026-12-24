# Character voices

Every NPC line is voiced with VoxCPM2 (OpenBMB; code and weights
Apache-2.0), rendered by the user's VoxCPM2 voice server. The player is
unvoiced. Lines without a recording play as text.

## How a voice is made

1. **Describe it.** Each speaker in `assets/dialog/cast.json` has a
   `voice_description`: age, timbre, pace, accent, emotional color, and
   how it changes under pressure, in the character's own terms. Never
   name or imitate a real person. When the cast's effect chain does the
   processing (the copy, and the speaker panel for SUNNY and the
   Director), a `voice_design` gives the plain voice to generate, so the
   sound is not processed twice. The server takes at most 500
   characters of description.
2. **Design it once.** `tools/voxcpm_voices.py refs` asks the server
   for a character from that description reading a neutral calibration
   passage (two sentences with commas, so the take shows the voice's
   sentence pause), with seeds 1, 2, and 3. It keeps the take local
   Whisper transcribes most exactly, since cloning leans on the clip
   matching its transcript.
3. **Keep it.** The kept clip and the server's settings (description,
   sample text, seed, cfg, steps, and when it was kept) are saved as
   `assets/voices/CHAR.wav` and `CHAR.json` and committed. The seed
   makes the voice reproducible: the same description, sample text, and
   seed give the same take.
4. **Clone every line from it.** `tools/voxcpm_voices.py render` (or
   `make voice`) sends each whole line to the server, which clones it
   from the kept clip and its transcript, with a fixed seed so a render
   repeats. Edge silence is trimmed, the cast's effect chain (`fx`) and
   loudness normalization are applied, and the result is
   `game/audio/voice/ID.ogg` (`ID.PRONOUN.ogg` for pronoun variants).
   A manifest records what each file was made from; unchanged lines are
   skipped, cut lines removed, and a new speaker gets a voice first.

To audition or replace a voice: `tools/voxcpm_voices.py refs --redo
CHAR`, listen in `build/site/gallery/index.html` (rebuilt by
`tools/site.py --gallery`; it plays every line and each character's
reference), and commit the new `assets/voices/CHAR.*`. Changing a voice
re-renders all of that character's lines.

## What we measured

- **Consistency comes from cloning.** Three characters, four lines
  each, ECAPA speaker similarity between lines of one character: 0.82
  (worst pair 0.75) when cloned from one reference, 0.29 (worst -0.08)
  when each line was designed from the description. Word error was
  3.8% either way.
- **Pacing comes from the reference.** On the server, Kuroda's
  description designed with five seeds gave takes whose sentence pause
  ran 0.62 to 1.07 s. Lines cloned from the 0.62 s take paused a median
  0.51 s between sentences; from the 1.07 s take, 0.77 s. Rhythm and
  pauses are mostly part of the voice, so render whole lines and pick
  the reference for its delivery; never split lines. (An early CPU
  render on the build host paused only 0.14 s; that came from its
  references, not the model.)
- **But VoxCPM2 sometimes runs sentences together**, most often after a
  short first sentence ("So I see." ran into the next with no pause at
  either seed). Upstream knows (OpenBMB/VoxCPM issues 276 and 284, both
  open). Tested on the server, four lines by four voices, two seeds:
  a plain period, one or two line breaks, and a double space came out
  byte-identical (whitespace is normalized away); an ellipsis changed
  almost nothing; `[breath]` is never spoken but was erratic, a long
  pause for some lines and none for others (median 0.05 s against
  0.20 s). The pause depends on the voice and seed, not the
  punctuation. So `tools/voxcpm_voices.py` widens them (user,
  2026-12-20): forced alignment of the line's own text places each
  sentence break, and a break with less than `MIN_PAUSE` (0.4 s) of
  silence gets silence added at its quietest point between the two
  words, up to 0.4 s. Words are never moved or stretched, so the
  delivery stays the take's own; breaks already long enough are left
  alone. Raw takes are cached in `build/voice_raw/`, so tuning the
  widening reprocesses without calling the server.
- **Place breaks by forced alignment, not transcription.** The first
  version used Whisper's word timestamps. They missed a break whenever
  Whisper spelled a word its own way ("Juneau" for Juno), and they
  drifted by a tenth of a second or more, so a pause once landed after
  the "Un" of "Unofficially". Forced alignment
  (`aligned_words`: `facebook/wav2vec2-base-960h`, Apache-2.0, a CTC
  model giving letter probabilities every 20 ms, and dynamic
  programming that places the line's known letters through them) needs
  no transcription and pins word boundaries to a frame or so.
  `torchaudio`'s aligner was the first choice, but its releases stopped
  at 2.11, behind the venv's PyTorch.
- **`instructions` shortened pauses.** "Speaking at a measured pace,
  with natural pauses between sentences" cut the median to 0.36 s and
  0.52 s. Use instructions for emotion and delivery of a single line,
  sparingly.
- **Inline tags exist but are unreliable.** There is no SSML, but a
  VoxCPM2 maintainer lists bracketed tags the model knows, such as
  `[breath]`, `[Uhm]`, `[laughing]`, and `[sigh]` (issue 276). In our
  test `[breath]` was never spoken aloud, but its effect on pacing was
  erratic, so the game does not use tags; delivery control is the
  description (design) and a per-line style prompt (`instructions`).
  Non-verbal sounds belong in sound effects.
- **The copy's filter is rate-specific.** Its pitch shift (`asetrate`)
  assumes 24 kHz, so every effect chain resamples to 24 kHz first;
  applied to 48 kHz audio it once played the copy at half speed, an
  octave low.

## Performed takes (planned)

Many lines read unnaturally however they are rendered, so the user may
perform them and convert each performance to the character's voice with
a zero-shot voice conversion model (Seed-VC is the first candidate;
user, 2026-12-24). Conversion keeps the performance's timing, stress,
and intonation and replaces its timbre with a target voice's, from 1 to
30 seconds of it. The performer's voice is only the source; every output
keeps the character's invented timbre.

The targets are `assets/voices/vc/CHAR.wav` (`make voice-vcref`):
every voiced character reading one passage (`vc/passage.txt`), five
short sentences that hold every English consonant and vowel, a falling
statement, a rising question, an exclamation, a list with numbers, and a
calm close. Seed-VC reads only a reference's first 25 seconds (its v1
`inference.py` and v2 `vc_wrapper.py` both cut there), so the passage is
short enough for the slowest voices: the clips run from 15 seconds (the
copy) to 24.6 (Wada). Each sentence is its own take from the kept voice,
retaken with another seed when Whisper mishears it (numerals read as
words, since Whisper writes "400"), and the takes are joined by 0.3 s of
silence, less for a slow voice. They carry no effect chain: a
conversion targets the clean voice, and SUNNY's, the Director's, and the
copy's effects go on after it, as for rendered lines. `vc/index.json`
records each clip's length and its sentences' seeds and word errors.

Seed-VC's code is GPL-3.0: fine for a tool the pipeline runs, which
the game never ships, and its output audio is not covered by it.

Expect the performer's accent and pronunciation to carry over (Seed-VC's
v2 model claims to suppress them), a large pitch change (across sex) to
be the hardest case, and the recording's room and noise to come through.
The line with pronoun tokens (`hotel.ab1798`) needs one take per
pronoun set.

## Voice server API

The server URL lives only in the git-ignored `local.mk` as
`VOXCPM_URL`; the Makefile exports it. JSON in, audio out (48 kHz mono
WAV by default; FLAC or raw PCM on request). Every audio response
carries its seed in an `X-Seed` header, and sending a seed back repeats
a take.

| Method and path | Does |
|---|---|
| `POST /v1/characters` | Design a candidate: `{"name", "description", "sample_text"?, "seed"?}`; returns the candidate WAV. Without `sample_text`, a stock line of about ten seconds. The kept voice is untouched until `keep`. |
| `POST /v1/characters/NAME/keep` | Keep the latest candidate as the character's voice. |
| `GET /v1/characters` | Every kept character, with its settings. |
| `GET /v1/characters/NAME` | One character: `name`, `description`, `sample_text`, `seed`, `cfg_value`, `inference_timesteps`, `created`, `kept`, and `candidate` (one waiting to be kept, or null). |
| `GET /v1/characters/NAME/sample.wav` | The kept clip. |
| `GET /v1/characters/NAME/candidate.wav` | The latest candidate. |
| `DELETE /v1/characters/NAME` | Delete the kept clip, candidate, and settings. |
| `POST /v1/audio/speech` | A line: `{"voice", "input", "instructions"?, "seed"?, "response_format"?}`, the same shape as Kokoro's, cloned from the kept clip and its transcript. |
| `GET /v1/audio/voices` | Kept names only: `{"voices": [...]}`. |

A candidate takes about a second, so auditioning several seeds is cheap.

## Tools

- `tools/voxcpm_voices.py`: `refs [--redo] [CHAR...]`, `render
  [--jobs=N] [CHAR...]`, and `vcref [CHAR...]` (the conversion targets);
  also holds the pronoun expansion and the
  effect chains (`FX`: `panel` for SUNNY and the Director, `copy` for
  the copy).
- `tools/fetch_whisper.sh`: Whisper for CPU in `cache/whisper-venv`
  (Python 3.12 through uv; Debian's 3.14 is too new for it). Whisper runs
  on a few threads: an oversubscribed PyTorch on the build host slows
  to a crawl, as the CPU voice renders did next to Blender.
- `tools/voice_gallery.py`: the music and voice sections of the site's
  gallery page (`tools/site.py --gallery`), the listening page.
