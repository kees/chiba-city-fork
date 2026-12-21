# SPDX-License-Identifier: Apache-2.0
## The street map: known places drawn over a schematic of the
## neighborhood. Picking one walks there. Places appear as the player
## learns of them (show_if flags in data/map.json).
class_name CityMap
extends Control

signal closed(location: String)

const SIZE := Vector2(1600, 880)

var _data: Dictionary
var _note: Label


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	process_mode = Node.PROCESS_MODE_ALWAYS
	var f := FileAccess.open("res://data/map.json", FileAccess.READ)
	if f:
		var parsed = JSON.parse_string(f.get_as_text())
		_data = parsed if parsed is Dictionary else {}

	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.75)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)

	var board := Panel.new()
	board.set_anchors_preset(Control.PRESET_CENTER)
	board.offset_left = -SIZE.x / 2
	board.offset_right = SIZE.x / 2
	board.offset_top = -SIZE.y / 2
	board.offset_bottom = SIZE.y / 2
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.015, 0.025, 0.04, 0.97)
	sb.border_color = Color(Game.COLOR_CYAN, 0.4)
	sb.set_border_width_all(2)
	board.add_theme_stylebox_override("panel", sb)
	add_child(board)

	var lines := _MapLines.new()
	lines.data = _data
	lines.style = str(Game.test_args.get("map_style", _data.get("style", "survey")))
	lines.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	lines.mouse_filter = Control.MOUSE_FILTER_IGNORE
	board.add_child(lines)

	var title := _label(_data.get("title", "MAP"), 30, Game.COLOR_CYAN, Game.FONT_HEAD)
	title.position = Vector2(40, 28)
	board.add_child(title)
	_note = _label(" ", 22, Game.COLOR_DIM, Game.FONT_BODY)
	_note.position = Vector2(40, SIZE.y - 70)
	board.add_child(_note)

	for place in _data.get("places", []):
		# Where the player stands is always on the map: it is how they stay.
		if place.has("show_if") and not Game.has_flag(place["show_if"]) \
				and place["location"] != Game.location:
			continue
		var m := _marker(place)
		board.add_child(m)
		# Focus starts on where the player is, so Enter stays put.
		if m.get_meta("here"):
			m.grab_focus.call_deferred()


func _label(text: String, size: int, color: Color, font: Font) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _marker(place: Dictionary) -> Control:
	var here: bool = place["location"] == Game.location \
		or (place["id"] == "starlight" and Game.location == "faraday")
	var label: String = place["label"]
	for flag in place.get("label_if", {}):
		if Game.has_flag(flag):
			label = place["label_if"][flag]
	var b := Button.new()
	var dot := "\u25c9" if here else "\u25cf"
	# Near the right edge, a label reads leftward from its marker.
	var left: bool = place.get("label_side", "right") == "left"
	b.text = (label + "  " + dot) if left else (dot + "  " + label)
	b.flat = true
	b.add_theme_font_override("font", Game.FONT_HEAD)
	b.add_theme_font_size_override("font_size", 26)
	var color := Game.COLOR_GOLD if here else Game.COLOR_TEXT
	b.add_theme_color_override("font_color", color)
	# Cyan only under the pointer. Keyboard focus (which starts on where the
	# player is) shows as the button's box and keeps the marker's color.
	b.add_theme_color_override("font_hover_color", Game.COLOR_CYAN)
	b.add_theme_color_override("font_focus_color", color)
	var pos: Array = place["pos"]
	b.position = Vector2(pos[0], pos[1]) - Vector2(14, 22)
	if left:
		# Its width is only known once it has its font, so keep its right
		# end on the marker whenever it resizes.
		b.resized.connect(func(): b.position.x = pos[0] + 14 - b.size.x)
	b.set_meta("here", here)
	b.mouse_entered.connect(func():
		Audio.play_sfx("hover")
		_note.text = place.get("note", ""))
	b.focus_entered.connect(func(): _note.text = place.get("note", ""))
	# Picking where the player already is closes the map and stays.
	b.pressed.connect(_pick.bind("" if here else place["location"]))
	return b


func _pick(location: String) -> void:
	Audio.play_sfx("click")
	closed.emit(location)
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_pick("")


## The city under the markers: the bay, blocks packed with building
## footprints (towers stepped and lit), streets, a raised rail line, and
## the elevated expressway on its pylons. Generated from a fixed seed, so
## the city is the same every time; kept dim so the places read first.
class _MapLines:
	extends Control
	var data: Dictionary

	const CYAN := Color(0.2, 0.85, 1.0)
	const AMBER := Color(1.0, 0.72, 0.25)
	const MAGENTA := Color(1.0, 0.2, 0.6)
	const RAIL := Color(0.72, 0.55, 1.0)
	const MARGIN := 24.0
	const SHORE := 838.0
	const RAIL_LINE := [Vector2(24, 214), Vector2(560, 214), Vector2(700, 252),
		Vector2(1576, 252)]

	## How the city is drawn: survey, extruded, night, density, or blueprint.
	var style := "survey"
	var _keep_clear: Array[Rect2] = []
	## The generated city: [Rect2 footprint, height 0..1, accent 0..1] each.
	var _buildings: Array = []

	func _draw() -> void:
		var rng := RandomNumberGenerator.new()
		rng.seed = 9170
		_keep_clear = _marker_zones()
		_buildings.clear()
		_draw_backdrop()
		_draw_grid()
		_draw_bay(rng)
		_collect_blocks(rng)
		_draw_buildings()
		_draw_streets()
		_draw_rail()
		_draw_expressway()
		if style == "blueprint":
			_draw_scale_bar()
		for place in data.get("places", []):
			if place.has("show_if") and not Game.has_flag(place["show_if"]) \
					and place["location"] != Game.location:
				continue
			var p := Vector2(place["pos"][0], place["pos"][1])
			draw_circle(p, 9.0, Color(MAGENTA, 0.9))
			draw_arc(p, 16.0, 0, TAU, 32, Color(MAGENTA, 0.4), 2.0)

	## Room for every possible marker and its label, so no building sits
	## under one (all places, known or not, so the city never shifts).
	func _marker_zones() -> Array[Rect2]:
		var zones: Array[Rect2] = []
		for place in data.get("places", []):
			var p := Vector2(place["pos"][0], place["pos"][1])
			var chars := String(place.get("label", "")).length()
			for v in place.get("label_if", {}).values():
				chars = maxi(chars, String(v).length())
			var w := 56 + chars * 14.5
			if place.get("label_side", "right") == "left":
				zones.append(Rect2(p - Vector2(w - 26, 30), Vector2(w, 60)))
			else:
				zones.append(Rect2(p - Vector2(26, 30), Vector2(w, 60)))
		return zones

	## The line color most of the map is drawn in, by style.
	func _ink() -> Color:
		return Color(0.85, 0.93, 1.0) if style == "blueprint" else CYAN

	func _draw_backdrop() -> void:
		if style == "blueprint":
			draw_rect(Rect2(Vector2.ZERO, SIZE), Color(0.04, 0.12, 0.3, 0.97))
		elif style == "night":
			draw_rect(Rect2(Vector2.ZERO, SIZE), Color(0.005, 0.008, 0.015, 0.98))

	func _draw_grid() -> void:
		var a := 0.08 if style == "blueprint" else 0.03
		for x in range(0, int(SIZE.x), 40):
			draw_line(Vector2(x, 0), Vector2(x, SIZE.y), Color(_ink(), a))
		for y in range(0, int(SIZE.y), 40):
			draw_line(Vector2(0, y), Vector2(SIZE.x, y), Color(_ink(), a))

	## Tokyo Bay along the bottom: hatched water, a ragged quay, piers.
	func _draw_bay(rng: RandomNumberGenerator) -> void:
		var water := PackedVector2Array([Vector2(0, SHORE), Vector2(1380, SHORE),
			Vector2(1470, SHORE - 34), Vector2(1576, SHORE - 34), Vector2(SIZE.x, SHORE - 50),
			Vector2(SIZE.x, SIZE.y), Vector2(0, SIZE.y)])
		draw_colored_polygon(water, Color(0.04, 0.12, 0.2, 0.55))
		draw_polyline(water.slice(0, 5), Color(_ink(), 0.3), 2.0)
		for y in range(int(SHORE - 40), int(SIZE.y), 9):
			var x := float(rng.randi_range(0, 60))
			while x < SIZE.x:
				var w := rng.randf_range(20, 70)
				var top := SHORE if x < 1380 else SHORE - 34
				if y > top + 4:
					draw_line(Vector2(x, y), Vector2(x + w, y), Color(CYAN, 0.08), 1.0)
				x += w + rng.randf_range(30, 120)
		for px in [180, 470, 760, 1060, 1310]:
			draw_rect(Rect2(px, SHORE, 22, 30), Color(CYAN, 0.22), false, 1.5)
		draw_string(Game.FONT_MONO, Vector2(60, SIZE.y - 14), "TOKYO BAY",
			HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(CYAN, 0.35))

	## Each block between streets, cut into lots with alleys between them.
	func _collect_blocks(rng: RandomNumberGenerator) -> void:
		var xs: Array[float] = [MARGIN]
		var ys: Array[float] = [MARGIN + 56]
		for s in data.get("streets", []):
			if s[0][0] == s[1][0]:
				xs.append(s[0][0])
			else:
				ys.append(s[0][1])
		xs.append(SIZE.x - MARGIN)
		ys.append(SHORE - 8)
		xs.sort()
		ys.sort()
		for i in xs.size() - 1:
			for j in ys.size() - 1:
				var block := Rect2(xs[i] + 12, ys[j] + 12, xs[i + 1] - xs[i] - 24,
					ys[j + 1] - ys[j] - 24)
				if block.size.x > 30 and block.size.y > 30:
					_lots(block, rng, 0)

	func _lots(r: Rect2, rng: RandomNumberGenerator, depth: int) -> void:
		var small := r.size.x < 70 and r.size.y < 70
		if depth >= 5 or small or (depth >= 2 and rng.randf() < 0.22):
			_building(r, rng)
			return
		var alley := rng.randf_range(5, 9)
		if r.size.x >= r.size.y:
			var cut := r.size.x * rng.randf_range(0.3, 0.7)
			_lots(Rect2(r.position, Vector2(cut - alley / 2, r.size.y)), rng, depth + 1)
			_lots(Rect2(r.position + Vector2(cut + alley / 2, 0),
				Vector2(r.size.x - cut - alley / 2, r.size.y)), rng, depth + 1)
		else:
			var cut := r.size.y * rng.randf_range(0.3, 0.7)
			_lots(Rect2(r.position, Vector2(r.size.x, cut - alley / 2)), rng, depth + 1)
			_lots(Rect2(r.position + Vector2(0, cut + alley / 2),
				Vector2(r.size.x, r.size.y - cut - alley / 2)), rng, depth + 1)

	func _building(r: Rect2, rng: RandomNumberGenerator) -> void:
		if r.size.x < 10 or r.size.y < 10 or _blocked(r):
			return
		# Height: mostly low, a few towers (only on lots big enough).
		var h := rng.randf()
		h = h * h
		if r.size.x > 34 and r.size.y > 34 and rng.randf() < 0.16:
			h = 0.7 + 0.3 * rng.randf()
		_buildings.append([r, h, rng.randf()])

	func _draw_buildings() -> void:
		# Back to front for the extruded style, so nearer blocks overlap.
		var list := _buildings.duplicate()
		if style == "extruded":
			list.sort_custom(func(a, b): return a[0].end.y < b[0].end.y)
		for b in list:
			match style:
				"extruded":
					_extruded(b[0], b[1], b[2])
				"night":
					_night(b[0], b[1], b[2])
				"density":
					_density(b[0], b[1])
				"blueprint":
					_blueprint(b[0], b[1])
				_:
					_survey(b[0], b[1], b[2])

	## Outlines; towers stepped with setbacks and sometimes lit on top.
	func _survey(r: Rect2, h: float, accent: float) -> void:
		var tall := h >= 0.7
		draw_rect(r, Color(CYAN, 0.035 if not tall else 0.07))
		draw_rect(r, Color(CYAN, 0.16 if not tall else 0.32), false, 1.0)
		if tall:
			var t := r
			for k in 1 + int(accent * 3):
				t = t.grow(-minf(t.size.x, t.size.y) * 0.16)
				if t.size.x < 8 or t.size.y < 8:
					break
				draw_rect(t, Color(CYAN, 0.22 + 0.08 * k), false, 1.0)
			if accent < 0.6:
				var neon := MAGENTA if accent < 0.33 else AMBER
				draw_circle(t.get_center(), 2.2, Color(neon, 0.75))
				draw_circle(t.get_center(), 6.0, Color(neon, 0.12))

	## Rising off the plan in 2.5D (roofs shifted up and right by height),
	## in many forms: plain blocks, stepped towers, round towers, spires on
	## podiums, hives of hexagonal pods, domes, and antenna masts. The form
	## comes from the building's own height and accent, so the layout is
	## the same in every style.
	const UP := Vector2(0.45, -1.0)

	func _extruded(r: Rect2, h: float, accent: float) -> void:
		var lift := UP * (3.0 + h * 46.0)
		var edge := Color(CYAN, 0.25 + 0.4 * h)
		var c := r.get_center()
		if h >= 0.7:
			if accent < 0.25:
				# A round tower, a ring of light at its crown.
				var ring := _ngon(c, r.size.x / 2, r.size.y / 2, 16)
				_prism(ring, lift, edge)
				var crown := _ngon(c + lift, r.size.x / 2 - 2, r.size.y / 2 - 2, 16)
				crown.append(crown[0])
				draw_polyline(crown, Color(MAGENTA if accent < 0.12 else AMBER, 0.7), 1.5)
				_antenna(c + lift, 22.0, accent)
			elif accent < 0.45:
				# A needle spire on a low podium.
				var podium := lift * 0.18
				_prism(_rect_poly(r), podium, edge)
				var base := _rect_poly(r.grow(-minf(r.size.x, r.size.y) * 0.22))
				var tip := c + podium + lift * 1.7
				_spire(base, podium, tip, edge)
				draw_circle(tip, 2.0, Color(1.0, 0.2, 0.15, 0.85))
			elif accent < 0.75:
				# Stepped: a smaller block set on a larger one, a mast on top.
				_prism(_rect_poly(r), lift * 0.6, edge)
				var upper := r.grow(-minf(r.size.x, r.size.y) * 0.22)
				var base := _rect_poly(upper)
				for i in base.size():
					base[i] += lift * 0.6
				_prism(base, lift * 0.7, edge)
				_antenna(upper.get_center() + lift * 1.3, 18.0, accent)
			else:
				_prism(_rect_poly(r), lift, edge)
				var neon := MAGENTA if accent < 0.88 else AMBER
				draw_line(r.position + lift + Vector2(0, 2),
					r.position + lift + Vector2(r.size.x, 2), Color(neon, 0.8), 2.0)
				_antenna(c + lift, 14.0, accent)
		elif accent < 0.12 and r.size.x > 28 and r.size.y > 28:
			_hive(r, h, edge)
		elif accent < 0.22 and r.size.x > 20 and r.size.y > 20:
			# A dome: a low drum and a rounded cap.
			_prism(_ngon(c, r.size.x / 2, r.size.y / 2, 14), UP * 4.0, edge)
			var cap := _ngon(c + UP * 4.0, r.size.x / 2 - 3, r.size.y / 2 - 3, 14)
			_prism(cap, UP * (5.0 + h * 10.0), edge)
			var top := _ngon(c + UP * (9.0 + h * 10.0), r.size.x / 4, r.size.y / 4, 10)
			draw_colored_polygon(top, Color(0.1, 0.3, 0.42, 0.95))
		else:
			_prism(_rect_poly(r), lift, edge)

	func _rect_poly(r: Rect2) -> PackedVector2Array:
		return PackedVector2Array([r.position, r.position + Vector2(r.size.x, 0), r.end,
			r.position + Vector2(0, r.size.y)])

	func _ngon(c: Vector2, rx: float, ry: float, n: int, turn := 0.0) -> PackedVector2Array:
		var pts := PackedVector2Array()
		for i in n:
			var a := turn + TAU * i / n
			pts.append(c + Vector2(cos(a) * rx, sin(a) * ry))
		return pts

	## A footprint raised by lift: sides drawn far to near, then the roof.
	func _prism(base: PackedVector2Array, lift: Vector2, edge: Color) -> void:
		var n := base.size()
		var sides := []
		for i in n:
			var a := base[i]
			var b := base[(i + 1) % n]
			sides.append([a, b])
		sides.sort_custom(func(p, q): return p[0].y + p[1].y < q[0].y + q[1].y)
		for s in sides:
			var a: Vector2 = s[0]
			var b: Vector2 = s[1]
			var facing := (b - a).orthogonal().normalized().y
			var shade := 0.06 + 0.05 * clampf(facing, -1.0, 1.0)
			draw_colored_polygon(PackedVector2Array([a, b, b + lift, a + lift]),
				Color(0.02, shade + 0.03, shade + 0.08, 0.96))
			if n <= 6:
				draw_line(a, a + lift, Color(edge, edge.a * 0.5), 1.0)
		var roof := PackedVector2Array()
		for p in base:
			roof.append(p + lift)
		draw_colored_polygon(roof, Color(0.05, 0.16, 0.24, 0.96))
		roof.append(roof[0])
		draw_polyline(roof, edge, 1.0)

	## A pyramid from a raised base to a tip, its faces drawn far to near.
	func _spire(base: PackedVector2Array, raise: Vector2, tip: Vector2, edge: Color) -> void:
		var faces := []
		for i in base.size():
			faces.append([base[i] + raise, base[(i + 1) % base.size()] + raise])
		faces.sort_custom(func(p, q): return p[0].y + p[1].y < q[0].y + q[1].y)
		for f in faces:
			var a: Vector2 = f[0]
			var b: Vector2 = f[1]
			var lit := 0.12 if (b - a).x > 0 else 0.07
			draw_colored_polygon(PackedVector2Array([a, b, tip]), Color(0.03, lit, lit + 0.1, 0.96))
			draw_line(a, tip, Color(edge, edge.a * 0.8), 1.0)

	## A hive: hexagonal pods packed in the lot, each its own height.
	func _hive(r: Rect2, h: float, edge: Color) -> void:
		var s := minf(r.size.x, r.size.y) / 4.0
		var cells := []
		var row := 0
		var y := r.position.y + s
		while y < r.end.y - s * 0.5:
			var x := r.position.x + s + (s * 0.87 if row % 2 else 0.0)
			while x < r.end.x - s * 0.5:
				cells.append(Vector2(x, y))
				x += s * 1.74
			y += s * 1.5
			row += 1
		cells.sort_custom(func(a, b): return a.y < b.y)
		for k in cells.size():
			var c: Vector2 = cells[k]
			var lift := UP * (4.0 + h * 12.0 + float((k * 7) % 5) * 2.5)
			_prism(_ngon(c, s * 0.92, s * 0.92, 6, PI / 6), lift, edge)
			if (k * 5) % 7 == 0:
				draw_circle(c + lift, 1.6, Color(AMBER, 0.7))

	## A thin mast with a light at its tip, rising along the same slant as
	## the buildings (UP), with a crossbar level like their roof edges.
	func _antenna(at: Vector2, length: float, accent: float) -> void:
		var tip := at + UP * length
		draw_line(at, tip, Color(CYAN, 0.55), 1.0)
		var bar := at + UP * length * 0.4
		draw_line(bar + Vector2(-3, 0), bar + Vector2(3, 0), Color(CYAN, 0.4), 1.0)
		var light := Color(1.0, 0.2, 0.15) if accent < 0.5 else MAGENTA
		draw_circle(tip, 1.8, Color(light, 0.9))
		draw_circle(tip, 5.0, Color(light, 0.15))

	## Dark roofs, a scatter of lit windows, the odd red beacon on a tower.
	func _night(r: Rect2, h: float, accent: float) -> void:
		draw_rect(r, Color(0.02, 0.03, 0.05, 1.0))
		draw_rect(r, Color(CYAN, 0.06 + 0.1 * h), false, 1.0)
		var rng := RandomNumberGenerator.new()
		rng.seed = int(r.position.x * 131 + r.position.y * 17)
		var lit := int(r.get_area() / 260.0 * (0.4 + h))
		for i in lit:
			var p := r.position + Vector2(rng.randf_range(2, r.size.x - 3),
				rng.randf_range(2, r.size.y - 3))
			var warm := rng.randf() < 0.7
			draw_rect(Rect2(p, Vector2(2, 2)),
				Color(AMBER if warm else CYAN, rng.randf_range(0.35, 0.85)))
		if h >= 0.7:
			var c := r.get_center()
			draw_circle(c, 2.5, Color(1.0, 0.15, 0.1, 0.9))
			draw_circle(c, 8.0, Color(1.0, 0.15, 0.1, 0.12))
			if accent < 0.4:
				draw_rect(r.grow(-3), Color(MAGENTA, 0.5), false, 1.5)

	## Filled by height: low buildings deep blue, towers bright.
	func _density(r: Rect2, h: float) -> void:
		var low := Color(0.04, 0.1, 0.24)
		var mid := Color(0.1, 0.55, 0.8)
		var high := Color(0.85, 0.97, 1.0)
		var c := low.lerp(mid, h / 0.6) if h < 0.6 else mid.lerp(high, (h - 0.6) / 0.4)
		draw_rect(r, Color(c, 0.55 + 0.35 * h))

	## White line work; towers hatched.
	func _blueprint(r: Rect2, h: float) -> void:
		var ink := _ink()
		draw_rect(r, Color(ink, 0.35 + 0.3 * h), false, 1.0)
		if h >= 0.7:
			var step := 6.0
			var d := 0.0
			while d < r.size.x + r.size.y:
				var a := r.position + Vector2(minf(d, r.size.x), maxf(0.0, d - r.size.x))
				var b := r.position + Vector2(maxf(0.0, d - r.size.y), minf(d, r.size.y))
				draw_line(a, b, Color(ink, 0.25), 1.0)
				d += step

	func _draw_scale_bar() -> void:
		var o := Vector2(SIZE.x - 300, 60)
		var ink := _ink()
		draw_line(o, o + Vector2(200, 0), Color(ink, 0.7), 2.0)
		for k in 5:
			draw_line(o + Vector2(k * 50, -6), o + Vector2(k * 50, 6), Color(ink, 0.7), 1.0)
		draw_string(Game.FONT_MONO, o + Vector2(0, 24), "0      100     200 M",
			HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(ink, 0.7))

	## Keeps buildings off marker labels, the rail line, and the expressway.
	func _blocked(r: Rect2) -> bool:
		for z in _keep_clear:
			if z.intersects(r):
				return true
		var e: Array = data.get("expressway", [])
		if e.size() == 2 and _near_line(r, Vector2(e[0][0], e[0][1]), Vector2(e[1][0], e[1][1]), 26):
			return true
		for k in RAIL_LINE.size() - 1:
			if _near_line(r, RAIL_LINE[k], RAIL_LINE[k + 1], 12):
				return true
		return false

	func _near_line(r: Rect2, a: Vector2, b: Vector2, gap: float) -> bool:
		var g := r.grow(gap)
		for k in 33:
			if g.has_point(a.lerp(b, k / 32.0)):
				return true
		return false

	func _draw_streets() -> void:
		for s in data.get("streets", []):
			var a := Vector2(s[0][0], s[0][1])
			var b := Vector2(s[1][0], s[1][1])
			if style == "night":
				# Streets lit by traffic: a soft amber glow under a bright core.
				draw_line(a, b, Color(AMBER, 0.08), 18.0)
				draw_line(a, b, Color(AMBER, 0.35), 4.0)
				draw_dashed_line(a, b, Color(1.0, 0.95, 0.8, 0.6), 1.5, 6.0)
				continue
			draw_line(a, b, Color(_ink(), 0.22), 12.0)
			draw_dashed_line(a, b, Color(_ink(), 0.35), 1.5, 10.0)

	## A raised rail line on its own viaduct, with two stations.
	func _draw_rail() -> void:
		var line := PackedVector2Array(RAIL_LINE)
		draw_polyline(line, Color(RAIL, 0.12), 12.0)
		for k in line.size() - 1:
			var a := line[k]
			var b := line[k + 1]
			var n := (b - a).normalized().orthogonal() * 4.0
			draw_line(a + n, b + n, Color(RAIL, 0.55), 1.5)
			draw_line(a - n, b - n, Color(RAIL, 0.55), 1.5)
			var steps := int(a.distance_to(b) / 14.0)
			for i in steps:
				var p := a.lerp(b, (i + 0.5) / steps)
				draw_line(p + n * 1.6, p - n * 1.6, Color(RAIL, 0.3), 1.0)
		for st in [[Vector2(300, 214), "KAIGAN"], [Vector2(1100, 252), "SHIN-MINATO"]]:
			var p: Vector2 = st[0]
			draw_rect(Rect2(p - Vector2(30, 9), Vector2(60, 18)), Color(0.02, 0.03, 0.06, 0.95))
			draw_rect(Rect2(p - Vector2(30, 9), Vector2(60, 18)), Color(RAIL, 0.8), false, 1.5)
			draw_string(Game.FONT_MONO, p + Vector2(-30, -16), st[1],
				HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(RAIL, 0.6))
		draw_string(Game.FONT_MONO, line[0] + Vector2(6, 26), "LINE 9 (RAISED)",
			HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(RAIL, 0.45))

	## The expressway, elevated: a deck between two edge lines, carried on
	## pylons, with ramps down to the streets it crosses.
	func _draw_expressway() -> void:
		var e: Array = data.get("expressway", [])
		if e.size() != 2:
			return
		var a := Vector2(e[0][0], e[0][1])
		var b := Vector2(e[1][0], e[1][1])
		var dir := (b - a).normalized()
		var n := dir.orthogonal() * 13.0
		var span := a.distance_to(b)
		for d in range(30, int(span), 64):
			var p := a + dir * d
			draw_rect(Rect2(p - Vector2(4, 4), Vector2(8, 8)), Color(AMBER, 0.35), false, 1.0)
		draw_colored_polygon(PackedVector2Array([a + n, b + n, b - n, a - n]),
			Color(0.08, 0.06, 0.02, 0.85))
		draw_line(a + n, b + n, Color(AMBER, 0.7), 2.0)
		draw_line(a - n, b - n, Color(AMBER, 0.7), 2.0)
		draw_dashed_line(a, b, Color(AMBER, 0.35), 1.0, 14.0)
		for s in data.get("streets", []):
			if s[0][0] != s[1][0]:
				continue
			# A ramp down to each north-south street it crosses.
			var x: float = s[0][0]
			var t := (x - a.x) / (b.x - a.x)
			if t < 0.05 or t > 0.95:
				continue
			var p := a.lerp(b, t)
			var ramp := PackedVector2Array([p + n + dir * 18, p + n + dir * 18 + Vector2(10, 46),
				p + n + dir * 34 + Vector2(10, 46), p + n + dir * 34])
			draw_polyline(ramp, Color(AMBER, 0.4), 1.5)
		draw_string(Game.FONT_MONO, a + Vector2(20, -22), "SHUTO EXPRESSWAY (ELEVATED)",
			HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color(AMBER, 0.6))
