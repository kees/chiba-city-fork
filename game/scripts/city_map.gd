# SPDX-License-Identifier: Apache-2.0
## The street map: known places drawn over a schematic of the
## neighborhood. Picking one walks there. Places appear as the player
## learns of them (show_if flags in data/map.json).
class_name CityMap
extends Control

signal closed(location: String)

const SIZE := Vector2(1600, 880)
## Behind text drawn over the city.
const HALO := Color(0.01, 0.02, 0.035, 0.92)
## Labels and their markers: the font size, and the gap between them.
const LABEL_SIZE := 26
const DOT_GAP := "  "

var _data: Dictionary
var _note: Label
var _picked := false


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
	if Game.mobile:
		# A phone scales the whole map to fill the screen, labels and streets
		# together, so labels keep their places. Growing only the text, as
		# the phone hook does elsewhere, ran neighboring labels into each
		# other; each label is marked phone_text so the hook skips it.
		var room := get_viewport_rect().size - Vector2(40, 20)
		board.pivot_offset = SIZE / 2
		board.scale = Vector2.ONE * minf(room.x / SIZE.x, room.y / SIZE.y)

	var lines := _MapLines.new()
	lines.data = _data
	lines.style = str(Game.test_args.get("map_style", _data.get("style", "survey")))
	lines.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	lines.mouse_filter = Control.MOUSE_FILTER_IGNORE
	# The city runs on past the frame; cut it there.
	lines.clip_contents = true
	board.add_child(lines)

	var title := _label(_data.get("title", "MAP"), 30, Game.COLOR_CYAN, Game.FONT_HEAD)
	title.position = Vector2(40, 28)
	board.add_child(title)
	_note = _label(" ", 22, Game.COLOR_DIM, Game.FONT_BODY)
	_note.position = Vector2(40, SIZE.y - 70)
	board.add_child(_note)

	for place in _data.get("places", []):
		if not shown(place):
			continue
		var m := _marker(place)
		board.add_child(m)
		# Focus starts on where the player is, so Enter stays put.
		if m.get_meta("here"):
			m.grab_focus.call_deferred()


## Whether a place is on the map: once the player knows it, and always
## where they stand (it is how they stay).
static func shown(place: Dictionary) -> bool:
	return not place.has("show_if") or Game.has_flag(place["show_if"]) \
		or place["location"] == Game.location


func _label(text: String, size: int, color: Color, font: Font) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	# A dark halo, so the text reads over the buildings.
	l.add_theme_constant_override("outline_size", 10)
	l.add_theme_color_override("font_outline_color", HALO)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.set_meta("phone_text", true)
	return l


func _marker(place: Dictionary) -> Control:
	var here: bool = place["location"] == Game.location
	var label: String = place["label"]
	for flag in place.get("label_if", {}):
		if Game.has_flag(flag):
			label = place["label_if"][flag]
	var b := Button.new()
	var dot := "\u25c9" if here else "\u25cf"
	# Near the right edge, a label reads leftward from its marker.
	var left: bool = place.get("label_side", "right") == "left"
	b.text = (label + DOT_GAP + dot) if left else (dot + DOT_GAP + label)
	b.flat = true
	b.add_theme_font_override("font", Game.FONT_HEAD)
	b.add_theme_font_size_override("font_size", LABEL_SIZE)
	b.add_theme_constant_override("outline_size", 10)
	b.add_theme_color_override("font_outline_color", HALO)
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
	b.set_meta("phone_text", true)
	b.mouse_entered.connect(func():
		Audio.play_sfx("hover")
		_note.text = place.get("note", ""))
	b.focus_entered.connect(func(): _note.text = place.get("note", ""))
	# Picking where the player already is closes the map and stays.
	b.pressed.connect(_pick.bind("" if here else place["location"]))
	return b


## Report the choice once. Whoever opened the map removes it (Game.open_map
## keeps it up until the next place is on screen).
func _pick(location: String) -> void:
	if _picked:
		return
	_picked = true
	Audio.play_sfx("click")
	closed.emit(location)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_pick("")


## The city under the markers: a packed downtown of building footprints
## (towers stepped and lit) between streets that run off the edges of the
## map, the bay, the customs yard on the quay, a raised rail line, and the
## elevated expressway. Every place stands on a building of its own (the
## noodle cart on a street corner, customs in its yard). Generated from a
## fixed seed, so the city is the same every time; kept dim so the places
## read first.
class _MapLines:
	extends Control
	var data: Dictionary

	const CYAN := Color(0.2, 0.85, 1.0)
	const AMBER := Color(1.0, 0.72, 0.25)
	const MAGENTA := Color(1.0, 0.2, 0.6)
	const RAIL := Color(0.72, 0.55, 1.0)
	## The quay, west to east; the bay lies below it.
	const SHORE_LINE := [Vector2(0, 838), Vector2(1380, 838), Vector2(1470, 804),
		Vector2(1576, 804), Vector2(1600, 788)]
	const PIERS := [180, 470, 760, 1030, 1250]
	const RAIL_LINE := [Vector2(0, 214), Vector2(560, 214), Vector2(700, 252),
		Vector2(1600, 252)]
	## How far a block or lot stands back from what borders it.
	const SIDEWALK := 6.0
	const ALLEY := 6.0
	## Landmark forms as [height, accent]: the values that make _extruded
	## draw that form.
	const FORMS := {
		"block": [0.3, 0.9],
		"low": [0.06, 0.9],
		"tower": [0.78, 0.6],
		"neon": [0.72, 0.8],
		"round": [0.76, 0.1],
		"hive": [0.3, 0.05],
		"dome": [0.35, 0.18],
	}

	## How the city is drawn: survey, extruded, night, density, or blueprint.
	var style := "survey"
	## The generated city: [Rect2 footprint, height 0..1, accent 0..1] each.
	var _buildings: Array = []
	## Ground no generated lot may take: the places' own buildings, the
	## customs yard, and the rail viaduct.
	var _reserved: Array[Rect2] = []
	## [Rect2, lowest height] each: buildings reaching into the zone are
	## lowered, down to that height. Around markers, so nothing stands in
	## front of one, and under labels, so no tower is cut off by one.
	var _keep_low: Array = []
	var _yard := Rect2()

	func _draw() -> void:
		var rng := RandomNumberGenerator.new()
		rng.seed = 9170
		_buildings.clear()
		_keep_low = _low_zones()
		_draw_backdrop()
		_draw_grid()
		_draw_bay(rng)
		_collect_blocks(rng)
		_draw_yard()
		_draw_streets()
		_draw_buildings()
		_draw_rail()
		_draw_expressway()
		if style == "blueprint":
			_draw_scale_bar()
		for place in data.get("places", []):
			if not CityMap.shown(place):
				continue
			var p := _pos(place)
			draw_circle(p, 9.0, Color(MAGENTA, 0.9))
			draw_arc(p, 16.0, 0, TAU, 32, Color(MAGENTA, 0.4), 2.0)

	func _pos(place: Dictionary) -> Vector2:
		return Vector2(place["pos"][0], place["pos"][1])

	## Every marker and every label it may show (all places, known or not,
	## so the city never shifts as the player learns of them).
	func _low_zones() -> Array:
		var zones := []
		var font: Font = Game.FONT_HEAD
		var gap := font.get_string_size("\u25cf" + DOT_GAP, HORIZONTAL_ALIGNMENT_LEFT, -1,
			LABEL_SIZE).x
		for place in data.get("places", []):
			var p := _pos(place)
			zones.append([Rect2(p - Vector2(16, 16), Vector2(32, 32)), 0.02])
			var w := 0.0
			for text in [place.get("label", "")] + place.get("label_if", {}).values():
				w = maxf(w, font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1,
					LABEL_SIZE).x)
			var x := p.x - gap - w if place.get("label_side", "right") == "left" else p.x + gap
			zones.append([Rect2(x - 4, p.y - 16, w + 8, 34), 0.25])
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

	## Where the quay is at x: the bay starts below it.
	func _shore_at(x: float) -> float:
		for k in SHORE_LINE.size() - 1:
			var a: Vector2 = SHORE_LINE[k]
			var b: Vector2 = SHORE_LINE[k + 1]
			if x <= b.x:
				return lerpf(a.y, b.y, clampf((x - a.x) / (b.x - a.x), 0.0, 1.0))
		return SHORE_LINE[-1].y

	## Small type with a dark halo, so it reads over the buildings.
	func _tag(at: Vector2, text: String, size: int, color: Color) -> void:
		var halo := Color(0.04, 0.12, 0.3, 0.92) if style == "blueprint" else HALO
		draw_string_outline(Game.FONT_MONO, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, 6,
			halo)
		draw_string(Game.FONT_MONO, at, text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, color)

	## Tokyo Bay along the bottom: hatched water, a ragged quay, piers.
	func _draw_bay(rng: RandomNumberGenerator) -> void:
		var coast := PackedVector2Array(SHORE_LINE)
		var water := coast.duplicate()
		water.append(Vector2(SIZE.x, SIZE.y))
		water.append(Vector2(0, SIZE.y))
		draw_colored_polygon(water, Color(0.04, 0.12, 0.2, 0.55))
		draw_polyline(coast, Color(_ink(), 0.3), 2.0)
		for y in range(int(_shore_at(SIZE.x)), int(SIZE.y), 9):
			var x := float(rng.randi_range(0, 60))
			while x < SIZE.x:
				var w := rng.randf_range(20, 70)
				if y > _shore_at(x) + 4:
					draw_line(Vector2(x, y), Vector2(x + w, y), Color(CYAN, 0.08), 1.0)
				x += w + rng.randf_range(30, 120)
		for px in PIERS:
			draw_rect(Rect2(px, _shore_at(px), 22, 30), Color(CYAN, 0.22), false, 1.5)
		_tag(Vector2(60, SIZE.y - 14), "TOKYO BAY", 16, Color(CYAN, 0.35))

	## Every street as [from, to, width]: avenues wide, lanes narrow. All
	## run off the edge of the map or down to the water.
	func _street_list() -> Array:
		var out := []
		for key in ["streets", "lanes"]:
			for s in data.get(key, []):
				out.append([Vector2(s[0][0], s[0][1]), Vector2(s[1][0], s[1][1]),
					12.0 if key == "streets" else 7.0])
		return out

	## Each block between streets (those along the edges running on past
	## the frame), cut into lots with alleys between them, around the
	## places' own buildings.
	func _collect_blocks(rng: RandomNumberGenerator) -> void:
		var cols := [[-60.0, 0.0], [SIZE.x + 60.0, 0.0]]
		var rows := [[-60.0, 0.0], [SIZE.y + 60.0, 0.0]]
		for s in _street_list():
			var edge: float = s[2] / 2.0 + SIDEWALK
			if s[0].x == s[1].x:
				cols.append([s[0].x, edge])
			else:
				rows.append([s[0].y, edge])
		cols.sort_custom(func(a, b): return a[0] < b[0])
		rows.sort_custom(func(a, b): return a[0] < b[0])
		var blocks: Array[Rect2] = []
		for i in cols.size() - 1:
			var x0: float = cols[i][0] + cols[i][1]
			var x1: float = cols[i + 1][0] - cols[i + 1][1]
			var quay := minf(_shore_at(x0), _shore_at(x1)) - 8.0
			for j in rows.size() - 1:
				var y0: float = rows[j][0] + rows[j][1]
				var y1: float = minf(rows[j + 1][0] - rows[j + 1][1], quay)
				if x1 - x0 > 20 and y1 - y0 > 20:
					blocks.append(Rect2(x0, y0, x1 - x0, y1 - y0))

		_reserved.clear()
		var landmarks := _landmarks(blocks)
		for l in landmarks:
			_reserved.append(l[0].grow(ALLEY))
		if _yard.has_area():
			_reserved.append(_yard)
		for k in RAIL_LINE.size() - 1:
			var a: Vector2 = RAIL_LINE[k]
			var b: Vector2 = RAIL_LINE[k + 1]
			var steps := 1 if a.y == b.y else int(a.distance_to(b) / 16.0) + 1
			for i in steps:
				_reserved.append(Rect2(a.lerp(b, float(i) / steps), Vector2.ZERO)
					.expand(a.lerp(b, float(i + 1) / steps)).grow(14))

		for block in blocks:
			# Each block's own seed, from where it is, so moving a place
			# reshuffles only the blocks it leaves and enters.
			var block_rng := RandomNumberGenerator.new()
			block_rng.seed = 9170 + int(block.position.x) * 1009 + int(block.position.y) * 7
			_lots(block, block_rng, 0)
		_buildings.append_array(landmarks)
		_containers()

	## The building under each place's marker, as [footprint, height,
	## accent]: its form from the place's "building" (size, form, height,
	## accent, and "at", an offset from the marker), set so the marker lands
	## on it and kept inside its block. Also finds the customs yard.
	func _landmarks(blocks: Array[Rect2]) -> Array:
		var out := []
		_yard = Rect2()
		for place in data.get("places", []):
			if place.has("yard"):
				var y: Array = place["yard"]
				_yard = Rect2(y[0], y[1], y[2], y[3])
			var spec: Dictionary = place.get("building", {})
			var form: String = spec.get("form", "block")
			if form == "none":
				continue
			var kind: Array = FORMS.get(form, FORMS["block"])
			var h: float = spec.get("height", kind[0])
			var accent: float = spec.get("accent", kind[1])
			var size: Array = spec.get("size", [48, 40])
			var at: Array = spec.get("at", [0, 0])
			var c := _pos(place) + Vector2(at[0], at[1])
			var home := c
			# Raised, the roof moves up and right: center the whole building
			# on the marker, not just its footprint.
			if style == "extruded":
				c -= _lift(h) * 0.5
			var r := Rect2(c - Vector2(size[0], size[1]) / 2, Vector2(size[0], size[1]))
			for b in blocks:
				if b.has_point(home):
					r.size = r.size.min(b.size)
					r.position = r.position.clamp(b.position, b.end - r.size)
					break
			# Lit once the place is on the map.
			out.append([r, h, accent, CityMap.shown(place)])
		return out

	## What is left of r around z: the strips above and below z at full
	## width, and those beside it between them.
	func _cut(r: Rect2, z: Rect2) -> Array[Rect2]:
		var out: Array[Rect2] = []
		if z.position.y > r.position.y:
			out.append(Rect2(r.position, Vector2(r.size.x, z.position.y - r.position.y)))
		if z.end.y < r.end.y:
			out.append(Rect2(r.position.x, z.end.y, r.size.x, r.end.y - z.end.y))
		var y0 := maxf(r.position.y, z.position.y)
		var y1 := minf(r.end.y, z.end.y)
		if z.position.x > r.position.x:
			out.append(Rect2(r.position.x, y0, z.position.x - r.position.x, y1 - y0))
		if z.end.x < r.end.x:
			out.append(Rect2(z.end.x, y0, r.end.x - z.end.x, y1 - y0))
		return out

	func _lots(r: Rect2, rng: RandomNumberGenerator, depth: int) -> void:
		if r.size.x < 9 or r.size.y < 9:
			return
		for z in _reserved:
			if z.intersects(r):
				for piece in _cut(r, z):
					_lots(piece, rng, depth)
				return
		var small := r.size.x < 60 and r.size.y < 60
		if depth >= 6 or small or (depth >= 2 and rng.randf() < 0.15):
			_building(r, rng)
			return
		var alley := rng.randf_range(4, 7)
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
		# Height: mostly low, a few towers (only on lots big enough).
		var h := rng.randf()
		h = h * h
		if r.size.x > 34 and r.size.y > 34 and rng.randf() < 0.18:
			h = 0.7 + 0.3 * rng.randf()
		var accent := rng.randf()
		# Sheds and warehouses along the quay.
		if r.end.y > _shore_at(r.get_center().x) - 60:
			h = minf(h, 0.3)
		for z in _keep_low:
			var zone: Rect2 = z[0]
			var lowest: float = z[1]
			while h > lowest and _reach(r, h).intersects(zone):
				h = maxf(lowest, h * 0.6)
		_buildings.append([r, h, accent])

	## Rows of containers on the customs yard, clear of the warehouse, the
	## marker, and its label.
	func _containers() -> void:
		if not _yard.has_area():
			return
		var area := Rect2(_yard.position.x + _yard.size.x * 0.55, _yard.position.y + 8,
			_yard.size.x * 0.45 - 8, 52)
		var y := area.position.y
		while y + 10 <= area.end.y:
			var x := area.position.x
			while x + 30 <= area.end.x:
				var c := Rect2(x, y, 30, 10)
				var clear := true
				for z in _reserved:
					if z != _yard and z.intersects(c):
						clear = false
				for z in _keep_low:
					if z[0].intersects(c):
						clear = false
				for s in _street_list():
					if Rect2(s[0], Vector2.ZERO).expand(s[1]).grow(s[2] / 2 + 2).intersects(c):
						clear = false
				if clear:
					_buildings.append([c, 0.03, 0.95])
				x += 34
			y += 16

	## The customs yard: open paving, fenced on the landward sides, and
	## truck bays along the warehouse.
	func _draw_yard() -> void:
		if not _yard.has_area():
			return
		var ink := _ink()
		draw_rect(_yard, Color(ink, 0.035))
		var y := _yard
		var fence := Color(ink, 0.5)
		draw_dashed_line(Vector2(y.position.x, y.end.y), y.position, fence, 1.0, 5.0)
		draw_dashed_line(y.position, Vector2(y.end.x, y.position.y), fence, 1.0, 5.0)
		draw_dashed_line(Vector2(y.end.x, y.position.y), y.end, fence, 1.0, 5.0)
		for b in _buildings:
			var r: Rect2 = b[0]
			if b[1] < 0.1 and r.size.x > 80 and _yard.encloses(r):
				var x := r.position.x + 6
				while x < r.end.x - 4:
					draw_line(Vector2(x, r.end.y + 4), Vector2(x, r.end.y + 20),
						Color(ink, 0.2), 1.0)
					x += 14

	func _draw_buildings() -> void:
		# Back to front for the extruded style, so nearer blocks overlap.
		var list := _buildings.duplicate()
		if style == "extruded":
			list.sort_custom(func(a, b): return a[0].end.y < b[0].end.y)
		for b in list:
			# A known place's own building is picked out in magenta.
			var lit: bool = b.size() > 3 and b[3]
			match style:
				"extruded":
					_extruded(b[0], b[1], b[2], lit)
				"night":
					_night(b[0], b[1], b[2])
				"density":
					_density(b[0], b[1])
				"blueprint":
					_blueprint(b[0], b[1])
				_:
					_survey(b[0], b[1], b[2])
			if lit and style != "extruded":
				draw_rect(b[0], Color(MAGENTA, 0.7), false, 1.5)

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

	## How far a building of height h raises its roof.
	func _lift(h: float) -> Vector2:
		return UP * (3.0 + h * 46.0)

	## All a building may cover when raised: footprint to roof, and the
	## spires and masts above the tall ones.
	func _reach(r: Rect2, h: float) -> Rect2:
		var top := _lift(h) * (1.9 if h >= 0.7 else 1.0)
		return r.merge(Rect2(r.position + top, r.size)).grow(4)

	## The roof color of the building being drawn: darker the lower it is,
	## so towers stand out from the low-rise around them.
	var _roof := Color()
	## Whether the building being drawn is a known place's, walls and all
	## (its marker may sit on a wall rather than the roof).
	var _lit := false

	func _extruded(r: Rect2, h: float, accent: float, lit := false) -> void:
		var lift := _lift(h)
		var edge := Color(CYAN, 0.25 + 0.4 * h)
		_roof = Color(0.03, 0.09, 0.15, 0.96).lerp(Color(0.06, 0.18, 0.27, 0.96),
			clampf(h / 0.8, 0.0, 1.0))
		_lit = lit
		if lit:
			edge = Color(MAGENTA, 0.85)
			_roof = Color(0.17, 0.05, 0.16, 0.96)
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
			var wall := Color(0.02, shade + 0.03, shade + 0.08, 0.96)
			if _lit:
				wall = Color(shade + 0.07, 0.02, shade + 0.06, 0.96)
			draw_colored_polygon(PackedVector2Array([a, b, b + lift, a + lift]), wall)
			if n <= 6:
				draw_line(a, a + lift, Color(edge, edge.a * 0.5), 1.0)
		var roof := PackedVector2Array()
		for p in base:
			roof.append(p + lift)
		draw_colored_polygon(roof, _roof)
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

	## Avenues with a dashed center line, lanes plain. Drawn before the
	## buildings, so a tower hides the street behind it.
	func _draw_streets() -> void:
		for s in _street_list():
			var a: Vector2 = s[0]
			var b: Vector2 = s[1]
			var w: float = s[2]
			if style == "night":
				# Streets lit by traffic: a soft amber glow under a bright core.
				draw_line(a, b, Color(AMBER, 0.08), w * 1.5)
				draw_line(a, b, Color(AMBER, 0.35), w / 3.0)
				if w > 10:
					draw_dashed_line(a, b, Color(1.0, 0.95, 0.8, 0.6), 1.5, 6.0)
				continue
			draw_line(a, b, Color(_ink(), 0.22 if w > 10 else 0.16), w)
			if w > 10:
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
			_tag(p + Vector2(-30, -16), st[1], 14, Color(RAIL, 0.75))
		_tag(line[0] + Vector2(16, 30), "LINE 9 (RAISED)", 14, Color(RAIL, 0.65))

	## The expressway, elevated over the avenue it follows: a dark deck
	## between two edge lines, its name along it.
	func _draw_expressway() -> void:
		var e: Array = data.get("expressway", [])
		if e.size() != 2:
			return
		var a := Vector2(e[0][0], e[0][1])
		var b := Vector2(e[1][0], e[1][1])
		var dir := (b - a).normalized()
		var n := dir.orthogonal() * 13.0
		draw_colored_polygon(PackedVector2Array([a + n, b + n, b - n, a - n]),
			Color(0.08, 0.06, 0.02, 0.85))
		draw_line(a + n, b + n, Color(AMBER, 0.7), 2.0)
		draw_line(a - n, b - n, Color(AMBER, 0.7), 2.0)
		var road := "SHUTO EXPRESSWAY (ELEVATED)"
		var w := Game.FONT_MONO.get_string_size(road, HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x
		draw_dashed_line(a, a + dir * 24, Color(AMBER, 0.35), 1.0, 14.0)
		draw_dashed_line(a + dir * (w + 52), b, Color(AMBER, 0.35), 1.0, 14.0)
		draw_set_transform(a + dir * 38, dir.angle())
		draw_string(Game.FONT_MONO, Vector2(0, 6), road, HORIZONTAL_ALIGNMENT_LEFT, -1, 16,
			Color(AMBER, 0.7))
		draw_set_transform(Vector2.ZERO)
