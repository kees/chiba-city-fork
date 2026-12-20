# SPDX-License-Identifier: Apache-2.0
## The knowledge browser, the player's notebook: everything learned, by
## topic, trivia included. Entries come from data/notes.json; new ones
## are tagged until the browser has been opened on them.
class_name NotebookPanel
extends PanelContainer

signal closed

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
	var top := HBoxContainer.new()
	v.add_child(top)
	var head := _label("KNOWLEDGE", 40, Game.COLOR_CYAN, Game.FONT_HEAD)
	head.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(head)
	var known := Game.known_notes()
	var fresh := Game.unread_notes()
	Game.mark_notes_read()
	top.add_child(_label("%d of %d learned" % [known.size(), Game.note_specs().size()], 22,
		Game.COLOR_DIM, Game.FONT_MONO))

	_scroll = ScrollContainer.new()
	_scroll.custom_minimum_size = Vector2(1100, 640)
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 12)
	_scroll.add_child(list)
	if known.is_empty():
		list.add_child(_label("Blank pages. Talk to people; the city is full of things it "
			+ "would rather you did not write down.", 22, Game.COLOR_DIM, Game.FONT_BODY))
	# Topics in the order notes.json first uses them.
	var topics: Array[String] = []
	for id in Game.note_specs():
		var t: String = Game.note_specs()[id]["topic"]
		if t not in topics:
			topics.append(t)
	for topic in topics:
		var ids := known.filter(func(id): return Game.note_specs()[id]["topic"] == topic)
		if ids.is_empty():
			continue
		var th := _label(topic.to_upper(), 24, Game.COLOR_GOLD, Game.FONT_MONO)
		list.add_child(th)
		for id in ids:
			var spec: Dictionary = Game.note_specs()[id]
			var box := VBoxContainer.new()
			box.add_theme_constant_override("separation", 2)
			box.add_child(Game.titled(Game.format_text(spec["title"]), id in fresh, 24))
			var text := _label(Game.format_text(spec["text"]), 20, Game.COLOR_DIM,
				Game.FONT_BODY)
			text.custom_minimum_size = Vector2(1040, 0)
			text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			box.add_child(text)
			list.add_child(box)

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
	elif event.is_action_pressed("ui_down") or event.is_action_pressed("ui_up"):
		# The only focusable control is BACK, so arrow keys scroll the page.
		get_viewport().set_input_as_handled()
		_scroll.scroll_vertical += 90 if event.is_action_pressed("ui_down") else -90
