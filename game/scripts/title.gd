# SPDX-License-Identifier: Apache-2.0
## Title screen and character setup.
extends Control

var name_edit: LineEdit
var pronoun_buttons := {}
var portrait_rect: TextureRect
var portrait_label: Label


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := TextureRect.new()
	bg.texture = load("res://art/bg/hotel_corridor.png")
	bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.modulate = Color(0.35, 0.35, 0.42)
	add_child(bg)
	var shade := ColorRect.new()
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.color = Color(0, 0, 0, 0.35)
	add_child(shade)

	var col := VBoxContainer.new()
	col.set_anchors_preset(Control.PRESET_CENTER_LEFT)
	col.offset_left = 140
	col.offset_top = -330
	col.add_theme_constant_override("separation", 14)
	add_child(col)

	var title := Label.new()
	title.text = "CHIBA CITY FORK"
	title.add_theme_font_override("font", Game.FONT_HEAD)
	title.add_theme_font_size_override("font_size", 132)
	title.add_theme_color_override("font_color", Game.COLOR_TEXT)
	title.add_theme_color_override("font_shadow_color", Color(Game.COLOR_ACCENT, 0.7))
	title.add_theme_constant_override("shadow_offset_x", 4)
	title.add_theme_constant_override("shadow_offset_y", 0)
	col.add_child(title)

	var tag := Label.new()
	tag.text = "Your backup woke up without you."
	tag.add_theme_font_size_override("font_size", 30)
	tag.add_theme_color_override("font_color", Game.COLOR_CYAN)
	col.add_child(tag)

	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 40)
	col.add_child(gap)

	col.add_child(_caption("NAME"))
	name_edit = LineEdit.new()
	name_edit.text = Game.player_name
	name_edit.max_length = 32
	name_edit.custom_minimum_size = Vector2(520, 0)
	name_edit.select_all_on_focus = true
	col.add_child(name_edit)

	col.add_child(_caption("PRONOUNS"))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	col.add_child(row)
	var group := ButtonGroup.new()
	for p in ["she", "he", "they"]:
		var b := Button.new()
		b.text = {"she": "she / her", "he": "he / him", "they": "they / them"}[p]
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = p == Game.pronouns
		b.custom_minimum_size = Vector2(160, 52)
		b.toggled.connect(func(on): if on: Game.pronouns = p)
		row.add_child(b)
		pronoun_buttons[p] = b
	var theme_pressed: StyleBox = Game.theme.get_stylebox("hover", "Button")
	for b in pronoun_buttons.values():
		b.add_theme_stylebox_override("pressed", theme_pressed)

	var gap2 := Control.new()
	gap2.custom_minimum_size = Vector2(0, 24)
	col.add_child(gap2)
	var start := Button.new()
	start.text = "NEW GAME"
	start.custom_minimum_size = Vector2(260, 68)
	start.add_theme_font_size_override("font_size", 30)
	start.pressed.connect(_begin)
	col.add_child(start)
	var row2 := HBoxContainer.new()
	row2.add_theme_constant_override("separation", 10)
	col.add_child(row2)
	if Game.has_save():
		var cont := Button.new()
		cont.text = "CONTINUE"
		cont.custom_minimum_size = Vector2(255, 52)
		cont.pressed.connect(func():
			Audio.play_sfx("click")
			Game.continue_game())
		row2.add_child(cont)
		var load_button := Button.new()
		load_button.text = "LOAD"
		load_button.custom_minimum_size = Vector2(160, 52)
		load_button.pressed.connect(_open_load)
		row2.add_child(load_button)
	var settings := Button.new()
	settings.text = "SETTINGS"
	settings.custom_minimum_size = Vector2(200, 52)
	settings.pressed.connect(_open_settings)
	row2.add_child(settings)
	var quit := Button.new()
	quit.text = "QUIT"
	quit.custom_minimum_size = Vector2(140, 52)
	quit.pressed.connect(func(): get_tree().quit())
	row2.add_child(quit)

	var note := Label.new()
	# The build an export stamped (tools/release.py, data/build.json).
	var version := ""
	var build = JSON.parse_string(FileAccess.get_file_as_string("res://data/build.json"))
	if build is Dictionary:
		version = str(build.get("version", ""))
	note.text = "PROTOTYPE %s //  work in progress" % (version + " " if version != "" else "")
	note.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	note.offset_left = 140
	note.offset_top = -70
	note.add_theme_font_override("font", Game.FONT_MONO)
	note.add_theme_font_size_override("font_size", 20)
	note.add_theme_color_override("font_color", Game.COLOR_DIM)
	add_child(note)

	_build_portrait_picker()
	Audio.play_music("res://audio/music/street_night.ogg", 2.0)


## Right side: the chosen face, large, with arrows to cycle presets.
func _build_portrait_picker() -> void:
	var col := VBoxContainer.new()
	col.set_anchors_preset(Control.PRESET_CENTER_RIGHT)
	col.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	col.offset_right = -180
	col.offset_left = -180
	col.offset_top = -330
	col.add_theme_constant_override("separation", 14)
	add_child(col)
	col.add_child(_caption("APPEARANCE"))
	var frame := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0, 0, 0, 0.7)
	sb.border_color = Color(Game.COLOR_CYAN, 0.6)
	sb.set_border_width_all(2)
	frame.add_theme_stylebox_override("panel", sb)
	col.add_child(frame)
	portrait_rect = TextureRect.new()
	portrait_rect.custom_minimum_size = Vector2(384, 480)
	portrait_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	frame.add_child(portrait_rect)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation", 18)
	col.add_child(row)
	for step in [-1, 1]:
		var b := Button.new()
		b.text = "\u25c0" if step < 0 else "\u25b6"
		b.custom_minimum_size = Vector2(72, 52)
		b.pressed.connect(_cycle_portrait.bind(step))
		row.add_child(b)
		if step < 0:
			portrait_label = _caption("")
			portrait_label.custom_minimum_size = Vector2(120, 0)
			portrait_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			row.add_child(portrait_label)
	_cycle_portrait(0)


func _cycle_portrait(step: int) -> void:
	var order: Array = Game.PORTRAIT_ORDER
	var at := maxi(order.find(Game.portrait), 0)
	at = posmod(at + step, order.size())
	Game.portrait = order[at]
	portrait_rect.texture = load(Game.portrait_path())
	portrait_label.text = "%d / %d" % [at + 1, order.size()]
	if step != 0:
		Audio.play_sfx("click")


func _caption(text: String) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", Game.FONT_MONO)
	l.add_theme_font_size_override("font_size", 20)
	l.add_theme_color_override("font_color", Game.COLOR_DIM)
	return l


func _open_settings() -> void:
	_overlay(SettingsPanel.new())


func _open_load() -> void:
	_overlay(SavePanel.new(false))


## Show a panel over a dimmed title screen until it closes.
func _overlay(panel: Control) -> void:
	Audio.play_sfx("click")
	var layer := CanvasLayer.new()
	layer.layer = 50
	add_child(layer)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.6)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(dim)
	layer.add_child(panel)
	panel.closed.connect(layer.queue_free)


func test_action(action: String) -> void:
	if action == "settings":
		_open_settings()
	elif action == "load":
		_open_load()
	elif action == "continue":
		Game.continue_game()
	elif action.begins_with("licenses"):
		# licenses[:SECTION]: Settings, then the Licenses screen at a tab.
		var settings := SettingsPanel.new()
		_overlay(settings)
		await get_tree().process_frame
		var panel: LicensesPanel = settings._open_licenses()
		if ":" in action:
			await get_tree().process_frame
			panel._show(action.get_slice(":", 1).replace("_", " "))


func _begin() -> void:
	Game.new_game()
	var n := name_edit.text.strip_edges()
	if n != "":
		Game.player_name = n
	Audio.play_sfx("click")
	Game.goto_scene("res://scenes/street.tscn")
