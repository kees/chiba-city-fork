# SPDX-License-Identifier: Apache-2.0
## The player's goals (data/goals.json, Game.goal_state): the active ones,
## then the completed ones greyed out below. Each is only named; the
## knowledge browser holds the details.
class_name GoalsPanel
extends PanelContainer

signal closed

## How much of its color a completed goal keeps.
const DONE_ALPHA := 0.4

var _scroll: ScrollContainer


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
	v.add_child(_label("GOALS", 40, Game.COLOR_CYAN, Game.FONT_HEAD))
	_scroll = ScrollContainer.new()
	_scroll.custom_minimum_size = Vector2(1000, 640)
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_scroll)
	var list := VBoxContainer.new()
	list.add_theme_constant_override("separation", 14)
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.add_child(list)
	var active := []
	var done := []
	for goal in Game.goal_specs():
		match Game.goal_state(goal):
			"active":
				active.append(goal)
			"done":
				done.append(goal)
	for goal in active:
		list.add_child(_goal(goal, false))
	if not done.is_empty() and not active.is_empty():
		var gap := Control.new()
		gap.custom_minimum_size = Vector2(0, 12)
		list.add_child(gap)
	for goal in done:
		list.add_child(_goal(goal, true))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 24)
	v.add_child(row)
	var back := Button.new()
	back.text = "BACK"
	back.custom_minimum_size = Vector2(220, 56)
	back.pressed.connect(close)
	row.add_child(back)
	row.add_child(Game.browse_hint("TAB  close"))
	back.grab_focus.call_deferred()


## One goal's line: its name, "(optional)" after an optional one, and
## greyed out once completed.
func _goal(goal: Dictionary, done: bool) -> Control:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 14)
	line.add_child(_label(goal["text"], 26, Game.COLOR_TEXT, Game.FONT_BODY))
	if goal.get("optional", false):
		line.add_child(_label("(optional)", 22, Game.COLOR_DIM, Game.FONT_BODY))
	if done:
		line.modulate.a = DONE_ALPHA
	return line


func _label(text: String, size: int, color: Color, font: Font) -> Label:
	var l := Label.new()
	l.text = text
	l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


func close() -> void:
	Audio.play_sfx("click")
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		close()
	elif Game.page_scroll(event, _scroll):
		get_viewport().set_input_as_handled()
