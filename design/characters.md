# Character art pipeline

People are built with MPFB, MakeHuman's Blender extension, from CC0
MakeHuman assets, then rendered and painted like everything else. MPFB is
a build tool only: its GPL code never ships, and its assets and output
are CC0 (MPFB `LICENSE.md`, sections C and D).

## Setup

`tools/fetch_mpfb.sh` installs a pinned MPFB and the CC0
`makehuman_system_assets` and `makehuman_system_poses` packs (checksums
pinned) into `cache/blender`, a project-local Blender user directory.
Character builds run Blender with `BLENDER_USER_RESOURCES=cache/blender`;
location renders do not need MPFB.

## Outputs

`make characters` builds, for each `assets/characters/<id>.json`:

- `build/characters/<id>.blend`: the posed character in collection
  `char_<id>`, with textures packed. Locations append it.
- `game/art/portraits/<id>.png`: a painted head-and-shoulders portrait,
  480x600, for dialog and HUDs.

Speakers without a body (SUNNY) get a modeled portrait from
`assets/blender/portraits/<id>.py` instead.

## Spec format

```json
{
 "name": "Mr. Kuroda",
 "human": {                       MPFB human_info; see HUMAN_DEFAULTS
  "phenotype": {"gender": 1.0, "age": 0.78, "muscle": 0.4, "weight": 0.42,
                "height": 0.55, "proportions": 0.6,
                "race": {"asian": 1.0, "caucasian": 0.0, "african": 0.0}},
  "skin_mhmat": "middleage_asian_male.mhmat",
  "skin_material_type": "ENHANCED_SSS",
  "eyebrows": "eyebrow007.mhclo", "hair": "short04.mhclo",
  "clothes": ["male_elegantsuit01.mhclo", "shoes04.mhclo"]
 },
 "pose": "standing02",            a BVH pose from the poses pack
 "eye_color": "brownlight",       iris texture (default brownlight)
 "face": {"browInnerUp": 0.45},   ARKit face unit weights (faceunits01)
 "bones": {"upperarm01.L": [0, 0, 5]},  extra local XYZ rotations, degrees
 "aim": {"lowerarm01.L": [-0.97, -0.05, 0.22]},  point a bone along a
                                  body-space direction (x left, -y forward,
                                  z up), after "bones"
 "tint": {"male_elegantsuit01": [0.55, 0.57, 0.62]},   multiply base color
 "skin": {"Brightness": -0.12, "colorMixIn": [0.62, 0.42, 0.3],
          "colorMixInStrength": 0.35},                 MPFB skin group inputs
 "portrait": {"key": [1, 0.86, 0.72], "rim": [0.45, 0.75, 1],
              "rim2": [1, 0.2, 0.55], "fill": [0.35, 0.3, 0.6],
              "turn": 0.35, "distance": 1.0, "lens": 70,
              "catch": 1.5,             eye catch light power, watts
              "key_power": 24, "fill_power": 9,   light powers, watts
              "rim_power": 130, "rim2_power": 50}
}
```

The portrait rig (`assets/blender/portrait.py`, rendered from the built
`.blend`, so retuning it never rebuilds characters) puts a large, soft key close to the lens axis, above
and a little to one side, and a fill from the other side, so the whole
face is lit whichever way the head turns; the two colored rims sit
behind the head for neon edges. Darker skin needs more light to read at
portrait size: player_03 and player_04 raise `key_power` and
`fill_power`, and lower the rims so their colors do not flood the face.

Keep the skin group's `Brightness` and `Contrast` at zero for dark skin.
They act on the texture's linear color before lighting: the dark
textures average about (0.12, 0.04, 0.02), so the presets' usual
`Brightness` of -0.08 zeroed green and blue and turned the face red (or
let a rim light tint it green). Lightening with a pale `colorMixIn`
cures the tint but lightens the skin too. Every player preset has its
own expression in
`face` and its own `turn`, so the eight do not look alike.

Eye colors are MPFB's `eyes/materials/*_eye.png`: blue, bluegreen,
brown, brownlight, deepblue, green, grey, ice, lightblue. The build gives
every eye a clear coat for a wet highlight; MPFB's default matte brown
eye reads as a black hole at portrait size. Portraits are painted at
radius 4 so the eyes survive the paint pass.

Tints multiply the garment's texture, so they darken and shift color but
keep its hue: a blue denim texture stays blue at any tint short of
near-black. Some garments are one material for several pieces
(`male_worksuit01` is a white shirt and blue overalls together). To get
a different hue, pick a garment whose texture is near-neutral.

Poses: `standing02` is a natural neutral stance with arms at the sides;
`standing04` has a hand on the hip and a relaxed weight shift. Keep
`bones` tweaks small (a few degrees). For poses no BVH has, use `aim`:
each listed bone is turned, parents first, by the smallest rotation that
points it along the given direction, so the result does not depend on
guessing each bone's local axes. Kuroda's crossed arms are upper arms
aimed down and well forward (so the elbows clear the belly) and
forearms aimed across the chest, one a little higher. Check new aims in
front and three-quarter workbench renders before rendering a location.

A location can lean a character on a wall (`lib.add_character(...,
lean=(degrees, toward))`), tipping the whole body about the feet. Aim
the neck and head the opposite way by the same angle so the head stays
upright: Kuroda leans 6 degrees to his right, and his head aims
`[0.1, -0.03, 1]`, about 6 degrees to his left.

Phenotype values run 0 to 1. Age 0.5 is about 25 years; 1.0 is about 90.
Gender 0 is female, 1 male, 0.5 in between.

Useful bone axes in the default rig (measured): for `upperarm01.L`, +Z
swings the arm in toward the body and -X swings it forward; `.R` mirrors
Z. `lowerarm01` -X bends the forearm forward.

## Placing characters in locations

In a location script:

```python
lib.add_character("kuroda", (x, y, 0.0), facing=(-0.15, -1.0))
```

The location then renders a clean background without characters, and
one cropped RGBA layer per character in which the environment is a lit
holdout (it lights and hides the character but renders transparent) and
a shadow catcher keeps the floor shadow. A crowd of extras is one layer:
`lib.add_crowd("agents", [(char_id, (x, y, z), facing), ...],
seated=True)` appends a copy of the character per placement, all shown
or hidden together, with no hotspot and no shadow catchers. With
`seated`, z is the seat's height, and each body drops until its hip
joints rest just above it. Extras are `assets/characters/extra_*.json`,
built like anyone else but given no portrait. The seated extras are
`standing02` with `aim`s: thighs forward and a little down, shins down,
and forearms forward to a keyboard (the MPFB `sit01` pose sits on the
floor, leaning back on one arm). `tools/paint.py --layer` paints
each layer to match the background. The game draws the layers in
`game/data/locations/<id>.json` under `layers`, each shown or hidden by
`show_if` / `hide_if` flags; hotspots accept the same keys.

## Asset notes

- Avoid `female_casualsuit01/02` and `male_casualsuit02/04/06`: their
  t-shirts carry the MakeHuman logo, a trademark that CC0 does not cover.
- The stock clothes are everyday wear. Tints darken them toward the
  game's palette; real cyberpunk outfits need new garments.
- Expressions need the `faceunits01` pack, which has no stated license,
  so faces stay neutral for now.
