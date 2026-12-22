# Credits

Third-party material in this repository, and the tools that generated
our own. See `design/licensing.md` for the rules.

## Fonts (SIL Open Font License 1.1)

Each font directory carries its `OFL.txt`. Files were renamed to drop
brackets from variable-font names; the fonts are otherwise unmodified.

| Path | Font | Author | Source |
|---|---|---|---|
| `game/fonts/chakrapetch/` | Chakra Petch | The Chakra Petch Project Authors | https://github.com/google/fonts/tree/main/ofl/chakrapetch |
| `game/fonts/ibmplexsans/` | IBM Plex Sans | IBM Corp. | https://github.com/google/fonts/tree/main/ofl/ibmplexsans |
| `game/fonts/sharetechmono/` | Share Tech Mono | Carrois Type Design | https://github.com/google/fonts/tree/main/ofl/sharetechmono |
| `assets/fonts/notosansjp/` | Noto Sans JP | Adobe, Google | https://github.com/google/fonts/tree/main/ofl/notosansjp |

Noto Sans JP is used only for signage rendered into backgrounds.

## Generated assets (ours, CC BY-SA 4.0)

| Path | Made with |
|---|---|
| `game/art/bg/*.png` | Blender scenes in `assets/blender/`, painted by `tools/paint.py` |
| `game/audio/music/`, `game/audio/sfx/` | `tools/audio.py` |
| `game/audio/voice/` | Voices generated with VoxCPM2 (OpenBMB, Apache-2.0 code and weights) by `tools/voxcpm_voices.py`, each cloned from a reference voice in `assets/voices/` designed from the character's description |
| `game/art/portraits/*.png`, character layers in `game/art/bg/` | Characters built with MPFB from MakeHuman assets (below), rendered and painted |

## MakeHuman assets (CC0 1.0)

Characters use the MakeHuman base mesh, targets, rigs, skins, eyes,
eyebrows, eyelashes, hair, clothes, and poses from the
`makehuman_system_assets` and `makehuman_system_poses` packs by the
MakeHuman Team, https://static.makehumancommunity.org/, released under
CC0 1.0. They are fetched at build time by `tools/fetch_mpfb.sh` and are
not stored in this repository; renders made from them are ours. MPFB
(GPL-3.0) is used as a build tool only.

### Facial expressions: `faceunits01`

Characters' expressions use the `faceunits01` pack, 52 ARKit-style face
unit targets contributed by Mika Suominen to the MakeHuman community,
fetched from https://files.makehumancommunity.org/functional/faceunits01.zip
(sha256 d113107bd7eb59f3af4df6fc0ec29bfcc593f496d0b336aec14f086a80ce7146)
by `tools/fetch_mpfb.sh`. Neither the pack nor its asset page
(https://static.makehumancommunity.org/assets/assetpacks/faceunits01.html)
states a license. The project owner judged that it follows the CC0 terms
of MakeHuman's other assets; if upstream states otherwise, the `face`
keys in `assets/characters/*.json` can be removed and the portraits
rebuilt without it.

## Photographed textures (CC0 1.0)

The location art ships in the textured look (`LOOK=textured`), which
uses texture sets from Poly Haven (https://polyhaven.com, all assets
CC0 1.0), the ones named in `SURFACES` in `assets/blender/lib.py` (42
sets, among them dirty_carpet, marble_01, blue_metal_plate,
metal_plate_02, rusty_corrugated_iron, worn_shutter, fabric_leather_01,
leather_red_03, poly_wool_herringbone, wood_table_001, terrazzo_tiles,
and white_plaster_02). They are fetched by `tools/fetch_textures.py`
into `cache/` and baked into the rendered backgrounds; the texture files
themselves are not shipped.
