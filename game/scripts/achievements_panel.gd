# SPDX-License-Identifier: Apache-2.0
## The Achievements screen, opened from the title screen in builds without
## Steam (achievements.gd): every achievement with its icon, name, and
## description, earned ones lit and the rest greyed; a hidden one shows
## nothing of itself until it is earned.
class_name AchievementsPanel
extends PanelContainer

signal closed

const ICON := 84
## The screen's width: a column as wide as its longest line needs.
const WIDTH := 1080

var _scroll: ScrollContainer


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	anchor_left = 0.5
	anchor_right = 0.5
	offset_left = -WIDTH / 2.0
	offset_right = WIDTH / 2.0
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
	top.add_theme_constant_override("separation", 20)
	v.add_child(top)
	top.add_child(_label("ACHIEVEMENTS", 40, Game.COLOR_CYAN, Game.FONT_HEAD))
	var count := _label("%d / %d" % [Achievements.unlocked_count(), Achievements.all().size()],
		24, Game.COLOR_GOLD, Game.FONT_MONO)
	count.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	count.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	top.add_child(count)
	var back := Button.new()
	back.text = "BACK"
	back.custom_minimum_size = Vector2(180, 52)
	back.pressed.connect(close)
	top.add_child(back)

	_scroll = ScrollContainer.new()
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_scroll)
	var list := VBoxContainer.new()
	list.add_theme_constant_override("separation", 12)
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.add_child(list)
	for a in Achievements.all():
		list.add_child(_row(a))
	back.grab_focus.call_deferred()


## One achievement: its icon, then its name over its description.
func _row(a: Dictionary) -> Control:
	var earned := Achievements.is_unlocked(a["id"])
	var secret: bool = not earned and a.get("hidden", false)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 20)
	if secret:
		# A hidden one shows no picture: a dark tile with a question mark.
		var tile := PanelContainer.new()
		var tsb := StyleBoxFlat.new()
		tsb.bg_color = Color(0.05, 0.06, 0.08)
		tsb.border_color = Color(0.25, 0.28, 0.32)
		tsb.set_border_width_all(2)
		tsb.set_corner_radius_all(8)
		tile.add_theme_stylebox_override("panel", tsb)
		tile.custom_minimum_size = Vector2(ICON, ICON)
		var q := _label("?", 44, Game.COLOR_DIM, Game.FONT_HEAD)
		q.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		q.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		tile.add_child(q)
		row.add_child(tile)
	else:
		var pic := TextureRect.new()
		pic.texture = Achievements.icon(a["id"], earned)
		pic.custom_minimum_size = Vector2(ICON, ICON)
		pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		row.add_child(pic)
	var words := VBoxContainer.new()
	words.alignment = BoxContainer.ALIGNMENT_CENTER
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(words)
	words.add_child(_label("Hidden achievement" if secret else a.get("name", a["id"]), 26,
		Game.COLOR_GOLD if earned else Game.COLOR_TEXT, Game.FONT_HEAD))
	var desc := _label("Keep playing." if secret else a.get("desc", ""), 20,
		Game.COLOR_TEXT if earned else Game.COLOR_DIM, Game.FONT_BODY)
	desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	words.add_child(desc)
	return row


func _label(text: String, size: int, color: Color, font: Font) -> Label:
	var l := Label.new()
	l.text = text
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
