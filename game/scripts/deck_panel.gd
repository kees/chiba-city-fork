# SPDX-License-Identifier: Apache-2.0
## Choose which owned programs to load into the deck's memory. Opened as
## the DECK browser, and before a jack-in when not everything fits.
## Emits closed(true) when confirmed with the primary button.
class_name DeckPanel
extends PanelContainer

signal closed(confirmed: bool)

## Text of the primary button; "" shows only DONE.
var confirm_text := ""
## The key hint beside DONE when opened as a browser (Tab cycle); "" for none.
var browse_hint := ""

var _chosen: Array = []
var _memory_label: Label
var _memory_bar: ProgressBar
var _rows := {}
var _confirm: Button
var _scroll: ScrollContainer
var _body: VBoxContainer


func _init(confirm := "") -> void:
	confirm_text = confirm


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
	_chosen = Game.loadout.duplicate()

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	add_child(v)
	var top := HBoxContainer.new()
	v.add_child(top)
	var head := _label(Game.deck["name"], 40, Game.COLOR_CYAN, Game.FONT_HEAD)
	head.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(head)
	var stats := "%d CYCLES  //  %d INTEGRITY" % [Game.deck["cycles"], Game.deck["integrity"]]
	if int(Game.deck.get("leak", 0)) > 0:
		stats += "  //  LEAKS +%d TRACE / ROUND" % int(Game.deck["leak"])
	top.add_child(_label(stats, 22, Game.COLOR_DIM))
	_memory_label = _label("", 22, Game.COLOR_GOLD)
	v.add_child(_memory_label)
	_memory_bar = ProgressBar.new()
	_memory_bar.show_percentage = false
	_memory_bar.custom_minimum_size = Vector2(0, 10)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(Game.COLOR_GOLD, 0.12)
	var fill := StyleBoxFlat.new()
	fill.bg_color = Game.COLOR_GOLD
	_memory_bar.add_theme_stylebox_override("background", bg)
	_memory_bar.add_theme_stylebox_override("fill", fill)
	v.add_child(_memory_bar)

	# Programs and installed parts scroll when they outgrow the screen
	# (_fit), so the buttons below stay reachable.
	_scroll = ScrollContainer.new()
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_scroll)
	_body = VBoxContainer.new()
	_body.add_theme_constant_override("separation", 12)
	_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.add_child(_body)
	var list := VBoxContainer.new()
	list.add_theme_constant_override("separation", 6)
	_body.add_child(list)
	for id in Combat.programs():
		if Game.programs.has(id):
			list.add_child(_row(id))
	# Each table keeps one set of columns, however long a name.
	Game.align_columns(list.get_children())
	_add_installed(_body)

	var buttons := HBoxContainer.new()
	buttons.add_theme_constant_override("separation", 16)
	buttons.alignment = BoxContainer.ALIGNMENT_END
	v.add_child(buttons)
	if confirm_text != "":
		var cancel := _button("CANCEL")
		cancel.pressed.connect(close.bind(false))
		buttons.add_child(cancel)
		_confirm = _button(confirm_text)
		_confirm.pressed.connect(close.bind(true))
		buttons.add_child(_confirm)
	else:
		if browse_hint != "":
			buttons.add_child(Game.browse_hint(browse_hint))
		_confirm = _button("DONE")
		_confirm.pressed.connect(close.bind(false))
		buttons.add_child(_confirm)
	_confirm.grab_focus.call_deferred()
	_refresh()
	_fit.call_deferred()


## Size the scroll area to show everything, or as much as fits on the screen
## with the rest of the panel, and keep the panel centered.
func _fit() -> void:
	await get_tree().process_frame
	if not is_inside_tree():
		return
	_scroll.custom_minimum_size.y = 0
	var others := get_combined_minimum_size().y - _scroll.get_combined_minimum_size().y
	var room := get_viewport_rect().size.y - 40 - others
	_scroll.custom_minimum_size.y = minf(_body.get_combined_minimum_size().y, room)
	reset_size()
	set_anchors_and_offsets_preset(Control.PRESET_CENTER)


## What the player has bought for the deck and their nervous system (data/
## shops.json "deck" parts, flagged bought_ID): implants from Imai's clinic
## and hardware from Tokiwa, each with what it adds. Nothing when empty.
func _add_installed(v: VBoxContainer) -> void:
	var rows := []
	for shop_id in Game.shops():
		for part in Game.shops()[shop_id].get("deck", []):
			if not Game.has_flag("bought_" + part["id"]):
				continue
			var adds := []
			for stat in ["memory", "cycles", "integrity", "leak"]:
				if int(part.get(stat, 0)) != 0:
					adds.append("%+d %s" % [int(part[stat]), stat.to_upper()])
			# A part with a name is a deck of its own (Game.install_part).
			var kind := "DECK" if part.has("name") else \
				"IMPLANT" if shop_id == "imai" else "HARDWARE"
			rows.append([part["label"], kind, "  ".join(adds)])
	if rows.is_empty():
		return
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 6)
	v.add_child(gap)
	v.add_child(_label("INSTALLED", 22, Game.COLOR_GOLD))
	var table := []
	for r in rows:
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 20)
		var name := _label(r[0], 22, Color.WHITE, Game.FONT_HEAD)
		name.custom_minimum_size = Vector2(300, 0)
		h.add_child(name)
		var kind := _label(r[1], 18, Game.COLOR_DIM)
		kind.custom_minimum_size = Vector2(140, 0)
		h.add_child(kind)
		h.add_child(_label(r[2], 20, Game.COLOR_CYAN))
		v.add_child(h)
		table.append(h)
	Game.align_columns(table)


func _label(text: String, size: int, color: Color, font: Font = Game.FONT_MONO) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


func _button(text: String) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(220, 56)
	b.mouse_entered.connect(func(): Audio.play_sfx("hover"))
	return b


func _row(id: String) -> Control:
	var spec: Dictionary = Combat.programs()[id]
	var level := int(Game.programs[id])
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 18)
	var toggle := CheckButton.new()
	toggle.text = Combat.display_name(id, level)
	toggle.custom_minimum_size = Vector2(230, 0)
	toggle.add_theme_font_override("font", Game.FONT_HEAD)
	toggle.add_theme_font_size_override("font_size", 24)
	# Room between the longest name and its switch.
	toggle.add_theme_constant_override("h_separation", 18)
	toggle.button_pressed = id in _chosen
	toggle.toggled.connect(func(on: bool) -> void:
		Audio.play_sfx("click")
		if on and not id in _chosen:
			_chosen.append(id)
		elif not on:
			_chosen.erase(id)
		_refresh())
	row.add_child(toggle)
	row.add_child(_label("MEM %d" % spec["size"], 20, Game.COLOR_GOLD))
	# The diamond comes from a fallback font, wider than the mono spaces that
	# would pad it, so a fixed width keeps the descriptions in one column.
	var cost := _label("\u25c6".repeat(int(spec["cost"])), 20, Game.COLOR_CYAN)
	cost.custom_minimum_size = Vector2(Game.fs(72), 0)
	row.add_child(cost)
	var desc := _label(Combat.level_spec(id, level)["desc"], 19, Game.COLOR_DIM, Game.FONT_BODY)
	desc.custom_minimum_size = Vector2(760, 0)
	desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	row.add_child(desc)
	_rows[id] = toggle
	return row


func _refresh() -> void:
	var used := Game.memory_used(_chosen)
	var cap := int(Game.deck["memory"])
	_memory_label.text = "MEMORY  %d / %d" % [used, cap]
	_memory_label.add_theme_color_override("font_color",
		Color(1.0, 0.35, 0.35) if used > cap else Game.COLOR_GOLD)
	_memory_bar.max_value = cap
	_memory_bar.value = mini(used, cap)
	var ok := used <= cap and not _chosen.is_empty()
	_confirm.disabled = not ok


## Keep the chosen programs as the loadout, if they fit. Returns whether
## they did. (A browser closing with Tab calls this too.)
func save_loadout() -> bool:
	if Game.memory_used(_chosen) <= int(Game.deck["memory"]) and not _chosen.is_empty():
		# Keep the deck's display order.
		Game.loadout = Combat.programs().keys().filter(func(id): return id in _chosen)
		return true
	return false


func close(confirmed: bool) -> void:
	if not save_loadout() and confirmed:
		return
	Audio.play_sfx("click")
	closed.emit(confirmed)
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		close(false)
