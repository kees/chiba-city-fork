# SPDX-License-Identifier: Apache-2.0
## Animated scene effects for a street location, built from
## data/locations/<id>.fx.json (tools/fx.sh): light groups that dim or go
## out with their spill, small lights, live screens, steam, mirror-ball
## spots, and wet ground. Everything runs on this node's own clock, so it
## stops while the game is paused, and each effect's randomness is
## seeded by its name, so a place behaves the same way every visit.
## Effects stay in small regions of the screen and use no full-screen
## passes: the "Scene effects" setting turns them all off.
class_name SceneFx
extends Node

const STAGE := Vector2(1920, 1080)
const SCREEN_SHADER := preload("res://shaders/fx_screen.gdshader")
const SHIMMER_SHADER := preload("res://shaders/fx_shimmer.gdshader")
const SCREEN_STYLES := {"snow": 0, "scan": 1, "crawl": 2, "flicker": 3, "wipe": 4,
	"pulse": 5, "spin": 6, "sweep": 7, "rain": 8, "fill": 9, "picture": 10}

## Test override for light groups: "" animates them, "full" holds them
## as rendered, "off" holds them dark (--fx=full or --fx=off).
var test_mode := ""
var time := 0.0
var _lights: Array[LightFx] = []
var _animated: Array = []   # objects with step(t, dt)
var _materials: Array[ShaderMaterial] = []
var _nodes: Array[Node] = []
## Effects shown only while a story flag holds ("when" in an effect's
## declaration): [their nodes, the condition]. A light group's node is
## its subtracted light, so a gated group shows as rendered when off.
var _gates: Array = []


## Build the effects for a location under two parents: below (just above
## the background) and above (over the character layers).
func build(location: String, below: Control, above: Control) -> void:
	clear()
	var path := "res://data/locations/%s.fx.json" % location
	if not FileAccess.file_exists(path):
		return
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not parsed is Dictionary:
		push_error("cannot parse %s" % path)
		return
	for spec in parsed.get("effects", []):
		var parent: Control = above if spec.get("over", false) else below
		var rng := RandomNumberGenerator.new()
		rng.seed = hash("%s/%s" % [location, spec["id"]])
		var first := _nodes.size()
		match spec["kind"]:
			"light":
				_add_light(spec, parent, rng)
			"points":
				_add_points(spec, parent, rng)
			"screen":
				_add_screens(spec, parent, rng)
			"shimmer":
				_add_shimmer(spec, parent)
			"steam":
				_add_steam(spec, parent)
			"spots":
				_add_spots(spec, parent, rng)
			_:
				push_error("unknown effect kind %s" % spec["kind"])
		if spec.has("when"):
			_gates.append([_nodes.slice(first), str(spec["when"])])
	_update(0.0)


## Whether a "when" condition holds: flags separated by spaces, each
## "flag" or "!flag" for its absence, all of which must hold.
static func _holds(when: String) -> bool:
	for term in when.split(" ", false):
		var neg := term.begins_with("!")
		if Game.has_flag(term.substr(1) if neg else term) == neg:
			return false
	return true


func clear() -> void:
	for n in _nodes:
		if is_instance_valid(n):
			n.queue_free()
	_nodes.clear()
	_lights.clear()
	_animated.clear()
	_materials.clear()
	_gates.clear()


## For tests: what was built, and what is lit right now.
func dump() -> void:
	print("scene fx: t=%.2f, %d nodes, %d light groups" % [time, _nodes.size(), _lights.size()])
	for n in _nodes:
		if n is Dots:
			var lit := 0
			for c in n.colors:
				lit += 1 if c.a > 0.003 else 0
			print("  dots %s: %d of %d lit, visible %s" % [n.name, lit, n.colors.size(),
				n.is_visible_in_tree()])
		elif n is CPUParticles2D:
			print("  steam at %s: emitting %s, amount %d, scale %.2f, visible %s" % [n.position,
				n.emitting, n.amount, n.scale_amount_min, n.is_visible_in_tree()])
		elif n is CanvasItem:
			print("  %s at %s, visible %s, alpha %.2f" % [n.get_class(), n.get("position"),
				n.is_visible_in_tree(), n.modulate.a])


func _process(delta: float) -> void:
	time += delta
	_update(delta)


func _update(delta: float) -> void:
	for l in _lights:
		var a := l.step(time, delta)
		if test_mode == "full":
			a = 0.0
		elif test_mode == "off":
			a = 1.0
		l.rect.modulate.a = a
		l.rect.visible = a > 0.004
	for m in _materials:
		m.set_shader_parameter("time", time)
	for item in _animated:
		item.step(time, delta)
	# Checked every frame, so an effect follows a conversation's flags at once.
	for g in _gates:
		var on := _holds(g[1])
		for n in g[0]:
			if is_instance_valid(n):
				n.visible = on


func _track(n: Node, parent: Node) -> void:
	parent.add_child(n)
	_nodes.append(n)


static func _rect_of(r: Array) -> Rect2:
	return Rect2(r[0] * STAGE.x, r[1] * STAGE.y, r[2] * STAGE.x, r[3] * STAGE.y)


static func _color(v, fallback := Color.WHITE) -> Color:
	if v is Array and v.size() >= 3:
		return Color(v[0], v[1], v[2], v[3] if v.size() > 3 else 1.0)
	return fallback


static func _range(v, fallback: Vector2) -> Vector2:
	return Vector2(v[0], v[1]) if v is Array and v.size() == 2 else fallback


# ------------------------------------------------------------------ light groups

## The group's light, subtracted from the background: modulate.a is how
## much of it is gone (0 as rendered, 1 dark).
func _add_light(spec: Dictionary, parent: Control, rng: RandomNumberGenerator) -> void:
	var r := TextureRect.new()
	r.texture = load(spec["image"])
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_SCALE
	var box := _rect_of(spec["rect"])
	r.position = box.position
	r.size = box.size
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mat := CanvasItemMaterial.new()
	mat.blend_mode = CanvasItemMaterial.BLEND_MODE_SUB
	r.material = mat
	_track(r, parent)
	_lights.append(LightFx.new(r, spec.get("style", "breathe"), spec.get("params", {}), rng))


## How a light group behaves over time; step() returns how far it is dimmed.
class LightFx:
	var rect: TextureRect
	var style: String
	var p: Dictionary
	var rng: RandomNumberGenerator
	var depth: float
	var next := 0.0        # when the next burst or dip starts
	var until := 0.0       # when the current one ends
	var toggle := 0.0      # next change inside a burst
	var value := 0.0
	var phase := 0.0

	func _init(r: TextureRect, s: String, params: Dictionary, g: RandomNumberGenerator) -> void:
		rect = r
		style = s
		p = params
		rng = g
		depth = p.get("depth", 1.0)
		phase = rng.randf()
		var every := SceneFx._range(p.get("every"), Vector2(4, 10))
		next = rng.randf_range(every.x * 0.3, every.y)

	func step(t: float, _dt: float) -> float:
		match style:
			"flicker":
				# A tired tube: steady, then a burst of stutters now and then.
				if t >= next:
					var burst := SceneFx._range(p.get("burst"), Vector2(0.3, 1.1))
					until = t + rng.randf_range(burst.x, burst.y)
					var every := SceneFx._range(p.get("every"), Vector2(6, 14))
					next = until + rng.randf_range(every.x, every.y)
					toggle = t
				if t < until:
					if t >= toggle:
						value = 0.0 if value > 0.0 else depth * rng.randf_range(0.6, 1.0)
						toggle = t + rng.randf_range(0.03, 0.11)
					return value
				return 0.0
			"buzz":
				# Neon: steady, and every few seconds a quick dip or two. (No
				# constant hum: a group's light can cover most of the frame,
				# and at rest it is not drawn at all.)
				if t >= next:
					until = t + rng.randf_range(0.05, 0.12)
					value = depth * rng.randf_range(0.4, 1.0)
					var every := SceneFx._range(p.get("every"), Vector2(3, 9))
					# Dips come in twos and threes as often as alone.
					next = until + (rng.randf_range(0.04, 0.15) if rng.randf() < 0.5
						else rng.randf_range(every.x, every.y))
				return value if t < until else 0.0
			"breathe":
				var period: float = p.get("period", 5.0)
				return depth * (0.5 - 0.5 * cos(TAU * (t / period + phase)))
			"blink":
				var period: float = p.get("period", 1.6)
				var duty: float = p.get("duty", 0.35)
				var x := fposmod(t / period + phase, 1.0)
				var ramp := 0.04 / period
				var lit := smoothstep(0.0, ramp, x) * (1.0 - smoothstep(duty, duty + ramp, x))
				return depth * (1.0 - lit)
			"waver":
				# A flame or a paper shade: smooth, irregular, never still.
				var speed: float = p.get("speed", 1.0)
				var n := 0.5 + 0.25 * sin(t * 1.7 * speed + phase * 9.0) \
					+ 0.15 * sin(t * 4.3 * speed + phase * 3.0) \
					+ 0.1 * sin(t * 9.1 * speed + phase * 5.0)
				return depth * clampf(n, 0.0, 1.0)
		return 0.0


# ------------------------------------------------------------------ points

static var _dot: GradientTexture2D
static var _core: GradientTexture2D


## A soft round dot for glows, and a harder one for covering a lit pixel.
static func _dot_textures() -> void:
	if _dot:
		return
	for hard in [false, true]:
		var g := Gradient.new()
		g.set_color(0, Color(1, 1, 1, 1))
		g.set_color(1, Color(1, 1, 1, 0))
		if hard:
			g.add_point(0.55, Color(1, 1, 1, 1))
		else:
			g.add_point(0.2, Color(1, 1, 1, 0.6))
		var t := GradientTexture2D.new()
		t.gradient = g
		t.fill = GradientTexture2D.FILL_RADIAL
		t.fill_from = Vector2(0.5, 0.5)
		t.fill_to = Vector2(0.5, 0.0)
		t.width = 64
		t.height = 64
		if hard:
			_core = t
		else:
			_dot = t


func _add_points(spec: Dictionary, parent: Control, rng: RandomNumberGenerator) -> void:
	_dot_textures()
	var pts: Array = spec.get("points", [])
	if pts.is_empty():
		return
	var add := Dots.new()
	var sub := Dots.new()
	add.texture = _dot
	add.core = _core
	add.core_scale = 1.0 / spec.get("params", {}).get("glow", 2.0)
	sub.texture = _core
	var am := CanvasItemMaterial.new()
	am.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	add.material = am
	# A lamp that is off is covered with the background's color around it
	# (tools/fx_finish.py stores it with each point); without one, it is
	# subtracted, which also darkens what is behind it.
	if pts[0].size() < 14:
		var sm := CanvasItemMaterial.new()
		sm.blend_mode = CanvasItemMaterial.BLEND_MODE_SUB
		sub.material = sm
	_track(sub, parent)
	_track(add, parent)
	_animated.append(PointsFx.new(pts, spec.get("style", "random"), spec.get("params", {}),
		rng, add, sub))


## Draws soft dots: positions, radii, and colors set by PointsFx. With a
## core texture, each dot also gets a small hard center, so a lamp reads
## as a lamp and not only as a haze.
class Dots:
	extends Node2D
	var texture: Texture2D
	var core: Texture2D
	var core_scale := 0.3
	var centers := PackedVector2Array()
	var radii := PackedFloat32Array()
	var colors := PackedColorArray()

	func _draw() -> void:
		for i in centers.size():
			if colors[i].a <= 0.003:
				continue
			var r := radii[i]
			draw_texture_rect(texture, Rect2(centers[i] - Vector2(r, r), Vector2(r, r) * 2.0),
				false, colors[i])
			if core:
				var c := maxf(r * core_scale, 1.0)
				draw_texture_rect(core, Rect2(centers[i] - Vector2(c, c), Vector2(c, c) * 2.0),
					false, colors[i])


## Small lights: each point has a value from -1 (its lamp covered, off)
## through 0 (as rendered) to 1 (glowing brighter).
class PointsFx:
	var style: String
	var p: Dictionary
	var rng: RandomNumberGenerator
	var add: Dots
	var sub: Dots
	var n := 0
	var pos := PackedVector2Array()
	var size := PackedFloat32Array()
	var col := PackedColorArray()
	var cover := PackedColorArray()   # what surrounds each lamp; white: subtract
	var world: Array[Vector3] = []
	var group := PackedInt32Array()
	var index := PackedInt32Array()
	var value := PackedFloat32Array()
	var timer := PackedFloat32Array()
	var ring_len := {}
	var tick := 0.0
	var glow: float
	var fever_until := 0.0
	var fever_group := -1
	var fever_next := 0.0

	func _init(pts: Array, s: String, params: Dictionary, g: RandomNumberGenerator,
			a: Dots, b: Dots) -> void:
		style = s
		p = params
		rng = g
		add = a
		sub = b
		glow = p.get("glow", 2.0)
		n = pts.size()
		for q in pts:
			pos.append(Vector2(q[0] * SceneFx.STAGE.x, q[1] * SceneFx.STAGE.y))
			size.append(maxf(q[2] * SceneFx.STAGE.y, 1.0))
			col.append(SceneFx._color(p.get("color"), Color(q[3], q[4], q[5])))
			world.append(Vector3(q[6], q[7], q[8]))
			group.append(int(q[9]))
			index.append(int(q[10]))
			cover.append(Color(q[11], q[12], q[13]) if q.size() >= 14 else Color.WHITE)
			ring_len[int(q[9])] = maxi(ring_len.get(int(q[9]), 0), int(q[10]) + 1)
			value.append(0.0)
			timer.append(rng.randf_range(0.0, 3.0))
		add.centers.resize(n)
		add.radii.resize(n)
		add.colors.resize(n)
		sub.centers.resize(n)
		sub.radii.resize(n)
		sub.colors.resize(n)
		for i in n:
			add.centers[i] = pos[i]
			sub.centers[i] = pos[i]
			add.radii[i] = size[i] * glow
			sub.radii[i] = size[i] * 1.6 + 0.6
		fever_next = rng.randf_range(4.0, 9.0)

	func step(t: float, dt: float) -> void:
		# Small lamps need no more than 20 changes a second.
		tick -= dt
		if tick > 0.0 and dt > 0.0:
			return
		var elapsed := 0.05 - tick if dt > 0.0 else 0.0
		tick = 0.05
		match style:
			"random":
				# Disk activity: each light stays on a while, then stutters off.
				var p_off: float = p.get("off", 0.35)
				for i in n:
					timer[i] -= elapsed
					if timer[i] <= 0.0:
						var off := rng.randf() < p_off
						value[i] = -1.0 if off else rng.randf_range(0.0, 0.5)
						timer[i] = rng.randf_range(0.04, 0.3) if off else rng.randf_range(0.2, 2.5)
			"twinkle":
				# Steady, but now and then one goes out for a moment.
				var rate: float = p.get("rate", 0.25)   # outages per second, all told
				for i in n:
					if value[i] < 0.0:
						timer[i] -= elapsed
						if timer[i] <= 0.0:
							value[i] = 0.0
				if rng.randf() < rate * elapsed:
					var k := rng.randi_range(0, n - 1)
					value[k] = -1.0
					timer[k] = rng.randf_range(0.15, 0.7)
			"chase":
				# Lamps around each machine run in a ring; now and then one
				# machine flashes all its lamps at once.
				var speed: float = p.get("speed", 9.0)
				var tail: float = p.get("tail", 3.0)
				if t >= fever_next:
					fever_group = group[rng.randi_range(0, n - 1)]
					fever_until = t + rng.randf_range(1.2, 2.2)
					fever_next = fever_until + rng.randf_range(5.0, 11.0)
				for i in n:
					var g := group[i]
					var count: int = ring_len[g]
					if g == fever_group and t < fever_until:
						value[i] = 1.0 if int(t * 8.0) % 2 == 0 else 0.15
						continue
					var dir := 1.0 if g % 2 == 0 else -1.0
					var head := fposmod(t * speed * dir + g * 3.7, float(count))
					var behind := fposmod(head - index[i] if dir > 0 else index[i] - head,
						float(count))
					value[i] = clampf(1.0 - behind / tail, 0.0, 1.0)
			"wave":
				# A slow swell running through the room along "wave".
				var dir := SceneFx._range(p.get("wave"), Vector2(0.0, 0.4))
				var period: float = p.get("period", 4.0)
				var depth: float = p.get("depth", 0.8)
				for i in n:
					var ph := world[i].x * dir.x + world[i].y * dir.y
					value[i] = depth * sin(TAU * (t / period - ph))
			"steady":
				# A lamp's glow held at "level" (a light that is new to the
				# scene, such as a turnstile gone green).
				for i in n:
					value[i] = p.get("level", 0.6)
		for i in n:
			var v := value[i]
			add.colors[i] = Color(col[i], maxf(v, 0.0) * 0.8)
			sub.colors[i] = Color(cover[i], maxf(-v, 0.0))
		add.queue_redraw()
		sub.queue_redraw()


# ------------------------------------------------------------------ screens

func _screen_material(shader: Shader, quad: Array, box: Rect2) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = shader
	m.set_shader_parameter("rect_size", box.size)
	for k in 4:
		var c := Vector2(quad[k][0] * STAGE.x, quad[k][1] * STAGE.y) - box.position
		m.set_shader_parameter("c%d" % k, c)
	_materials.append(m)
	return m


static func _quad_box(quad: Array) -> Rect2:
	var lo := Vector2(INF, INF)
	var hi := Vector2(-INF, -INF)
	for c in quad:
		var v := Vector2(c[0] * STAGE.x, c[1] * STAGE.y)
		lo = lo.min(v)
		hi = hi.max(v)
	lo = (lo - Vector2(2, 2)).floor()
	hi = (hi + Vector2(2, 2)).ceil()
	return Rect2(lo, hi - lo)


func _add_screens(spec: Dictionary, parent: Control, rng: RandomNumberGenerator) -> void:
	var p: Dictionary = spec.get("params", {})
	var style: int = SCREEN_STYLES.get(spec.get("style", "scan"), 1)
	var clip := Rect2(Vector2.ZERO, STAGE)
	if spec.has("clip"):
		var c: Array = spec["clip"]
		clip = Rect2(c[0] * STAGE.x, c[1] * STAGE.y, (c[2] - c[0]) * STAGE.x,
			(c[3] - c[1]) * STAGE.y)
	# Seen through an opening at an angle: draw only inside its exact shape.
	var mask: Polygon2D = null
	if spec.has("clip_poly"):
		mask = Polygon2D.new()
		var pts := PackedVector2Array()
		for c in spec["clip_poly"]:
			pts.append(Vector2(c[0] * STAGE.x, c[1] * STAGE.y))
		mask.polygon = pts
		mask.clip_children = CanvasItem.CLIP_CHILDREN_ONLY
		_track(mask, parent)
	# "grow" (fill) draws that many pixels past the quad; its rect already
	# has a two-pixel margin.
	var grow: float = p.get("grow", 2.0)
	for quad in spec.get("quads", []):
		var full := _quad_box(quad).grow(maxf(ceilf(grow) - 2.0, 0.0))
		var box := full.intersection(clip)
		if box.size.x < 1 or box.size.y < 1:
			continue
		var r := ColorRect.new()
		r.position = box.position
		r.size = box.size
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var m := _screen_material(SCREEN_SHADER, quad, box)
		m.set_shader_parameter("style", style)
		m.set_shader_parameter("tint", _color(p.get("color"), Color.WHITE))
		m.set_shader_parameter("strength", p.get("strength", 0.3))
		m.set_shader_parameter("seed", rng.randf())
		m.set_shader_parameter("rows", p.get("rows", 9.0))
		m.set_shader_parameter("speed", p.get("speed", 1.0) * rng.randf_range(0.85, 1.15))
		var area: Array = p.get("area", [0, 0, 1, 1])
		m.set_shader_parameter("area", Vector4(area[0], area[1], area[2], area[3]))
		m.set_shader_parameter("dark_ink", p.get("dark_ink", false))
		m.set_shader_parameter("dim", p.get("dim", 0.0))
		m.set_shader_parameter("grow", grow)
		if p.has("picture"):
			# "@copy": the player's portrait, as the copy wears it.
			var src: String = p["picture"]
			m.set_shader_parameter("picture",
				load(Game.portrait_path() if src == "@copy" else src))
			m.set_shader_parameter("aspect", p.get("aspect", 1.33))
			m.set_shader_parameter("focus", p.get("focus", 0.5))
			m.set_shader_parameter("zoom", p.get("zoom", 1.0))
		r.material = m
		if mask:
			mask.add_child(r)
		else:
			_track(r, parent)
		if style == SCREEN_STYLES["pulse"]:
			_animated.append(Pulse.new(m, p, rng))


## Sets a screen's level now and then, and lets it fade.
class Pulse:
	var m: ShaderMaterial
	var rng: RandomNumberGenerator
	var every: Vector2
	var next := 0.0
	var level := 0.0

	func _init(mat: ShaderMaterial, p: Dictionary, g: RandomNumberGenerator) -> void:
		m = mat
		rng = g
		every = SceneFx._range(p.get("every"), Vector2(1.5, 5.0))
		next = rng.randf_range(0.5, every.y)

	func step(t: float, dt: float) -> void:
		if t >= next:
			level = 1.0
			next = t + rng.randf_range(every.x, every.y)
		level = maxf(level - dt * 1.6, 0.0)
		m.set_shader_parameter("level", level)


func _add_shimmer(spec: Dictionary, parent: Control) -> void:
	var p: Dictionary = spec.get("params", {})
	for quad in spec.get("quads", []):
		var box := _quad_box(quad).intersection(Rect2(Vector2.ZERO, STAGE))
		if box.size.x < 2 or box.size.y < 2:
			continue
		# The shader reads what is already drawn here. A copy of just this
		# rect left part of the strip black (a hard edge where the copy
		# ended, over the harbor gate), so copy the whole frame.
		var copy := BackBufferCopy.new()
		copy.copy_mode = BackBufferCopy.COPY_MODE_VIEWPORT
		_track(copy, parent)
		var r := ColorRect.new()
		r.position = box.position
		r.size = box.size
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var m := _screen_material(SHIMMER_SHADER, quad, box)
		m.set_shader_parameter("amplitude", p.get("amplitude", 3.0))
		r.material = m
		_track(r, parent)
	_add_occluder(spec, parent)


# ------------------------------------------------------------------ steam

static var _puff: GradientTexture2D


func _add_steam(spec: Dictionary, parent: Control) -> void:
	if _puff == null:
		var g := Gradient.new()
		g.set_color(0, Color(1, 1, 1, 1))
		g.set_color(1, Color(1, 1, 1, 0))
		g.add_point(0.35, Color(1, 1, 1, 0.55))
		_puff = GradientTexture2D.new()
		_puff.gradient = g
		_puff.fill = GradientTexture2D.FILL_RADIAL
		_puff.fill_from = Vector2(0.5, 0.5)
		_puff.fill_to = Vector2(0.5, 0.0)
		_puff.width = 64
		_puff.height = 64
	var p: Dictionary = spec.get("params", {})
	var ppm: float = spec["scale"] * STAGE.y   # pixels per meter there
	var life: float = p.get("life", 3.0)
	var s := CPUParticles2D.new()
	s.position = Vector2(spec["at"][0] * STAGE.x, spec["at"][1] * STAGE.y)
	s.amount = int(p.get("amount", 14))
	s.lifetime = life
	s.preprocess = life
	s.randomness = 0.4
	s.texture = _puff
	s.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	s.emission_rect_extents = Vector2(p.get("radius", 0.2) * ppm, 2.0)
	s.direction = Vector2(0, -1)
	s.spread = 10.0
	s.gravity = Vector2(p.get("wind", 0.03) * ppm, -0.02 * ppm)
	var rise: float = p.get("rise", 0.8) * ppm / life
	s.initial_velocity_min = rise * 0.7
	s.initial_velocity_max = rise * 1.1
	s.damping_min = rise * 0.1
	s.damping_max = rise * 0.25
	s.angular_velocity_min = -20.0
	s.angular_velocity_max = 20.0
	var puff: float = p.get("size", 0.25) * ppm / 64.0
	s.scale_amount_min = puff * 0.7
	s.scale_amount_max = puff * 1.1
	var grow := Curve.new()
	grow.add_point(Vector2(0, 0.45))
	grow.add_point(Vector2(1, 1.6))
	s.scale_amount_curve = grow
	var c := _color(p.get("color"), Color(0.9, 0.9, 0.95))
	var alpha: float = p.get("alpha", 0.12)
	var ramp := Gradient.new()
	ramp.set_color(0, Color(c, 0.0))
	ramp.set_color(1, Color(c, 0.0))
	ramp.add_point(0.2, Color(c, alpha))
	ramp.add_point(0.55, Color(c, alpha * 0.6))
	s.color_ramp = ramp
	s.local_coords = true
	_track(s, parent)
	_add_occluder(spec, parent)


## What stands in front of an effect (a stall's signs before its pot's
## steam, a gate on wet ground), cut from the background, drawn over the
## effect so the effect stays behind it.
func _add_occluder(spec: Dictionary, parent: Control) -> void:
	var occ: Dictionary = spec.get("occluder", {})
	if not occ.has("image"):
		return
	var r := TextureRect.new()
	r.texture = load(occ["image"])
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_SCALE
	var rect: Array = occ["rect"]
	r.position = Vector2(rect[0] * STAGE.x, rect[1] * STAGE.y)
	r.size = Vector2(rect[2] * STAGE.x, rect[3] * STAGE.y)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_track(r, parent)


# ------------------------------------------------------------------ spots

func _add_spots(spec: Dictionary, parent: Control, rng: RandomNumberGenerator) -> void:
	_dot_textures()
	var d := Dots.new()
	d.texture = _dot
	var m := CanvasItemMaterial.new()
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	d.material = m
	_track(d, parent)
	_animated.append(SpotsFx.new(spec, d, rng))


## Mirror-ball spots: each follows its projected path around the room
## over one turn of the ball, fading where the camera cannot see it.
class SpotsFx:
	var paths: Array
	var dots: Dots
	var period: float
	var alpha: float
	var colors: Array[Color] = []

	func _init(spec: Dictionary, d: Dots, rng: RandomNumberGenerator) -> void:
		var p: Dictionary = spec.get("params", {})
		paths = spec.get("paths", [])
		dots = d
		period = p.get("period", 40.0)
		alpha = p.get("alpha", 0.35)
		var palette: Array = p.get("colors", [[1, 1, 1]])
		for i in paths.size():
			colors.append(SceneFx._color(palette[rng.randi_range(0, palette.size() - 1)]))
		dots.centers.resize(paths.size())
		dots.radii.resize(paths.size())
		dots.colors.resize(paths.size())

	func step(t: float, _dt: float) -> void:
		for i in paths.size():
			var path: Array = paths[i]
			var steps := path.size()
			var f := fposmod(t / period, 1.0) * steps
			var a: Array = path[int(f) % steps]
			var b: Array = path[(int(f) + 1) % steps]
			var k := f - floorf(f)
			var vis := lerpf(a[3], b[3], k)
			if a[3] == 0 or b[3] == 0:
				# Entering or leaving view: no blend across the gap.
				var only: Array = b if a[3] == 0 else a
				dots.centers[i] = Vector2(only[0] * SceneFx.STAGE.x, only[1] * SceneFx.STAGE.y)
				dots.radii[i] = only[2] * SceneFx.STAGE.y
			else:
				dots.centers[i] = Vector2(lerpf(a[0], b[0], k) * SceneFx.STAGE.x,
					lerpf(a[1], b[1], k) * SceneFx.STAGE.y)
				dots.radii[i] = lerpf(a[2], b[2], k) * SceneFx.STAGE.y
			dots.colors[i] = Color(colors[i], alpha * vis)
		dots.queue_redraw()
