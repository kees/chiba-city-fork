# SPDX-License-Identifier: Apache-2.0
## The player's goals (data/goals.json, Game.goal_state): the active ones
## under OPEN, then the completed ones greyed out under DONE, in a panel
## sized to the list (scrolling only past the screen's height). Each is
## only named; the
## knowledge browser holds the details.
class_name GoalsPanel
extends PanelContainer

signal closed

## How much of its color a completed goal keeps.
const DONE_ALPHA := 0.45
## The narrowest the panel gets, so a short list still reads as a page.
const MIN_WIDTH := 720

var _scroll: ScrollContainer
var _list: VBoxContainer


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
	v.custom_minimum_size.x = MIN_WIDTH
	v.add_theme_constant_override("separation", 14)
	add_child(v)
	var active := []
	var done := []
	for goal in Game.goal_specs():
		match Game.goal_state(goal):
			"active":
				active.append(goal)
			"done":
				done.append(goal)
	var top := HBoxContainer.new()
	v.add_child(top)
	var head := _label("GOALS", 40, Game.COLOR_CYAN, Game.FONT_HEAD)
	head.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(head)
	top.add_child(_label("%d OPEN  //  %d DONE" % [active.size(), done.size()], 22,
		Game.COLOR_DIM, Game.FONT_MONO))
	# The list scrolls only when it would be taller than the screen (_fit).
	_scroll = ScrollContainer.new()
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_scroll)
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 12)
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.add_child(_list)
	if not active.is_empty():
		_list.add_child(_section("OPEN", Game.COLOR_GOLD))
	for goal in active:
		_list.add_child(_goal(goal, false))
	if not done.is_empty():
		if not active.is_empty():
			var gap := Control.new()
			gap.custom_minimum_size = Vector2(0, 10)
			_list.add_child(gap)
		_list.add_child(_section("DONE", Game.COLOR_DIM))
	for goal in done:
		_list.add_child(_goal(goal, true))
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 6)
	v.add_child(gap)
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
	_fit.call_deferred()


## Size the list to show every goal, or as many as fit on the screen with
## the rest of the panel, and keep the panel centered.
func _fit() -> void:
	await get_tree().process_frame
	if not is_inside_tree():
		return
	_scroll.custom_minimum_size.y = 0
	var others := get_combined_minimum_size().y - _scroll.get_combined_minimum_size().y
	var room := get_viewport_rect().size.y - 40 - others
	_scroll.custom_minimum_size.y = minf(_list.get_combined_minimum_size().y, room)
	reset_size()
	set_anchors_and_offsets_preset(Control.PRESET_CENTER)


## A heading over the open or the completed goals.
func _section(text: String, color: Color) -> Label:
	return _label(text, 20, color, Game.FONT_MONO)


## One goal's line: a marker (filled while open, hollow once done), its
## name, "(optional)" after an optional one, and greyed out once completed.
func _goal(goal: Dictionary, done: bool) -> Control:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 16)
	var mark := _label("\u25c7" if done else "\u25c6", 20,
		Game.COLOR_DIM if done else Game.COLOR_CYAN, Game.FONT_MONO)
	line.add_child(mark)
	line.add_child(_label(goal["text"], 24 if done else 28, Game.COLOR_TEXT, Game.FONT_BODY))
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
