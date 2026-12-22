# SPDX-License-Identifier: Apache-2.0
"""Scene effects: project a location's animated effects and render what
its light groups look like switched off.

Run after a location script, which builds the scene without rendering:

    blender -b --factory-startup --python assets/blender/SCENE.py \\
        --python assets/blender/fx.py -- --out /dev/null --no-render \\
        --res 2560x1440 --samples 512

with CHIBA_FX_DECL naming the declaration file (assets/fx/SCENE.json) and
CHIBA_FX_OUT the directory for the results (tools/fx.sh sets both). It
writes fx.json there: every effect's projected geometry, in fractions of
the frame (top-left origin, like the hotspot regions), plus one
ID.off.png per "light" effect, a crop of the clean background rendered
with that group dark, at the main render's seed and settings.
tools/fx_finish.py turns those into the game's files.

Every effect has an "id", a "kind", and optionally a "style" and
"params" for the game (game/scripts/scene_fx.gd), which pass through, as
do "over": true, to draw above the character layers, and "when": FLAG
(or "!FLAG", or several separated by spaces, all of which must hold), to
show the effect only while the story's flags say so. Kinds:
  light     emissive objects and lights that dim together; "box" is the
            world-space box their light lands in, which bounds the crop
  points    small lights the game draws: the centers of the emissive
            objects named that the camera sees, or with "ring": N, N
            lamps around the face of each one
  screen    quads (four corners) of the flat objects named; "clip", four
            world corners of an opening they are seen through;
            "allow_hidden" keeps a screen whose center is covered (by
            text printed on it)
  shimmer   one quad from four world "corners", for wet ground
  steam     an emitter "at" a world point, with its scale in pixels
  spots     mirror-ball spots: rays from the "origin" object's center,
            turned one revolution about Z, hit points projected
"""

import fnmatch
import hashlib
import inspect
import json
import math
import os
import random
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

args = lib.parse_args()
scene = bpy.context.scene
DECL = os.environ["CHIBA_FX_DECL"]
OUT = os.environ["CHIBA_FX_OUT"]
with open(DECL, encoding="utf-8") as f:
    decl = json.load(f)
os.makedirs(OUT, exist_ok=True)
W, H = scene.render.resolution_x, scene.render.resolution_y
CAM = scene.camera


def r4(v):
    return round(v, 5)


def matching(patterns):
    """Objects whose names match any of the fnmatch patterns, sorted."""
    found = [o for o in scene.objects
             if any(fnmatch.fnmatchcase(o.name, p) for p in patterns)]
    if not found:
        raise RuntimeError(f"fx: nothing matches {patterns}")
    return sorted(found, key=lambda o: o.name)


def project(p):
    """(x, y, depth): x and y in fractions of the frame, top-left origin."""
    v = world_to_camera_view(scene, CAM, Vector(p))
    return v.x, 1.0 - v.y, v.z


def px_per_meter(p):
    """Frame heights per meter of a sideways step at world point p."""
    right = CAM.matrix_world.to_3x3() @ Vector((1, 0, 0))
    a = project(p)
    b = project(Vector(p) + right * 0.1)
    return math.hypot((b[0] - a[0]) * W, (b[1] - a[1]) * H) * 10.0 / H


# ---------------------------------------------------------------- materials

def emissive_sockets(mat):
    """Strength sockets that make a material glow."""
    if not mat or not mat.use_nodes:
        return []
    out = []
    for n in mat.node_tree.nodes:
        if n.type == "EMISSION":
            s = n.inputs["Strength"]
        elif n.type == "BSDF_PRINCIPLED":
            s = n.inputs["Emission Strength"]
        else:
            continue
        if s.is_linked or s.default_value > 0.0:
            out.append(s)
    return out


def emission_color(mat):
    for n in mat.node_tree.nodes:
        if n.type == "EMISSION":
            return tuple(n.inputs["Color"].default_value)[:3]
        if n.type == "BSDF_PRINCIPLED" and n.inputs["Emission Strength"].default_value > 0:
            return tuple(n.inputs["Emission Color"].default_value)[:3]
    return (1.0, 1.0, 1.0)


def users_of(mat):
    return {o for o in scene.objects if o.type in ("MESH", "FONT", "CURVE")
            for s in o.material_slots if s.material == mat}


def is_emissive(ob):
    return any(emissive_sockets(s.material) for s in ob.material_slots)


# ---------------------------------------------------------------- visibility

def hide_helpers():
    """Hotspot boxes never render, but ray casts would still hit them."""
    for o in scene.objects:
        if o.hide_render:
            o.hide_viewport = True
    bpy.context.view_layer.update()


def see_through(ob):
    return ob is not None and "glass" in ob.name.lower()


def visible(p, own=()):
    """Whether the camera sees world point p: nothing opaque in between
    other than the objects in own."""
    deps = bpy.context.evaluated_depsgraph_get()
    origin = CAM.matrix_world.translation.copy()
    target = Vector(p)
    for _ in range(6):
        d = target - origin
        dist = d.length
        if dist < 1e-3:
            return True
        hit, loc, _n, _i, ob, _m = scene.ray_cast(deps, origin, d.normalized(),
                                                  distance=dist - 0.01)
        if not hit:
            return True
        ob = ob.original if ob else None
        if ob in own:
            return True
        if not see_through(ob):
            return False
        origin = loc + d.normalized() * 0.002
    return True


# ---------------------------------------------------------------- the scene, as rendered

def clean_background():
    """The view layer of lib._render_layers' background pass: every object
    in an "env" collection, the characters' collections excluded."""
    vl = bpy.context.view_layer
    char_colls = {c.name for c, _ in lib.CHARACTERS.values()}
    env = bpy.data.collections.new("env")
    scene.collection.children.link(env)
    for ob in list(scene.collection.objects):
        scene.collection.objects.unlink(ob)
        env.objects.link(ob)
    lcs = {lc.name: lc for lc in vl.layer_collection.children}
    for name in char_colls:
        lcs[name].exclude = True
    vl.update()


# ---------------------------------------------------------------- kinds

def local_box(ob):
    lo = Vector([min(c[i] for c in ob.bound_box) for i in range(3)])
    hi = Vector([max(c[i] for c in ob.bound_box) for i in range(3)])
    return lo, hi


def face_corners(ob):
    """The four world corners of a flat object's face toward the camera,
    in screen order: top left, top right, bottom right, bottom left. A
    mesh's own largest four-cornered face toward the camera, so a screen
    whose rotation was applied to its mesh (a prop set off true) keeps its
    tilt. Only boxes and planes (at most six faces, all four-cornered):
    a cylinder's largest quad is a sliver of its side, so round screens
    (washer doors) take the face of their bounding box."""
    cam = CAM.matrix_world.translation
    if ob.type == "MESH" and 0 < len(ob.data.polygons) <= 6 \
            and all(len(p.vertices) == 4 for p in ob.data.polygons):
        mw = ob.matrix_world
        best = None
        for poly in ob.data.polygons:
            if len(poly.vertices) != 4:
                continue
            pts = [mw @ ob.data.vertices[i].co for i in poly.vertices]
            center = sum(pts, Vector()) / 4
            normal = (pts[1] - pts[0]).cross(pts[3] - pts[0])
            area = normal.length
            if area <= 0 or normal.dot(cam - center) <= 0:
                continue
            if best is None or area > best[0]:
                best = (area, pts)
        if best:
            p = best[1]
            # Around the face: (0, 0), (1, 0), (1, 1), (0, 1).
            corners = {(0, 0): p[0], (1, 0): p[1], (1, 1): p[2], (0, 1): p[3]}
            return screen_order({k: project(v)[:2] for k, v in corners.items()})
    lo, hi = local_box(ob)
    size = hi - lo
    thin = min(range(3), key=lambda i: size[i])
    a, b = [i for i in range(3) if i != thin]
    best = None
    for side in (lo[thin], hi[thin]):
        corners = {}
        for u in (0, 1):
            for v in (0, 1):
                c = Vector(lo)
                c[thin] = side
                c[a] = lo[a] + size[a] * u
                c[b] = lo[b] + size[b] * v
                corners[u, v] = project(ob.matrix_world @ c)[:2]
        # The face nearer the camera is the one on show.
        face = Vector(lo)
        face[thin] = side
        face[a] += size[a] / 2
        face[b] += size[b] / 2
        dist = ((ob.matrix_world @ face) - cam).length
        if best is None or dist < best[0]:
            best = (dist, corners)
    return screen_order(best[1])


def screen_order(corners):
    """Order a face's corners top left, top right, bottom right, bottom
    left by the face's own edges, so a shader's lines follow the screen
    however it is turned or tilted. corners maps (u, v) in {0, 1}^2 to a
    projected point. Of the face's two edge directions, the one running
    more vertically in the image is its height; its upper end is the top.
    The other runs across; its left end is the left."""
    def edge(du, dv):
        p, q = corners[0, 0], corners[du, dv]
        return ((q[0] - p[0]) * W, (q[1] - p[1]) * H)
    eu, ev = edge(1, 0), edge(0, 1)
    vertical_v = abs(ev[1]) * math.hypot(*eu) >= abs(eu[1]) * math.hypot(*ev)

    def at(across, up):
        # across, up in {0, 1}: 0 is left and top, 1 is right and bottom.
        if vertical_v:
            u = across if eu[0] >= 0 else 1 - across
            v = up if ev[1] >= 0 else 1 - up
        else:
            v = across if ev[0] >= 0 else 1 - across
            u = up if eu[1] >= 0 else 1 - up
        x, y = corners[u, v]
        return [r4(x), r4(y)]
    return [at(0, 0), at(1, 0), at(1, 1), at(0, 1)]


def order_quad(pts):
    cx = sum(p[0] for p in pts) / 4
    cy = sum(p[1] for p in pts) / 4
    # Angle in pixels (y down), starting from the top left, clockwise.
    pts = sorted(pts, key=lambda p: math.atan2((p[1] - cy) * H, (p[0] - cx) * W))
    # atan2 order runs from the left (-pi) through the top (-pi/2):
    # rotate so the corner nearest the top left comes first.
    k = min(range(4), key=lambda i: pts[i][0] * W + pts[i][1] * H)
    pts = pts[k:] + pts[:k]
    return [[r4(x), r4(y)] for x, y in pts]


def do_points(fx):
    obs = matching(fx["objects"])
    ring = fx.get("ring", 0)
    pts = []
    for gi, ob in enumerate(obs):
        if not ring and not is_emissive(ob):
            continue
        mat = next((s.material for s in ob.material_slots if emissive_sockets(s.material)),
                   None)
        color = emission_color(mat) if mat else (1.0, 1.0, 1.0)
        lo, hi = local_box(ob)
        if ring:
            size = hi - lo
            thin = min(range(3), key=lambda i: size[i])
            a, b = [i for i in range(3) if i != thin]
            c = (lo + hi) / 2
            # On the face the camera sees.
            cam = CAM.matrix_world.translation
            sides = []
            for side in (lo[thin], hi[thin]):
                q = Vector(c)
                q[thin] = side
                sides.append(((ob.matrix_world @ q - cam).length, side))
            c[thin] = min(sides)[1]
            inset = fx.get("ring_inset", 0.9)
            places = []
            for k in range(ring):
                ang = math.tau * k / ring + math.pi / 2
                p = Vector(c)
                p[a] += math.cos(ang) * size[a] / 2 * inset
                p[b] += math.sin(ang) * size[b] / 2 * inset
                places.append(ob.matrix_world @ p)
            radius = fx.get("lamp_size", 0.012)
        else:
            places = [ob.matrix_world @ ((lo + hi) / 2)]
            dims = [d for d in ob.dimensions]
            radius = max(dims) / 2
        for k, p in enumerate(places):
            x, y, depth = project(p)
            if depth <= 0 or not (0 <= x <= 1 and 0 <= y <= 1):
                continue
            if not visible(p, own={ob}):
                continue
            r = max(radius * px_per_meter(p), 1.2 / 1080)
            pts.append([r4(x), r4(y), r4(r), *(round(c, 3) for c in color),
                        round(p.x, 3), round(p.y, 3), round(p.z, 3), gi, k])
    return {"points": pts}


def do_screen(fx):
    quads = []
    for ob in matching(fx["objects"]):
        q = face_corners(ob)
        center = ob.matrix_world @ ((Vector(local_box(ob)[0]) + Vector(local_box(ob)[1])) / 2)
        if not visible(center, own={ob}) and not fx.get("allow_hidden"):
            continue
        quads.append(q)
    out = {"quads": quads}
    if "clip" in fx:
        # Seen through an opening: the game draws only inside it. "clip" is
        # one face of the opening (four world corners), or several (each
        # face of a wall's thickness); seen at an angle, what shows through
        # is where their projections overlap.
        faces = fx["clip"] if isinstance(fx["clip"][0][0], list) else [fx["clip"]]
        poly = order_poly([project(p)[:2] for p in faces[0]])
        for face in faces[1:]:
            poly = clip_poly(poly, order_poly([project(p)[:2] for p in face]))
        out["clip_poly"] = [[r4(x), r4(y)] for x, y in poly]
        out["clip"] = [r4(min(p[0] for p in poly)), r4(min(p[1] for p in poly)),
                       r4(max(p[0] for p in poly)), r4(max(p[1] for p in poly))]
    return out


def order_poly(pts):
    """Points of a convex polygon, in order around its center (pixels)."""
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    return sorted(pts, key=lambda p: math.atan2((p[1] - cy) * H, (p[0] - cx) * W))


def clip_poly(subject, window):
    """Sutherland-Hodgman: the part of convex polygon subject inside convex
    polygon window, both in the same winding order."""
    def side(a, b, p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    # Which sign of side() means inside, from the window's own winding.
    sign = 1 if side(window[0], window[1], window[2]) > 0 else -1
    out = subject
    for i in range(len(window)):
        a, b = window[i], window[(i + 1) % len(window)]
        pts, out = out, []
        for j in range(len(pts)):
            p, q = pts[j], pts[(j + 1) % len(pts)]
            pin, qin = sign * side(a, b, p) >= 0, sign * side(a, b, q) >= 0
            if pin:
                out.append(p)
            if pin != qin:
                d1, d2 = side(a, b, p), side(a, b, q)
                t = d1 / (d1 - d2)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        if not out:
            break
    return out


def do_shimmer(fx):
    out = {"quads": [order_quad([project(p)[:2] for p in fx["corners"]])]}
    if fx.get("occluders"):
        # Things standing on the wet ground must not ripple with it.
        out.update(render_occluders(fx, [Vector(p) for p in fx["corners"]]))
    return out


def do_steam(fx):
    p = Vector(fx["at"])
    x, y, _ = project(p)
    out = {"at": [r4(x), r4(y)], "scale": r4(px_per_meter(p))}
    if fx.get("occluders"):
        # A fixed, generous region (not from params: tools/fx.sh skips
        # Blender when only params change, and a mask sized from them
        # would go stale).
        reach, top = 0.8, 1.8
        out.update(render_occluders(fx, [p + Vector((dx, dy, dz))
                                         for dx in (-reach, reach) for dy in (-reach, reach)
                                         for dz in (-0.1, top)]))
    return out


def render_occluders(fx, region):
    """An effect behind something (a pot's steam behind a stall's hanging
    signs, wet ground behind a gate standing on it) needs that something
    drawn over it. Render a mask of just the named occluders over the
    effect's area, given as world points (alpha only, so a few samples
    do); tools/fx_finish.py cuts those pixels from the finished background
    into an overlay the game draws above the effect."""
    rect = lib._screen_rect(scene, region)
    x0, y0 = max(0, math.floor(rect[0] * W)), max(0, math.floor(rect[1] * H))
    x1, y1 = min(W, math.ceil(rect[2] * W)), min(H, math.ceil(rect[3] * H))
    keep = set(matching(fx["occluders"]))
    hidden = [ob for ob in scene.objects
              if ob.type in ("MESH", "FONT", "CURVE") and ob not in keep and not ob.hide_render]
    for ob in hidden:
        ob.hide_render = True
    world_out = scene.world.node_tree.nodes["World Output"]
    volume = [(link.from_socket, link.to_socket) for link in world_out.inputs["Volume"].links]
    for link in list(world_out.inputs["Volume"].links):
        scene.world.node_tree.links.remove(link)
    saved = (scene.render.film_transparent, scene.render.image_settings.color_mode,
             scene.cycles.samples, scene.render.filepath)
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.cycles.samples = 16
    scene.render.use_border = True
    scene.render.use_crop_to_border = True
    q = 0.25
    scene.render.border_min_x, scene.render.border_max_x = (x0 + q) / W, (x1 + q) / W
    scene.render.border_min_y = (H - y1 + q) / H
    scene.render.border_max_y = (H - y0 + q) / H
    path = os.path.join(OUT, f"{fx['id']}.mask.png")
    scene.render.filepath = path
    print(f"fx: rendering {fx['id']} occluder mask, crop {x0},{y0} {x1 - x0}x{y1 - y0}", flush=True)
    bpy.ops.render.render(write_still=True)
    (scene.render.film_transparent, scene.render.image_settings.color_mode,
     scene.cycles.samples, scene.render.filepath) = saved
    for src, dst in volume:
        scene.world.node_tree.links.new(src, dst)
    for ob in hidden:
        ob.hide_render = False
    return {"mask": os.path.basename(path), "mask_crop": [x0, y0, x1, y1]}


def do_spots(fx):
    ob = matching([fx["origin"]])[0]
    center = ob.matrix_world @ ((Vector(local_box(ob)[0]) + Vector(local_box(ob)[1])) / 2)
    radius = max(ob.dimensions) / 2
    rng = random.Random(fx.get("seed", 7))
    count = fx.get("count", 24)
    steps = fx.get("steps", 72)
    beam = math.radians(fx.get("beam", 1.6))
    lo_el, hi_el = (math.radians(a) for a in fx.get("elevation", (-55, 5)))
    deps = bpy.context.evaluated_depsgraph_get()
    dirs = []
    for i in range(count):
        az = math.tau * (i + rng.uniform(-0.3, 0.3)) / count
        el = rng.uniform(lo_el, hi_el)
        dirs.append((az, el))
    paths = []
    for az, el in dirs:
        path = []
        for s in range(steps):
            a = az + math.tau * s / steps
            d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
            origin = center + d * (radius + 0.01)
            hit, loc, normal, _i, _o, _m = scene.ray_cast(deps, origin, d)
            if not hit:
                path.append([0, 0, 0, 0])
                continue
            x, y, depth = project(loc)
            ok = depth > 0 and -0.05 <= x <= 1.05 and -0.05 <= y <= 1.05 and visible(loc)
            dist = (loc - center).length
            # A circle on the surface; tilted surfaces show it smaller.
            facing = abs(normal.normalized().dot(d))
            r = dist * math.tan(beam) * px_per_meter(loc) * (0.5 + 0.5 * facing)
            path.append([r4(x), r4(y), r4(r), 1 if ok else 0])
        paths.append(path)
    return {"paths": paths}


# ---------------------------------------------------------------- light groups

def render_off(fx):
    """Render the crop where a group's light lands with the group dark."""
    group = matching(fx["objects"])
    gset = set(group)
    restore = []
    for ob in group:
        if ob.type == "LIGHT":
            restore.append((ob, "hide_render", ob.hide_render))
            ob.hide_render = True
            continue
        for slot in ob.material_slots:
            mat = slot.material
            if not emissive_sockets(mat):
                continue
            if users_of(mat) - gset:
                # Shared with things that stay lit: dim a copy instead.
                copy = mat.copy()
                restore.append((slot, "material", mat))
                slot.material = copy
                mat = copy
            for s in emissive_sockets(mat):
                if s.is_linked:
                    for link in list(s.links):
                        restore.append(("link", mat, link.from_socket, s))
                        mat.node_tree.links.remove(link)
                restore.append((s, "default_value", s.default_value))
                s.default_value = 0.0
    lo, hi = (Vector(c) for c in fx["box"])
    n = 7
    steps = [k / (n - 1) for k in range(n)]
    pts = [Vector((lo.x + (hi.x - lo.x) * a, lo.y + (hi.y - lo.y) * b, lo.z + (hi.z - lo.z) * c))
           for a in steps for b in steps for c in steps]
    rect = lib._screen_rect(scene, pts)
    pad = fx.get("pad", 0.03)
    x0 = max(0, math.floor((rect[0] - pad) * W))
    y0 = max(0, math.floor((rect[1] - pad * W / H) * H))
    x1 = min(W, math.ceil((rect[2] + pad) * W))
    y1 = min(H, math.ceil((rect[3] + pad * W / H) * H))
    scene.render.use_border = True
    scene.render.use_crop_to_border = True
    # A quarter pixel in, so the border lands on the intended pixels
    # whether Blender rounds or truncates (exact fractions came out a row
    # short in pachinko).
    q = 0.25
    scene.render.border_min_x, scene.render.border_max_x = (x0 + q) / W, (x1 + q) / W
    scene.render.border_min_y = (H - y1 + q) / H
    scene.render.border_max_y = (H - y0 + q) / H
    path = os.path.join(OUT, f"{fx['id']}.off.png")
    scene.render.filepath = path
    key = off_key(fx)
    if reusable(path, key):
        print(f"fx: {fx['id']} off is current, crop {x0},{y0} {x1 - x0}x{y1 - y0}", flush=True)
    else:
        print(f"fx: rendering {fx['id']} off, crop {x0},{y0} {x1 - x0}x{y1 - y0}", flush=True)
        bpy.ops.render.render(write_still=True)
    with open(path + ".key", "w", encoding="utf-8") as f:
        f.write(key + "\n")
    for item in reversed(restore):
        if item[0] == "link":
            _, mat, src, dst = item
            mat.node_tree.links.new(src, dst)
        else:
            target, attr, value = item
            setattr(target, attr, value)
    return {"crop": [x0, y0, x1, y1], "off": os.path.basename(path)}


# A light group's off render is the expensive part of a scene's effects,
# so it is kept between runs and redone only when something that can
# change its pixels changes: the group's declaration (not how it
# animates), the render size and samples, the look's textures, the scene
# script, lib.py, and the functions here that set up and render it. A
# fix elsewhere in this file (how screens or points are projected) then
# re-projects without re-rendering a single light.
SCENE_SCRIPT = sys.argv[sys.argv.index("--python") + 1]


def off_key(fx):
    h = hashlib.sha256()
    decl = {k: v for k, v in fx.items() if k not in ("style", "params", "over")}
    h.update(json.dumps(decl, sort_keys=True).encode())
    h.update(f"{W}x{H} {scene.cycles.samples} {os.environ.get('CHIBA_TEXTURES', '')}".encode())
    for path in (SCENE_SCRIPT, lib.__file__):
        with open(path, "rb") as f:
            h.update(f.read())
    for fn in (matching, emissive_sockets, users_of, clean_background, hide_helpers,
               render_off, off_key, reusable):
        h.update(inspect.getsource(fn).encode())
    return h.hexdigest()


def reusable(path, key):
    """Whether the off render at path was made from these inputs. With
    CHIBA_FX_ADOPT=1, an off render without a key is taken as current and
    given one: only for adopting renders made before keys existed, by the
    same inputs."""
    if not os.path.exists(path):
        return False
    try:
        with open(path + ".key", encoding="utf-8") as f:
            return f.read().strip() == key
    except FileNotFoundError:
        return os.environ.get("CHIBA_FX_ADOPT") == "1"


KINDS = {"points": do_points, "screen": do_screen, "shimmer": do_shimmer,
         "steam": do_steam, "spots": do_spots}


def main():
    if os.environ.get("CHIBA_TEXTURES"):
        lib.apply_textures(os.environ["CHIBA_TEXTURES"])
    clean_background()
    hide_helpers()
    out = {"frame": [W, H], "effects": []}
    # Geometry first; the light renders come last and restore what they change.
    for fx in decl["effects"]:
        if fx["kind"] == "light":
            continue
        entry = {k: v for k, v in fx.items()
                 if k not in ("objects", "corners", "at", "box", "clip", "origin")}
        entry.update(KINDS[fx["kind"]](fx))
        out["effects"].append(entry)
    for fx in decl["effects"]:
        if fx["kind"] != "light":
            continue
        entry = {k: v for k, v in fx.items() if k not in ("objects", "box")}
        entry.update(render_off(fx))
        out["effects"].append(entry)
    with open(os.path.join(OUT, "fx.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


main()
