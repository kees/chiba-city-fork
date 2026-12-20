# SPDX-License-Identifier: Apache-2.0
## Esc menu during play: resume, settings, exit to title, quit. Pauses the
## scene tree while open. Game opens it for scenes that define pausable().
class_name PauseMenu
extends CanvasLayer

var _panel: PanelContainer


func _ready() -> void:
	layer = 50
	process_mode = Node.PROCESS_MODE_ALWAYS
	get_tree().paused = true
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.6)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)

	_panel = PanelContainer.new()
	_panel.set_anchors_preset(Control.PRESET_CENTER)
	_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	add_child(_panel)
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 14)
	_panel.add_child(v)
	var head := Label.new()
	head.text = "PAUSED"
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	head.add_theme_font_override("font", Game.FONT_HEAD)
	head.add_theme_font_size_override("font_size", 44)
	head.add_theme_color_override("font_color", Game.COLOR_CYAN)
	v.add_child(head)

	var in_run := get_tree().current_scene.name == "Cyberspace"
	var first := _button(v, "RESUME", close)
	if not in_run:
		_button(v, "ITEMS" + _new_count(Game.unread_items()), _open_items)
		_button(v, "KNOWLEDGE" + _new_count(Game.unread_notes()), _open_notebook)
		_button(v, "DECK", _open_deck)
		_button(v, "SAVE GAME", _open_saves.bind(true))
	_button(v, "LOAD GAME", _open_saves.bind(false))
	_button(v, "SETTINGS", _open_settings)
	_button(v, "ABANDON RUN, EXIT TO TITLE" if in_run else "SAVE AND EXIT TO TITLE",
		_exit_to_title)
	_button(v, "QUIT TO DESKTOP", _quit)
	first.grab_focus.call_deferred()
	Audio.play_sfx("click")


func _button(parent: Control, text: String, action: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(440, 60)
	b.pressed.connect(action)
	b.mouse_entered.connect(func(): Audio.play_sfx("hover"))
	parent.add_child(b)
	return b


func _new_count(unread: Array) -> String:
	return "  (%d new)" % unread.size() if unread.size() > 0 else ""


func close() -> void:
	get_tree().paused = false
	Audio.play_sfx("click")
	queue_free()


func _open_settings() -> void:
	_panel.hide()
	var s := SettingsPanel.new()
	add_child(s)
	s.closed.connect(_panel.show)


func _open_items() -> void:
	_panel.hide()
	var p := ItemsPanel.new()
	add_child(p)
	p.closed.connect(_panel.show)


func _open_notebook() -> void:
	_panel.hide()
	var p := NotebookPanel.new()
	add_child(p)
	p.closed.connect(_panel.show)


func _open_saves(save_mode: bool) -> void:
	_panel.hide()
	var s := SavePanel.new(save_mode)
	add_child(s)
	s.closed.connect(_panel.show)


func _open_deck() -> void:
	_panel.hide()
	var d := DeckPanel.new()
	add_child(d)
	d.closed.connect(func(_confirmed): _panel.show())


func _exit_to_title() -> void:
	if get_tree().current_scene.name != "Cyberspace":
		Game.save_game()
	get_tree().paused = false
	queue_free()
	Game.goto_scene("res://scenes/title.tscn")


func _quit() -> void:
	if get_tree().current_scene.name != "Cyberspace":
		Game.save_game()
	get_tree().quit()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel") and _panel.visible:
		get_viewport().set_input_as_handled()
		close()
