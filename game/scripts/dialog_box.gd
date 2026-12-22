# SPDX-License-Identifier: Apache-2.0
## Runs a compiled dialog (data/dialog/*.json) and displays it.
##
## Usage: await dialog_box.run("hotel", "door")
class_name DialogBox
extends Control

signal advanced
signal chosen(index: int)

const CHARS_PER_SEC := 55.0

var running := false
var _files := {}
var _cast := {}
var _panel: PanelContainer
var _speaker: Label
var _text: RichTextLabel
var _choices: VBoxContainer
var _hint: Label
var _portrait_frame: PanelContainer
var _portrait: TextureRect
var _tween: Tween
var _choosing := false


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	visible = false
	_cast = _load_json("res://data/dialog/cast.json").get("characters", {})

	_panel = PanelContainer.new()
	_panel.anchor_left = 0.0
	_panel.anchor_right = 1.0
	_panel.anchor_top = 1.0
	_panel.anchor_bottom = 1.0
	_panel.offset_left = 140
	_panel.offset_right = -140
	_panel.offset_bottom = -48
	_panel.offset_top = -48
	_panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_panel)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 28)
	_panel.add_child(row)

	# Speaker portrait, in a thin frame tinted with the speaker's color.
	_portrait_frame = PanelContainer.new()
	var frame := StyleBoxFlat.new()
	frame.bg_color = Color(0, 0, 0, 0.6)
	frame.set_border_width_all(2)
	frame.border_color = Game.COLOR_CYAN
	_portrait_frame.add_theme_stylebox_override("panel", frame)
	_portrait_frame.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	row.add_child(_portrait_frame)
	_portrait = TextureRect.new()
	_portrait.custom_minimum_size = Vector2(208, 260)
	_portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_portrait_frame.add_child(_portrait)

	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(box)

	_speaker = Label.new()
	_speaker.add_theme_font_override("font", Game.FONT_HEAD)
	_speaker.add_theme_font_size_override("font_size", 28)
	box.add_child(_speaker)

	_text = RichTextLabel.new()
	_text.bbcode_enabled = true
	_text.fit_content = true
	_text.scroll_active = false
	_text.custom_minimum_size = Vector2(0, 80)
	_text.add_theme_font_size_override("normal_font_size", 30)
	_text.add_theme_font_size_override("italics_font_size", 30)
	_text.add_theme_font_override("italics_font", Game.FONT_BODY)
	_text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(_text)

	_choices = VBoxContainer.new()
	_choices.add_theme_constant_override("separation", 6)
	box.add_child(_choices)

	_hint = Label.new()
	_hint.text = "\u25bc"
	_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_hint.add_theme_color_override("font_color", Game.COLOR_CYAN)
	_hint.add_theme_font_size_override("font_size", 18)
	box.add_child(_hint)
	var blink := create_tween().set_loops()
	blink.tween_property(_hint, "modulate:a", 0.2, 0.6)
	blink.tween_property(_hint, "modulate:a", 1.0, 0.6)


func _load_json(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("cannot open %s" % path)
		return {}
	var data = JSON.parse_string(f.get_as_text())
	return data if data is Dictionary else {}


func has_node_named(file: String, node: String) -> bool:
	return _nodes_of(file).has(node)


func _nodes_of(file: String) -> Dictionary:
	if not _files.has(file):
		_files[file] = _load_json("res://data/dialog/%s.json" % file).get("nodes", {})
	return _files[file]


func run(file: String, node: String) -> void:
	var nodes := _nodes_of(file)
	running = true
	visible = true
	_panel.modulate.a = 0.0
	create_tween().tween_property(_panel, "modulate:a", 1.0, 0.15)
	var target := node
	while target != "" and target != "END":
		if not nodes.has(target):
			push_error("dialog %s has no node %s" % [file, target])
			break
		target = await _exec(nodes[target])
	Audio.stop_voice()
	visible = false
	running = false


## Runs steps; returns "" to continue, or a node name, or "END".
func _exec(steps: Array) -> String:
	for step in steps:
		match step["type"]:
			"line":
				await _show_line(step)
			"choice":
				var options: Array = step["options"].filter(_cond_ok)
				if options.is_empty():
					continue
				var picked: Dictionary = options[await _choose(options)]
				var r := await _exec(picked["body"])
				if r != "":
					return r
			"if":
				var branch: Array = step["then"] if _check(step["cond"]) else step["else"]
				var r := await _exec(branch)
				if r != "":
					return r
			"cmd":
				if step["cmd"] == "shop":
					# The conversation waits while the shop is open.
					hide()
					await Game.open_shop(step["args"][0])
					_reshow()
				elif step["cmd"] == "map":
					hide()
					var where: String = await Game.open_map()
					if where != "":
						Game.travel.call_deferred(where)
						return "END"
					_reshow()
				elif Game.run_command(step["cmd"], step["args"]):
					return "END"
			"goto":
				return step["node"]
	return ""


## Show the box again after a shop or the map. Its contents changed while
## it was hidden (the old choices went away), and a hidden container does
## not track that, so the next choices grew it down off the screen.
func _reshow() -> void:
	show()
	_fit()


## Size the panel to its contents, its bottom edge fixed, so it always grows
## upward. Deferred: new choices report their size a frame later.
func _fit() -> void:
	await get_tree().process_frame
	_panel.offset_top = _panel.offset_bottom - _panel.get_combined_minimum_size().y


## A condition is null (always true), one {flag, negate} dictionary, or an
## array of them that must all hold.
func _check(cond) -> bool:
	if cond == null:
		return true
	if cond is Array:
		return cond.all(_check)
	return Game.has_flag(cond["flag"]) != cond["negate"]


func _cond_ok(option: Dictionary) -> bool:
	return _check(option.get("cond"))


func _show_line(step: Dictionary) -> void:
	var who: Dictionary = _cast.get(step["speaker"], {})
	var said := Game.format_text(step["text"])
	_speaker.visible = step["speaker"] != ""
	_speaker.text = Game.format_text(who.get("name", ""))
	_speaker.add_theme_color_override("font_color",
		Color(who.get("color", "33d9ff")))
	_show_portrait(who)
	if step["speaker"] == "":
		_text.text = "[color=#b8c4d0][i]%s[/i][/color]" % said
	else:
		_text.text = said
	_text.visible_ratio = 0.0
	_hint.visible = true
	Audio.play_voice(step["id"])
	if _tween:
		_tween.kill()
	_tween = create_tween()
	var duration := 0.0 if Settings.text_speed >= 3.9 \
		else said.length() / (CHARS_PER_SEC * Settings.text_speed)
	_tween.tween_property(_text, "visible_ratio", 1.0, duration)
	await advanced


## Show the speaker's portrait; narration keeps the previous one hidden.
func _show_portrait(who: Dictionary) -> void:
	var ref: String = who.get("portrait", "")
	var path := Game.resolve_portrait(ref)
	if path == "" or not ResourceLoader.exists(path):
		_portrait_frame.visible = false
		return
	_portrait.texture = load(path)
	_portrait.material = Game.copy_material() if ref == "@copy" else null
	var sb: StyleBoxFlat = _portrait_frame.get_theme_stylebox("panel")
	sb.border_color = Color(who.get("color", "33d9ff"), 0.8)
	_portrait_frame.visible = true


func _choose(options: Array) -> int:
	_hint.visible = false
	_choosing = true
	for i in options.size():
		var b := Button.new()
		b.text = "%d.  %s" % [i + 1, Game.format_text(options[i]["text"])]
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.add_theme_font_override("font", Game.FONT_BODY)
		b.add_theme_font_size_override("font_size", 26)
		b.pressed.connect(func(): chosen.emit(i))
		b.mouse_entered.connect(func(): Audio.play_sfx("hover"))
		_choices.add_child(b)
	_fit()
	var index: int = await chosen
	Audio.play_sfx("click")
	Audio.stop_voice()
	_choosing = false
	for c in _choices.get_children():
		c.queue_free()
	return index


func _finish_or_advance() -> void:
	if _choosing:
		return
	if _tween and _tween.is_running():
		_tween.kill()
		_text.visible_ratio = 1.0
		return
	Audio.stop_voice()
	advanced.emit()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT \
			and (event.pressed or Game.mobile):
		accept_event()
		if Game.tapped(event):
			_finish_or_advance()


func _unhandled_input(event: InputEvent) -> void:
	if not running:
		return
	if event.is_action_pressed("advance"):
		_finish_or_advance()
		get_viewport().set_input_as_handled()
	elif _choosing and event is InputEventKey and event.pressed:
		var n: int = event.keycode - KEY_1
		if n >= 0 and n < _choices.get_child_count():
			_choices.get_child(n).pressed.emit()
			get_viewport().set_input_as_handled()
