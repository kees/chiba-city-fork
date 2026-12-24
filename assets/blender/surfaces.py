# SPDX-License-Identifier: Apache-2.0
"""What every material becomes in the textured look (lib.apply_textures).

Kept out of lib.py, which every render depends on: the Makefile keys each
location instead on the treatments its own materials get
(tools/surface_stamp.py, from the material list its last render wrote to
its regions file), so editing an entry re-renders only the scenes whose
materials it changes. Plain Python, without Blender, so the stamp tool
can read it.

Patterns match "scene:material" (fnmatch), first match wins, so a scene
can override a name other scenes share. A spec either names a Poly Haven
set (tools/fetch_textures.py fetches every set named here) or asks for a
procedural finish:
  set     photographed CC0 set, mapped at its real-world size
  desat   how far to gray the photo before tinting it with the
          material's own color (for sets with a strong color)
  bump    height (or normal) strength, default 1
  mode    "full" replaces color, roughness, and relief; "finish" keeps
          the color and takes only roughness and relief (chrome, copper)
  scale   multiplier on the true scale
  micro   procedural surface for what no photo set covers: "matte"
          (painted or plastic), "gloss" (lacquer, ceramic), "paper"
  skip    leave alone: ink, text, glass, screens, photos, liquids
"""

import fnmatch

SURFACES = [
    # Scene-specific meanings of shared names.
    ("auction:wall", {"set": "white_plaster_02"}),
    ("auction:chair", {"set": "poly_wool_herringbone", "desat": 1.0, "scale": 2.0}),
    ("auction:plinth", {"micro": "matte"}),
    ("clinic:wall", {"set": "white_plaster_02"}),
    ("clinic:tile", {"set": "floor_tiles_08", "desat": 0.8}),
    ("clinic:chair", {"set": "leather_white"}),
    # Corporate interiors: clean painted drywall, which no photo set has.
    ("callcenter:wall", {"micro": "matte"}),
    ("datacenter:lobby_wall", {"micro": "matte"}),
    ("callcenter:chair", {"set": "jersey_melange", "desat": 1.0, "scale": 2.0}),
    ("callcenter:chair_frame", {"micro": "gloss"}),
    ("kcf:wall", {"micro": "matte"}),
    ("kcf:floor", {"set": "rubber_tiles", "desat": 1.0}),
    ("pachinko:wall", {"set": "beige_wall_002", "desat": 1.0}),
    ("karaoke:wall", {"set": "decrepit_wallpaper", "desat": 0.8}),
    ("karaoke:floor", {"set": "wood_floor", "desat": 0.3}),
    ("karaoke:bar_top", {"set": "wood_table_001", "desat": 0.3}),
    ("karaoke:bar", {"set": "wooden_panels", "desat": 0.3}),
    ("faraday:floor", {"set": "worn_tile_floor", "desat": 0.6}),
    ("faraday:wood", {"set": "wood_table", "desat": 0.3}),
    ("faraday:door", {"set": "rusty_painted_metal", "desat": 0.5}),
    ("depot:desk", {"set": "wood_table_001", "desat": 0.3}),
    ("harbor:c_*", {"set": "rusty_corrugated_iron", "desat": 0.7, "scale": 0.5}),
    ("harbor:paint", {"skip": True}),
    # Things that are not surfaces: ink, glass, screens, photos, liquids.
    ("*:*ink*", {"skip": True}),
    ("*:*text*", {"skip": True}),
    ("*:*glass*", {"skip": True}),
    ("*:*window_0*", {"skip": True}),
    ("*:pod_window*", {"skip": True}),
    ("*:*photo*", {"skip": True}),
    ("*:broth", {"skip": True}),
    ("*:chalk", {"skip": True}),
    ("*:st_off", {"skip": True}),
    ("*:fluor_dead", {"skip": True}),
    ("*:plate_*", {"skip": True}),
    # Floors and grounds.
    ("*:carpet", {"set": "dirty_carpet"}),
    ("*:marble", {"set": "marble_01"}),
    ("*:tile", {"set": "floor_tiles_02"}),
    ("*:wet_asphalt", {"set": "asphalt_02"}),
    ("*:wet_concrete", {"set": "hangar_concrete_floor", "desat": 1.0}),
    ("*:concrete", {"set": "concrete_wall_008", "desat": 0.8}),
    ("*:office_floor", {"set": "garage_floor", "desat": 0.6}),
    ("*:lobby_floor", {"set": "terrazzo_tiles", "desat": 0.7}),
    ("*:booth_floor", {"set": "rubber_tiles", "desat": 1.0}),
    ("*:floor", {"set": "concrete_floor_worn_001", "desat": 0.8}),
    # Walls and ceilings.
    ("*:copper_mesh*", {"set": "rusty_metal_grid", "mode": "finish", "scale": 3.0}),
    ("*:ceiling", {"set": "ceiling_interior", "desat": 1.0}),
    ("*:far_wall", {"set": "concrete_wall_008", "desat": 0.8}),
    ("*:warehouse_wall", {"set": "concrete_wall_006", "desat": 0.8}),
    ("*:storage_back", {"set": "plastered_wall_05", "desat": 1.0}),
    ("*:office_wall", {"set": "plastered_wall_04", "desat": 1.0}),
    ("*:lobby_wall", {"set": "white_plaster_02"}),
    ("*:wall_dark", {"set": "plastered_wall_04", "desat": 1.0}),
    ("*:wall", {"set": "beige_wall_001", "desat": 1.0}),
    ("*:board", {"set": "painted_concrete_02", "desat": 1.0}),
    # Metal.
    ("*:roller_door", {"set": "worn_shutter", "desat": 0.5}),
    ("*:door", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:chrome", {"set": "metal_plate_02", "mode": "finish", "bump": 0.2}),
    ("*:copper", {"set": "metal_plate_02", "mode": "finish", "bump": 0.3}),
    ("*:kettle", {"set": "metal_plate_02", "mode": "finish", "bump": 0.2}),
    ("*:tray", {"set": "metal_plate_02", "mode": "finish", "bump": 0.3}),
    ("*:steel", {"set": "metal_plate_02", "desat": 1.0}),
    ("*:cabin", {"set": "rusty_painted_metal", "desat": 0.4}),
    ("*:forklift", {"set": "rusty_painted_metal", "desat": 0.7}),
    ("*:*metal*", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:*frame*", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:rack", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:trim", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:shelf", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:kiosk", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:vend", {"set": "blue_metal_plate", "desat": 1.0}),
    ("*:gate_arm", {"set": "blue_metal_plate", "desat": 1.0}),
    # Wood.
    ("*:podium_wood", {"set": "wood_table_001", "desat": 0.3}),
    ("*:cart_wood_dark", {"set": "worn_planks", "desat": 0.5}),
    ("*:cart_wood", {"set": "wood_table_worn", "desat": 0.4}),
    # Fabric and leather.
    ("*:curtain", {"set": "crepe_georgette", "desat": 1.0}),
    ("*:noren", {"set": "cotton_jersey", "desat": 1.0, "scale": 2.0}),
    ("*:divider", {"set": "jersey_melange", "desat": 1.0}),
    ("*:binder", {"set": "book_pattern", "desat": 0.8}),
    ("*:leather", {"set": "fabric_leather_01", "desat": 0.6}),
    ("*:stool_seat*", {"set": "leather_red_03", "desat": 1.0}),
    ("*:seat", {"set": "leather_red_03", "desat": 1.0}),
    ("*:stool", {"set": "fabric_leather_01", "desat": 1.0}),
    ("*:vip_pad", {"set": "fabric_leather_02", "desat": 1.0}),
    ("*:bench", {"set": "fabric_leather_02", "desat": 1.0}),
    # No photographed set: plastic, lacquer, ceramic, paper.
    ("*:cabinet", {"micro": "gloss"}),
    ("*:bowl", {"micro": "gloss"}),
    ("*:can_*", {"micro": "gloss"}),
    ("*:dog", {"micro": "gloss"}),
    ("*:robot", {"micro": "gloss"}),
    ("*:pod", {"micro": "gloss"}),
    ("*:paper", {"micro": "paper"}),
    ("*:forms_*", {"micro": "paper"}),
    ("*:tag", {"micro": "paper"}),
    ("*:poster", {"micro": "paper"}),
    ("*:sign_board", {"micro": "paper"}),
    ("*:*", {"micro": "matte"}),
]


def surface_for(scene, material):
    """The treatment of a material in a scene: the first entry whose
    pattern matches "scene:material" (lowercased)."""
    key = f"{scene}:{material.lower()}"
    return next((spec for pat, spec in SURFACES if fnmatch.fnmatchcase(key, pat)), {})
