# SPDX-License-Identifier: Apache-2.0
## Themed cyberspace scenery around a run: each target's "backdrop" in
## data/ice.json names a theme in data/cyber_themes.json, which sets the
## palette, fog, grid, and motes and picks a builder here for the
## structures. Everything numerous is drawn as a MultiMesh, so a theme
## costs a few draw calls however many blocks it lays out.
extends Node3D

const BLOCK_SHADER := preload("res://shaders/blocks.gdshader")
const SOLID_SHADER := preload("res://shaders/glow_solid.gdshader")
const DEFAULT_THEME := "scatter"

static var _themes := {}

## The camera's distance along z; the clear window behind the target
## follows the line from the camera through it.
const CAMERA_Z := 19.0

var theme: Dictionary = {}
var rng := RandomNumberGenerator.new()
## Where the target data stands (set before build).
var target := Vector3(0, 0, -12)

## [Transform3D, Color, Color custom] for the static edge-glow boxes.
var _boxes: Array = []
var _serpent: MultiMeshInstance3D
var _serpent_phase := 0.0
var _coins: MultiMeshInstance3D
var _coin_spots: Array = []
var _coin_spin := 0.0


static func themes() -> Dictionary:
	if _themes.is_empty():
		var f := FileAccess.open("res://data/cyber_themes.json", FileAccess.READ)
		if f != null:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				_themes = parsed
	return _themes


## The theme for an ICE spec: its "backdrop", or the fallback.
static func theme_for(spec: Dictionary) -> Dictionary:
	var all := themes()
	var id: String = spec.get("backdrop", DEFAULT_THEME)
	if not all.has(id):
		push_warning("unknown cyberspace backdrop %s" % id)
		id = DEFAULT_THEME
	var t: Dictionary = all.get(id, {}).duplicate()
	t["id"] = id
	return t


static func color(t: Dictionary, key: String, fallback: Color) -> Color:
	return Color(t[key]) if t.has(key) else fallback


func build(t: Dictionary, spec: Dictionary) -> void:
	theme = t
	rng.seed = hash(spec.get("target", "")) & 0x7fffffff
	match str(theme.get("id", DEFAULT_THEME)):
		"civic": _civic()
		"bureau": _bureau()
		"bank": _bank()
		"mizuchi": _mizuchi()
		"customs": _customs()
		"laundry": _laundry()
		"clinic": _clinic()
		"sunny": _sunny(int(spec.get("tier", 1)))
		"kcf": _kcf()
		"racks": _racks()
		_: _scatter()
	if not _boxes.is_empty():
		add_child(_multimesh(_box_mesh(), _block_material(), _boxes))


# ------------------------------------------------------------------ helpers

func _num(key: String, fallback: float) -> float:
	return float(theme.get(key, fallback))


func _range(key: String, lo: float, hi: float) -> float:
	var r: Array = theme.get(key, [lo, hi])
	return rng.randf_range(float(r[0]), float(r[1]))


func _palette() -> Array:
	var out := []
	for c in theme.get("palette", ["33d9ff"]):
		out.append(Color(c))
	return out


func _pick() -> Color:
	var p := _palette()
	return p[rng.randi() % p.size()]


## Whether a box (center, size) keeps clear of the camera, the ICE, and
## the target: nothing behind the camera or in the corridor ahead of it,
## and nothing tall in a widening window behind the target, so its gold
## and its label stand against open space.
func _clear(pos: Vector3, size: Vector3) -> bool:
	var near_x := absf(pos.x) - size.x / 2
	if pos.z - size.z / 2 > 14:
		return false
	if pos.z + size.z / 2 > -26 and near_x < 13:
		return false
	var top := pos.y + size.y / 2
	var cx := target.x * (CAMERA_Z - pos.z) / (CAMERA_Z - target.z)
	var off := absf(pos.x - cx) - size.x / 2
	return not (pos.z > -130 and top > 7 and off < minf(6 + (-pos.z - 20) * 0.1, 12))


## Queues an edge-glow box centered at pos. rot turns it, lines spaces
## horizontal floor lines, and negative values take the theme's defaults.
## Returns whether it was placed (check skips the clearance test).
func _box(pos: Vector3, size: Vector3, tint: Color, energy := -1.0, fill := -1.0,
		lines := -1.0, rot := Basis.IDENTITY, check := true) -> bool:
	if check and not _clear(pos, size):
		return false
	if energy < 0:
		energy = _range("energy", 1.0, 2.0)
	if fill < 0:
		fill = _num("fill", 0.04)
	if lines < 0:
		lines = _num("lines", 0.0)
	_boxes.append([Transform3D(rot * Basis.from_scale(size), pos), tint,
		Color(energy, fill, rng.randf(), lines)])
	return true


func _box_mesh() -> BoxMesh:
	var m := BoxMesh.new()
	m.size = Vector3.ONE
	return m


func _block_material() -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = BLOCK_SHADER
	return mat


func _solid_material(rings := false, speed := 0.6) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = SOLID_SHADER
	mat.set_shader_parameter("rings", rings)
	mat.set_shader_parameter("pulse_speed", speed)
	return mat


func _multimesh(mesh: Mesh, mat: Material, items: Array) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = mesh
	mm.instance_count = items.size()
	for i in items.size():
		mm.set_instance_transform(i, items[i][0])
		mm.set_instance_color(i, items[i][1])
		mm.set_instance_custom_data(i, items[i][2])
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = mm
	mi.material_override = mat
	return mi


# ------------------------------------------------------------------ themes

## Other corporations' data, scattered in their house colors.
func _scatter() -> void:
	for i in int(_num("count", 70)):
		var ang := rng.randf() * TAU
		var dist := rng.randf_range(30, 140)
		var size := Vector3(rng.randf_range(2, 7), rng.randf_range(3, 40), rng.randf_range(2, 7))
		_box(Vector3(cos(ang) * dist, size.y / 2, sin(ang) * dist - 20), size, _pick())


## City registries: uniform pale blocks on a grid, with avenues.
func _civic() -> void:
	var s := _num("spacing", 11)
	var b := _num("block", 5.5)
	var every := int(_num("avenue_every", 4))
	var n := int(_num("extent", 110) / s)
	for ix in range(-n, n + 1):
		if ix % every == 0:
			continue
		for iz in range(1, int(n * 1.6)):
			if iz % every == 0:
				continue
			var h := _range("height", 6, 9)
			_box(Vector3(ix * s, h / 2, 6 - iz * s), Vector3(b, h, b), _pick())


## The licensing bureau: two symmetric colonnades with lintels and arches,
## rows of examination desks down the middle, and a hall at the end.
func _bureau() -> void:
	var cols: Array = theme.get("columns", [16, 27])
	var pillar: Array = theme.get("pillar", [2.4, 28])
	var w := float(pillar[0])
	var h := float(pillar[1])
	var step := _num("pillar_step", 10)
	var length := _num("length", 170)
	var p := _palette()
	var k := 0
	var z := -6.0
	while z > -length:
		for side in [-1, 1]:
			for i in cols.size():
				var x: float = side * float(cols[i])
				_box(Vector3(x, h / 2, z), Vector3(w, h, w), p[i % p.size()], 1.6, 0.03, 0.0)
				_box(Vector3(x, 0.5, z), Vector3(w * 1.6, 1.0, w * 1.6), p[1 % p.size()],
					1.2, 0.03, 0.0)
		if z < -34 and k % 2 == 0:
			# Arches across the hall, overhead.
			var span := float(cols[0]) * 2 + w
			_box(Vector3(0, h + 0.9, z), Vector3(span, 1.6, w), p[0], 1.4, 0.03, 0.0,
				Basis.IDENTITY, false)
		z -= step
		k += 1
	for side in [-1, 1]:
		for i in cols.size():
			_box(Vector3(side * float(cols[i]), h + 0.9, -length / 2 - 3),
				Vector3(w * 1.3, 1.6, length - 6), p[0], 1.4, 0.03, 0.0)
	# The hall at the end: a facade under a stepped pediment.
	var back := -length - 8
	var width := float(cols[-1]) * 2 + 12
	_box(Vector3(0, 19, back), Vector3(width, 38, 5), p[0], 1.5, 0.05, 3.0)
	for i in 3:
		_box(Vector3(0, 39 + i * 2.2, back), Vector3(width * (0.8 - i * 0.25), 2.2, 5.5),
			p[1 % p.size()], 1.8, 0.05, 0.0)
	# The examination hall: identical desks in strict rows.
	var rows := int(_num("desk_rows", 10))
	var desks := int(_num("desk_columns", 5))
	for r in rows:
		for c in desks:
			var x := (c - (desks - 1) / 2.0) * 4.4
			var dz := -34.0 - r * 9.0
			_box(Vector3(x, 0.45, dz), Vector3(2.4, 0.9, 1.3), p[1 % p.size()], 1.3, 0.08, 0.0)
			_box(Vector3(x, 0.35, dz + 1.4), Vector3(0.9, 0.7, 0.9), p[0], 0.9, 0.04, 0.0)


## Kawase Mutual: ranks of slim spires, gold and green, with coins.
func _bank() -> void:
	var gold := Color(str(theme.get("coin_color", "ffd04a")))
	var greens := _palette().filter(func(c): return c.g > c.r)
	var share := _num("gold_share", 0.3)
	var rank_step := _num("rank_step", 15)
	var step := _num("spire_step", 8)
	for r in int(_num("ranks", 9)):
		var z := -24.0 - r * rank_step
		var x := -96.0 + (step / 2 if r % 2 else 0.0)
		while x < 96:
			var h := _range("height", 20, 48) * (1.0 + r * 0.04)
			var w := rng.randf_range(1.2, 1.9)
			var tint: Color = gold if rng.randf() < share else greens[rng.randi() % greens.size()]
			if _box(Vector3(x, h / 2, z), Vector3(w, h, w), tint):
				_box(Vector3(x, h + h * 0.12, z), Vector3(w * 0.35, h * 0.24, w * 0.35), tint,
					2.2, 0.2, 0.0)
			x += step
	# Coins drift and turn between the ranks.
	var items := []
	var tries := 0
	while _coin_spots.size() < int(_num("coins", 14)) and tries < 400:
		tries += 1
		var pos := Vector3(rng.randf_range(-50, 50), rng.randf_range(8, 20),
			rng.randf_range(-100, -24))
		var d := rng.randf_range(2.6, 4.0)
		if not _clear(pos, Vector3(d, d, d)):
			continue
		_coin_spots.append([pos, d, rng.randf() * TAU, rng.randf_range(0.4, 0.9)])
		items.append([Transform3D(), gold, Color(2.0, 0.08, rng.randf(), 0.2)])
	var disc := CylinderMesh.new()
	disc.top_radius = 0.5
	disc.bottom_radius = 0.5
	disc.height = 1.0
	disc.radial_segments = 24
	disc.rings = 1
	_coins = _multimesh(disc, _solid_material(true), items)
	add_child(_coins)
	_update_coins()


func _update_coins() -> void:
	for i in _coin_spots.size():
		var c: Array = _coin_spots[i]
		var spin: float = c[2] + _coin_spin * c[3]
		var bob := sin(_coin_spin * 0.8 + c[2]) * 0.6
		var basis := Basis(Vector3.UP, spin) * Basis(Vector3.RIGHT, PI / 2) \
			* Basis.from_scale(Vector3(c[1], 0.35, c[1]))
		_coins.multimesh.set_instance_transform(i, Transform3D(basis, c[0] + Vector3(0, bob, 0)))


## Mizuchi: long low warehouse slabs in rows, and a serpent of blocks
## winding behind the target, the water dragon the company is named for.
func _mizuchi() -> void:
	var slab: Array = theme.get("slab", [8, 4.5, 36])
	var gap := _num("slab_gap", 6)
	for side in [-1, 1]:
		for row_x in theme.get("rows", [18, 32, 46, 60]):
			var z := -16.0
			while z > -190:
				var run := float(slab[2]) * rng.randf_range(0.75, 1.15)
				var h := float(slab[1]) * rng.randf_range(0.8, 1.2)
				_box(Vector3(side * float(row_x), h / 2, z - run / 2),
					Vector3(float(slab[0]), h, run), _pick())
				z -= run + gap
	var items := []
	var tint := Color(str(theme.get("serpent_color", "b8fff4")))
	for i in int(_num("serpent", 48)):
		var head := i == 0
		items.append([Transform3D(), tint, Color(2.6 if head else 1.8, 0.12, i * 0.07, 0.0)])
	_serpent = _multimesh(_box_mesh(), _block_material(), items)
	add_child(_serpent)
	_update_serpent()


func _serpent_at(u: float) -> Vector3:
	return Vector3(48 * sin(u), 9 + 2.2 * sin(3 * u), -66 + 22 * sin(2 * u))


func _update_serpent() -> void:
	var n := _serpent.multimesh.instance_count
	for i in n:
		var u := _serpent_phase - i * 0.065
		var pos := _serpent_at(u)
		var ahead := _serpent_at(u + 0.01) - pos
		# A ripple runs down the body.
		pos.y += sin(i * 0.5 - _serpent_phase * 40.0) * 0.7
		var k := lerpf(1.0, 0.35, float(i) / n)
		var size := Vector3(3.4, 2.6, 3.0) * k
		if i == 0:
			size = Vector3(4.4, 3.4, 6.0)
		var basis := Basis.looking_at(ahead.normalized(), Vector3.UP) * Basis.from_scale(size)
		_serpent.multimesh.set_instance_transform(i, Transform3D(basis, pos))


## Harbor Customs: yards of stacked containers, and gantry cranes.
func _customs() -> void:
	var c: Array = theme.get("container", [6.0, 2.5, 2.4])
	var cl := float(c[0])
	var ch := float(c[1])
	var cw := float(c[2])
	var yard: Array = theme.get("yard", [16, 72])
	var depth := _num("depth", 140)
	var top := int(_num("max_stack", 4))
	for side in [-1, 1]:
		var x := float(yard[0]) + cl / 2
		while x < float(yard[1]):
			var row := 0
			var z := 8.0
			while z > -depth:
				if row % 6 != 5:   # a lane every few rows
					var stack := rng.randi_range(0, top) if rng.randf() < 0.85 else 0
					for lvl in stack:
						_box(Vector3(side * x, ch * (lvl + 0.5), z), Vector3(cl - 0.3, ch - 0.1, cw),
							_pick(), -1.0, -1.0, 0.0)
				z -= cw + 0.3
				row += 1
			x += cl + 0.6
	var crane := Color(str(theme.get("crane_color", "ffe0b0")))
	var spots := [Vector2(-36, -48), Vector2(38, -70), Vector2(-54, -104), Vector2(58, -128)]
	for i in mini(int(_num("cranes", 4)), spots.size()):
		_crane(spots[i].x, spots[i].y, crane)


func _crane(x: float, z: float, tint: Color) -> void:
	var out := signf(x)
	var h := 26.0
	for dx in [-7.0, 7.0]:
		for dz in [-3.0, 3.0]:
			_box(Vector3(x + dx, h / 2, z + dz), Vector3(0.9, h, 0.9), tint, 1.6, 0.04, 0.0)
		_box(Vector3(x + dx, h, z), Vector3(1.2, 1.4, 7.0), tint, 1.6, 0.04, 0.0)
	_box(Vector3(x, h * 0.45, z - 3.0), Vector3(15, 0.8, 0.8), tint, 1.4, 0.04, 0.0)
	_box(Vector3(x, h * 0.45, z + 3.0), Vector3(15, 0.8, 0.8), tint, 1.4, 0.04, 0.0)
	# The boom, reaching over the water side, and its spreader.
	_box(Vector3(x + out * 10, h + 1.6, z), Vector3(38, 1.2, 1.8), tint, 1.8, 0.05, 0.0)
	_box(Vector3(x - out * 6, h + 3.2, z), Vector3(4.5, 3.0, 4.0), tint, 1.6, 0.08, 0.0)
	_box(Vector3(x + out * 18, h - 5.0, z), Vector3(0.15, 12, 0.15), tint, 1.4, 0.5, 0.0)
	_box(Vector3(x + out * 18, h - 11.2, z), Vector3(6.4, 0.6, 2.6), tint, 1.8, 0.06, 0.0)


## Encore's credit ladder: steps climbing from the left foreground to one
## payee tower at the back, past rows of coin-op machines.
func _laundry() -> void:
	var p := _palette()
	var n := int(_num("steps", 40))
	var step: Array = theme.get("step", [5.5, 0.8, 4.0])
	var rise := _num("rise", 0.85)
	var a: Array = theme.get("start", [-52, -26])
	var b: Array = theme.get("end", [48, -118])
	var from := Vector3(float(a[0]), 0, float(a[1]))
	var to := Vector3(float(b[0]), 0, float(b[1]))
	var dir := (to - from).normalized()
	var yaw := atan2(dir.x, dir.z)
	for i in n:
		var t := float(i) / (n - 1)
		var pos := from.lerp(to, t)
		pos.y = (i + 1) * rise
		var tint: Color = p[i % p.size()]
		# The ladder is the set piece: it may pass behind the target.
		_box(pos, Vector3(float(step[0]), float(step[1]), float(step[2])), tint, 1.9, 0.12, 0.0,
			Basis(Vector3.UP, yaw), false)
		if i % 2 == 0:
			_box(Vector3(pos.x, pos.y / 2, pos.z), Vector3(0.35, pos.y, 0.35), tint, 1.0, 0.1, 0.0,
				Basis.IDENTITY, false)
	var payee := Color(str(theme.get("payee_color", "ffd0f0")))
	var ph := _num("payee_height", 52)
	var top := to + dir * 10
	_box(Vector3(top.x, ph / 2, top.z), Vector3(7, ph, 7), payee, 2.4, 0.08, 2.0)
	_box(Vector3(top.x, ph + 3, top.z), Vector3(2.5, 6, 2.5), payee, 3.0, 0.4, 0.0)
	# Coin-op machines in rows on the right, doors glowing.
	var m := int(_num("machines", 20))
	for i in m:
		var x := 20.0 + (i % 10) * 4.4
		var z := -22.0 - (i / 10) * 9.0
		_box(Vector3(x, 1.6, z), Vector3(3.2, 3.2, 3.2), p[-1], 1.4, 0.06, 0.0)
		_box(Vector3(x, 1.8, z + 1.62), Vector3(1.6, 1.6, 0.05), p[0], 2.2, 0.35, 0.0)


## The clinic network: low cross-shaped wards, sparse and calm.
func _clinic() -> void:
	var s := _num("spacing", 28)
	var arm: Array = theme.get("arm", [13, 4.2])
	var long := float(arm[0])
	var wide := float(arm[1])
	var p := _palette()
	var n := int(_num("extent", 110) / s)
	for ix in range(-n, n + 1):
		for iz in range(0, int(n * 1.6)):
			var pos := Vector3(ix * s + rng.randf_range(-3, 3), 0, 4 - iz * s + rng.randf_range(-3, 3))
			var h := _range("height", 2.4, 4.5)
			pos.y = h / 2
			var tint: Color = p[0] if rng.randf() < 0.7 else p[2 % p.size()]
			if not _clear(pos, Vector3(long, h, long)):
				continue
			_box(pos, Vector3(long, h, wide), tint)
			_box(pos, Vector3(wide, h, long), tint)
			if rng.randf() < 0.35:
				# A mint cross floating over the ward.
				var cpos := pos + Vector3(0, h / 2 + 4, 0)
				_box(cpos, Vector3(2.6, 0.8, 0.3), p[1 % p.size()], 2.4, 0.5, 0.0)
				_box(cpos, Vector3(0.8, 2.6, 0.3), p[1 % p.size()], 2.4, 0.5, 0.0)


## Kanshin: clusters of five columns like star ratings, nearly all five
## stars. Higher tiers stand taller and closer together.
func _sunny(tier: int) -> void:
	tier = clampi(tier, 1, 5)
	var p := _palette()
	var unlit: Color = p[0]
	var lit: Color = p[1 % p.size()]
	var count := int(_num("clusters", 14) + _num("clusters_per_tier", 9) * (tier - 1))
	var h := _num("height", 6) + _num("height_per_tier", 5) * tier
	var w := _num("column", 1.5)
	var pitch := w + _num("gap", 0.9)
	var placed: Array[Vector3] = []
	var tries := 0
	var reach := 70.0 + tier * 8
	while placed.size() < count and tries < count * 30:
		tries += 1
		var c := Vector3(rng.randf_range(-reach, reach), 0, rng.randf_range(-150, 0))
		if not _clear(c, Vector3(pitch * 5, h, pitch * 5)):
			continue
		if placed.any(func(o): return o.distance_to(c) < pitch * 6):
			continue
		placed.append(c)
		var stars := 5 if rng.randf() < 0.6 else rng.randi_range(1, 4)
		var yaw := rng.randf_range(-0.35, 0.35)
		var rot := Basis(Vector3.UP, yaw)
		var ch := h * rng.randf_range(0.85, 1.15)
		for i in 5:
			var off := rot * Vector3((i - 2) * pitch, 0, 0)
			var on := i < stars
			_box(c + off + Vector3(0, ch / 2, 0), Vector3(w, ch, w), lit if on else unlit,
				1.6 if on else 1.4, -1.0, -1.0, rot, false)
			if on:
				_box(c + off + Vector3(0, ch + 1.3, 0), Vector3(1.1, 1.1, 0.3), lit, 2.6, 0.5, 0.0,
					rot * Basis(Vector3.BACK, PI / 4), false)


## Kanshin Customer Futures: endless rows of identical pods, breathing.
func _kcf() -> void:
	var pod: Array = theme.get("pod", [1.6, 4.2])
	var pitch: Array = theme.get("pitch", [3.2, 6.5])
	var extent: Array = theme.get("extent", [90, 200])
	var d := float(pod[0])
	var pod_len := float(pod[1])
	var tint: Color = _palette()[0]
	var items := []
	var fill := _num("fill", 0.12)
	var energy := _range("energy", 0.8, 0.8)
	var x := -float(extent[0])
	while x <= float(extent[0]):
		var z := 6.0
		while z > -float(extent[1]):
			var pos := Vector3(x, d / 2 + 0.25, z)
			if _clear(pos, Vector3(d, d, pod_len)):
				var basis := Basis(Vector3.RIGHT, PI / 2) \
					* Basis.from_scale(Vector3(d, pod_len / 2, d))
				items.append([Transform3D(basis, pos), tint,
					Color(energy, fill, rng.randf(), 0.4)])
				# Each pod on a low plinth.
				_box(Vector3(x, 0.12, z), Vector3(d + 0.4, 0.24, pod_len + 0.4), tint,
					0.7, 0.05, 0.0)
			z -= float(pitch[1])
		x += float(pitch[0])
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.5
	capsule.height = 2.0
	capsule.radial_segments = 10
	capsule.rings = 2
	add_child(_multimesh(capsule, _solid_material(), items))


## The Makuhari data center: back-to-back rows of tall racks along aisles
## that recede ahead, cable trays overhead, and blinking status lights.
func _racks() -> void:
	var rack: Array = theme.get("rack", [1.6, 9, 1.2])
	var rd := float(rack[0])
	var rh := float(rack[1])
	var rw := float(rack[2])
	var length := _num("length", 220)
	var p := _palette()
	var led := Color(str(theme.get("led_color", "9ff6ff")))
	var leds := []
	for side in [-1, 1]:
		for ax in theme.get("aisles", [14, 28, 42, 56]):
			for row in 2:
				var x: float = side * (float(ax) + rd / 2 + row * (rd + 0.2))
				var facing: float = -side if row == 0 else side
				var z := -2.0
				while z > -length:
					if _box(Vector3(x, rh / 2, z), Vector3(rd, rh, rw), p[row % p.size()],
							-1.0, -1.0, 0.0):
						if z > -150:
							for k in 3:
								var lpos := Vector3(x + facing * (rd / 2 + 0.02),
									rng.randf_range(1.0, rh - 1.0), z + rng.randf_range(-0.35, 0.35))
								leds.append([Transform3D(Basis(Vector3.UP, facing * PI / 2)
									* Basis.from_scale(Vector3(0.22, 0.1, 1)), lpos), led,
									Color(3.0, 1.0, rng.randf(), 0.9)])
					z -= rw + 0.08
			# A cable tray over each pair of rows.
			_box(Vector3(side * (float(ax) + rd + 0.1), rh + 1.4, -length / 2 + 6),
				Vector3(rd * 2 + 0.6, 0.3, length), p[0], 1.0, 0.05, 0.0)
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE
	add_child(_multimesh(quad, _solid_material(false, 3.0), leds))


func _process(delta: float) -> void:
	if _serpent:
		_serpent_phase += delta * _num("serpent_speed", 0.04)
		_update_serpent()
	if _coins:
		_coin_spin += delta
		_update_coins()
