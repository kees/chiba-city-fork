# SPDX-License-Identifier: Apache-2.0
## The Licenses screen, opened from Settings: one tab per section of
## licenses.gd (the game's own licenses, the credits, the fonts, the Godot
## Engine and its bundled components), packed from game/licenses/ (make
## licenses).
class_name LicensesPanel
extends PanelContainer

signal closed

const Licenses := preload("res://scripts/licenses.gd")

var _text: RichTextLabel
var _tabs := {}


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	offset_left = 80
	offset_right = -80
	offset_top = 50
	offset_bottom = -50
	process_mode = Node.PROCESS_MODE_ALWAYS
	var sb: StyleBoxFlat = Game.theme.get_stylebox("panel", "PanelContainer").duplicate()
	sb.bg_color = Color(0.02, 0.025, 0.04, 0.98)
	sb.content_margin_left = 40
	sb.content_margin_right = 40
	sb.content_margin_top = 28
	sb.content_margin_bottom = 28
	add_theme_stylebox_override("panel", sb)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	add_child(v)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 10)
	v.add_child(top)
	var head := Label.new()
	head.text = "LICENSES"
	head.add_theme_font_override("font", Game.FONT_HEAD)
	head.add_theme_font_size_override("font_size", 40)
	head.add_theme_color_override("font_color", Game.COLOR_CYAN)
	head.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(head)
	var back := Button.new()
	back.text = "BACK"
	back.custom_minimum_size = Vector2(180, 52)
	back.pressed.connect(close)
	top.add_child(back)

	var tabs := HFlowContainer.new()
	tabs.add_theme_constant_override("h_separation", 10)
	tabs.add_theme_constant_override("v_separation", 10)
	v.add_child(tabs)
	for s in Licenses.SECTIONS:
		var b := Button.new()
		b.text = s
		b.toggle_mode = true
		b.custom_minimum_size = Vector2(0, 48)
		b.add_theme_font_size_override("font_size", 20)
		b.pressed.connect(_show.bind(s))
		tabs.add_child(b)
		_tabs[s] = b

	_text = RichTextLabel.new()
	_text.bbcode_enabled = false
	_text.selection_enabled = true
	_text.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_text.add_theme_font_override("normal_font", Game.FONT_MONO)
	_text.add_theme_font_size_override("normal_font_size", 18)
	_text.add_theme_color_override("default_color", Game.COLOR_TEXT)
	v.add_child(_text)
	_show(Licenses.SECTIONS[0])
	back.grab_focus.call_deferred()


func _show(section: String) -> void:
	for s in _tabs:
		_tabs[s].button_pressed = s == section
	_text.text = Licenses.text_for(section)
	_text.scroll_to_line(0)


func close() -> void:
	Audio.play_sfx("click")
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		close()
