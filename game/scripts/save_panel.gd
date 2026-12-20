# SPDX-License-Identifier: Apache-2.0
## Save to or load from the manual slots. In load mode the autosave is
## listed first. Opened from the pause menu (save and load) and the title
## screen (load).
class_name SavePanel
extends PanelContainer

signal closed

var saving := false
var _list: VBoxContainer
var _status: Label


func _init(save_mode := false) -> void:
	saving = save_mode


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
	head.text = "SAVE GAME" if saving else "LOAD GAME"
	head.add_theme_font_override("font", Game.FONT_HEAD)
	head.add_theme_font_size_override("font_size", 40)
	head.add_theme_color_override("font_color", Game.COLOR_CYAN)
	v.add_child(head)
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 10)
	v.add_child(_list)
	_status = Label.new()
	_status.text = " "
	_status.add_theme_font_override("font", Game.FONT_MONO)
	_status.add_theme_font_size_override("font_size", 20)
	_status.add_theme_color_override("font_color", Game.COLOR_GOLD)
	v.add_child(_status)
	var back := Button.new()
	back.text = "BACK"
	back.custom_minimum_size = Vector2(220, 56)
	back.pressed.connect(close)
	v.add_child(back)
	_fill()
	back.grab_focus.call_deferred()


func _fill() -> void:
	for c in _list.get_children():
		c.queue_free()
	for slot in range(0 if not saving else 1, Game.SAVE_SLOTS + 1):
		_list.add_child(_row(slot))


func _row(slot: int) -> Control:
	var path := Game.slot_path(slot)
	var info := Game.save_info(path)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	var face := Game.framed_portrait(
		Game.portrait_path(int(info.get("portrait", 1))) if not info.is_empty() else "",
		Vector2(64, 80))
	row.add_child(face)
	var b := Button.new()
	b.custom_minimum_size = Vector2(820, 80)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.add_theme_font_override("font", Game.FONT_MONO)
	b.add_theme_font_size_override("font_size", 22)
	var label := "AUTOSAVE" if slot == 0 else "SLOT %d" % slot
	if info.is_empty():
		b.text = "%s   //   EMPTY" % label
		b.disabled = not saving
	else:
		b.text = "%s   //   %s   //   %s\n%s   //   \u00a5%d" % [label,
			info["player_name"], str(info["saved_at"]).replace("T", " ").left(16),
			info["location"], info["money"]]
	b.mouse_entered.connect(func(): Audio.play_sfx("hover"))
	b.pressed.connect(_choose.bind(slot))
	row.add_child(b)
	return row


func _choose(slot: int) -> void:
	Audio.play_sfx("click")
	var path := Game.slot_path(slot)
	if saving:
		Game.save_game(path)
		_status.text = "Saved to slot %d." % slot
		_fill()
		return
	get_tree().paused = false
	Game.continue_game(path)


func close() -> void:
	Audio.play_sfx("click")
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		close()
