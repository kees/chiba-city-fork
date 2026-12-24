# SPDX-License-Identifier: Apache-2.0
## Settings form: volumes, text speed, fullscreen, scene effects. Changes
## apply live and are saved when the panel closes.
class_name SettingsPanel
extends PanelContainer

signal closed


func _ready() -> void:
	grow_horizontal = Control.GROW_DIRECTION_BOTH
	grow_vertical = Control.GROW_DIRECTION_BOTH
	set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	process_mode = Node.PROCESS_MODE_ALWAYS
	var sb: StyleBoxFlat = Game.theme.get_stylebox("panel", "PanelContainer").duplicate()
	sb.bg_color = Color(0.02, 0.025, 0.04, 0.97)
	sb.content_margin_left = 48
	sb.content_margin_right = 48
	sb.content_margin_top = 32
	sb.content_margin_bottom = 32
	add_theme_stylebox_override("panel", sb)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	add_child(v)
	var head := Label.new()
	head.text = "SETTINGS"
	head.add_theme_font_override("font", Game.FONT_HEAD)
	head.add_theme_font_size_override("font_size", 40)
	head.add_theme_color_override("font_color", Game.COLOR_CYAN)
	v.add_child(head)

	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 24)
	grid.add_theme_constant_override("v_separation", 12)
	v.add_child(grid)
	for bus in Settings.BUSES:
		var title: String = {"Master": "VOLUME", "Music": "MUSIC", "SFX": "EFFECTS",
			"Voice": "VOICES"}[bus]
		var set_volume := func(x: float) -> void:
			Settings.volume[bus] = x
			Settings.apply()
		_slider_row(grid, title, 0.0, 1.0, Settings.volume[bus], set_volume,
			func(x): return "%d%%" % roundi(x * 100))
	var set_speed := func(x: float) -> void:
		Settings.text_speed = x
	_slider_row(grid, "TEXT SPEED", 0.25, 4.0, Settings.text_speed, set_speed,
		func(x): return "INSTANT" if x >= 3.9 else "%.1fx" % x)

	var fs := CheckButton.new()
	fs.text = "FULLSCREEN"
	fs.button_pressed = Settings.fullscreen
	fs.add_theme_font_override("font", Game.FONT_MONO)
	fs.add_theme_font_size_override("font_size", 22)
	fs.toggled.connect(func(on: bool) -> void:
		Settings.fullscreen = on
		Settings.apply())
	if not Game.mobile:
		v.add_child(fs)

	var fx := CheckButton.new()
	fx.text = "SCENE EFFECTS"
	fx.tooltip_text = "Flickering lights, screens, steam, and rain shimmer. Turn off on slow machines."
	fx.button_pressed = Settings.scene_fx
	fx.add_theme_font_override("font", Game.FONT_MONO)
	fx.add_theme_font_size_override("font_size", 22)
	fx.toggled.connect(func(on: bool) -> void:
		Settings.scene_fx = on
		Settings.display_changed.emit())
	v.add_child(fx)

	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", 12)
	v.add_child(buttons)
	var back := Button.new()
	back.text = "BACK"
	back.custom_minimum_size = Vector2(220, 56)
	back.pressed.connect(close)
	buttons.add_child(back)
	var licenses := Button.new()
	licenses.text = "LICENSES"
	licenses.custom_minimum_size = Vector2(220, 56)
	licenses.pressed.connect(_open_licenses)
	buttons.add_child(licenses)
	# Steam lists achievements itself (steam.gd); every other build here.
	if Achievements.enabled():
		var achievements := Button.new()
		achievements.text = "ACHIEVEMENTS"
		achievements.custom_minimum_size = Vector2(260, 56)
		achievements.pressed.connect(_open_achievements)
		buttons.add_child(achievements)
	back.grab_focus.call_deferred()

	# The build an export stamped (tools/release.py, data/build.json);
	# none in a run from the editor.
	var version := ""
	var build = JSON.parse_string(FileAccess.get_file_as_string("res://data/build.json"))
	if build is Dictionary:
		version = str(build.get("version", ""))
	var note := Label.new()
	note.text = "PROTOTYPE %s//  work in progress" % (version + " " if version != "" else "")
	note.add_theme_font_override("font", Game.FONT_MONO)
	note.add_theme_font_size_override("font_size", 18)
	note.add_theme_color_override("font_color", Game.COLOR_DIM)
	v.add_child(note)


## The licenses, over everything (LicensesPanel); Settings waits beneath.
func _open_licenses() -> LicensesPanel:
	return _open_over(LicensesPanel.new()) as LicensesPanel


## The achievements, over everything (AchievementsPanel), the same way.
func _open_achievements() -> AchievementsPanel:
	return _open_over(AchievementsPanel.new()) as AchievementsPanel


func _open_over(panel: Control) -> Control:
	Audio.play_sfx("click")
	var layer := CanvasLayer.new()
	layer.layer = 100
	layer.process_mode = Node.PROCESS_MODE_ALWAYS
	layer.add_child(panel)
	get_tree().root.add_child(layer)
	set_process_unhandled_input(false)
	panel.closed.connect(func():
		layer.queue_free()
		set_process_unhandled_input(true))
	return panel


func _slider_row(grid: GridContainer, title: String, lo: float, hi: float,
		value: float, on_change: Callable, fmt: Callable) -> void:
	var l := Label.new()
	l.text = title
	l.add_theme_font_override("font", Game.FONT_MONO)
	l.add_theme_font_size_override("font_size", 22)
	l.add_theme_color_override("font_color", Game.COLOR_DIM)
	grid.add_child(l)
	var s := HSlider.new()
	s.min_value = lo
	s.max_value = hi
	s.step = 0.05
	s.value = value
	s.custom_minimum_size = Vector2(360, 32)
	grid.add_child(s)
	var readout := Label.new()
	readout.custom_minimum_size = Vector2(110, 0)
	readout.add_theme_font_override("font", Game.FONT_MONO)
	readout.add_theme_font_size_override("font_size", 22)
	readout.text = fmt.call(value)
	grid.add_child(readout)
	s.value_changed.connect(func(x):
		on_change.call(x)
		readout.text = fmt.call(x))


func close() -> void:
	Settings.save_settings()
	Audio.play_sfx("click")
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		close()
