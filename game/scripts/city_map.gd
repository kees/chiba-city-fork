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
	b.text = ("\u25c9  " if here else "\u25cf  ") + label
	b.flat = true
	b.add_theme_font_override("font", Game.FONT_HEAD)
	b.add_theme_font_size_override("font_size", 26)
	var color := Game.COLOR_GOLD if here else Game.COLOR_TEXT
	b.add_theme_color_override("font_color", color)
	b.add_theme_color_override("font_hover_color", Game.COLOR_CYAN)
	b.add_theme_color_override("font_focus_color", Game.COLOR_CYAN)
	var pos: Array = place["pos"]
	b.position = Vector2(pos[0], pos[1]) - Vector2(14, 22)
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


## Streets and the expressway, drawn under the markers.
class _MapLines:
	extends Control
	var data: Dictionary

	func _draw() -> void:
		# A faint survey grid.
		for x in range(0, int(SIZE.x), 40):
			draw_line(Vector2(x, 0), Vector2(x, SIZE.y), Color(0.2, 0.85, 1.0, 0.04))
		for y in range(0, int(SIZE.y), 40):
			draw_line(Vector2(0, y), Vector2(SIZE.x, y), Color(0.2, 0.85, 1.0, 0.04))
		for s in data.get("streets", []):
			draw_line(Vector2(s[0][0], s[0][1]), Vector2(s[1][0], s[1][1]),
				Color(0.2, 0.85, 1.0, 0.35), 10.0)
		var e: Array = data.get("expressway", [])
		if e.size() == 2:
			draw_line(Vector2(e[0][0], e[0][1]), Vector2(e[1][0], e[1][1]),
				Color(1.0, 0.72, 0.25, 0.45), 22.0)
			draw_string(Game.FONT_MONO, Vector2(e[0][0] + 20, e[0][1] - 18),
				"EXPRESSWAY", HORIZONTAL_ALIGNMENT_LEFT, -1, 18,
				Color(1.0, 0.72, 0.25, 0.6))
		for place in data.get("places", []):
			if place.has("show_if") and not Game.has_flag(place["show_if"]):
				continue
			var p := Vector2(place["pos"][0], place["pos"][1])
			draw_circle(p, 9.0, Color(1.0, 0.18, 0.55, 0.9))
			draw_arc(p, 16.0, 0, TAU, 32, Color(1.0, 0.18, 0.55, 0.4), 2.0)
