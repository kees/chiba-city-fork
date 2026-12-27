# SPDX-License-Identifier: Apache-2.0
## A shop: new programs, upgrades to owned programs, and deck parts, as
## listed in data/shops.json. Prices come from data/programs.json. The
## shop named in data/resale.json also buys programs pulled from ICE
## (SELL) and offers each one it bought back at the markup, as it does a
## program a won run left in its ICE (missed_ID).
class_name ShopPanel
extends PanelContainer

signal closed

var shop_id := ""
var _spec: Dictionary
var _money: Label
var _list: VBoxContainer
var _scroll: ScrollContainer
var _status: Label


func _init(id := "") -> void:
	shop_id = id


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
	_spec = Game.shops().get(shop_id, {})

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 12)
	add_child(v)
	var top := HBoxContainer.new()
	v.add_child(top)
	var head := _label(_spec.get("name", "SHOP"), 40, Game.COLOR_CYAN, Game.FONT_HEAD)
	head.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(head)
	_money = _label("", 26, Game.COLOR_GOLD)
	top.add_child(_money)
	v.add_child(_label(_spec.get("greeting", ""), 20, Game.COLOR_DIM, Game.FONT_BODY))
	# The list scrolls when the panel would be taller than the screen.
	_scroll = ScrollContainer.new()
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	v.add_child(_scroll)
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 8)
	_scroll.add_child(_list)
	_status = _label(" ", 20, Game.COLOR_GOLD)
	v.add_child(_status)
	var done := Button.new()
	done.text = "DONE"
	done.custom_minimum_size = Vector2(220, 56)
	done.pressed.connect(close)
	v.add_child(done)
	done.grab_focus.call_deferred()
	_fill()


func _label(text: String, size: int, color: Color, font: Font = Game.FONT_MONO) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	return l


## Everything on offer right now: [{label, mem, cyc, desc, price, buy}];
## mem and cyc (a program's memory and cycles per run) are -1 for things
## that are not programs.
func _offers() -> Array:
	var out := []
	for id in _spec.get("programs", []):
		if Game.programs.has(id):
			continue
		var p: Dictionary = Combat.programs()[id]
		var lv := Combat.level_spec(id, 1)
		out.append({"label": id, "mem": int(p["size"]), "cyc": int(p["cost"]),
			"desc": lv["desc"], "price": int(lv.get("price", 0)),
			"buy": _buy_program.bind(id)})
	if _spec.get("upgrades", false):
		for id in Combat.programs():
			if not Game.programs.has(id):
				continue
			var level := int(Game.programs[id])
			if level >= Combat.max_level(id):
				continue
			var next := Combat.level_spec(id, level + 1)
			if not next.has("price"):
				continue
			if next.has("requires") and not Game.has_flag(next["requires"]):
				continue
			out.append({"label": "%s \u2192 %s" % [Combat.display_name(id, level),
				Combat.display_name(id, level + 1)], "mem": -1,
				"cyc": int(Combat.programs()[id]["cost"]), "desc": next["desc"],
				"price": int(next["price"]), "buy": _upgrade.bind(id)})
	# Pulled programs the player sold here, and those a won run left in its
	# ICE (missed_ID), on offer at the markup.
	if _buys_pulled():
		var resale := Game.resale()
		for id in resale["prices"]:
			if (Game.has_flag("sold_" + id) or Game.has_flag("missed_" + id)) \
					and not Game.programs.has(id):
				var p: Dictionary = Combat.programs()[id]
				out.append({"label": id, "mem": int(p["size"]), "cyc": int(p["cost"]),
					"desc": Combat.level_spec(id, 1)["desc"],
					"price": int(resale["prices"][id]) * int(resale.get("markup", 2)),
					"buy": _buy_back.bind(id)})
	for item in _spec.get("items", []):
		if Game.has_flag("item_" + item["id"]):
			continue
		if item.has("show_if") and not Game.has_flag(item["show_if"]):
			continue
		var ispec: Dictionary = Game.item_specs()[item["id"]]
		out.append({"label": ispec["name"].to_upper(), "mem": -1, "cyc": -1,
			"desc": ispec["desc"],
			"price": int(item["price"]), "buy": func():
				Game.set_flag("item_" + item["id"])
				_status.text = "%s is yours." % ispec["name"]})
	for part in _spec.get("deck", []):
		if Game.has_flag("bought_" + part["id"]):
			continue
		if part.has("requires") and not Game.has_flag(part["requires"]):
			continue
		out.append({"label": part["label"], "mem": -1, "cyc": -1, "desc": part["desc"],
			"price": int(part["price"]), "buy": _buy_part.bind(part)})
	return out


func _fill() -> void:
	_money.text = "\u00a5%d" % Game.money
	for c in _list.get_children():
		c.queue_free()
	var offers := _offers()
	if offers.is_empty():
		_list.add_child(_label("Sold out. Come back when the world has made more.", 22,
			Game.COLOR_DIM, Game.FONT_BODY))
	for offer in offers:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 18)
		var name_label := _label(offer["label"], 24, Game.COLOR_TEXT, Game.FONT_HEAD)
		name_label.custom_minimum_size = Vector2(Game.fs(300), 0)
		row.add_child(name_label)
		row.add_child(_stats(offer["mem"], offer["cyc"]))
		var desc := _label(offer["desc"], 19, Game.COLOR_DIM, Game.FONT_BODY)
		desc.custom_minimum_size = Vector2(640, 0)
		desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		row.add_child(desc)
		var b := Button.new()
		b.text = "\u00a5%d" % offer["price"]
		b.custom_minimum_size = Vector2(150, 48)
		b.disabled = Game.money < offer["price"]
		b.mouse_entered.connect(func(): Audio.play_sfx("hover"))
		b.pressed.connect(func():
			Game.money -= offer["price"]
			offer["buy"].call()
			Audio.play_sfx("win")
			_fill())
		row.add_child(b)
		_list.add_child(row)
	_fill_sell()
	# Offers and sales share one set of columns, however long a name.
	Game.align_columns(_list.get_children())
	_fit.call_deferred()


## A program's memory and its cycles per run, as the deck panel shows
## them ("MEM 2" and cyan diamonds); blank (but as wide) where either is
## -1, so every row's description starts in the same column.
func _stats(mem: int, cyc: int) -> Control:
	var box := HBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	var m := _label("MEM %d" % mem if mem >= 0 else "", 20, Game.COLOR_GOLD)
	m.custom_minimum_size = Vector2(Game.fs(64), 0)
	box.add_child(m)
	# The diamond comes from a fallback font, wider than the mono spaces that
	# would pad it, so a fixed width keeps the descriptions in one column.
	var c := _label("\u25c6".repeat(cyc) if cyc > 0 else "", 20, Game.COLOR_CYAN)
	c.custom_minimum_size = Vector2(Game.fs(72), 0)
	box.add_child(c)
	return box


## Whether this shop buys programs pulled from ICE (data/resale.json).
func _buys_pulled() -> bool:
	return Game.resale().get("shop", "") == shop_id


## Pulled programs the player owns, each with what the shop pays for it.
func _fill_sell() -> void:
	if not _buys_pulled():
		return
	var prices: Dictionary = Game.resale()["prices"]
	var owned := Combat.programs().keys().filter(
		func(id): return prices.has(id) and Game.programs.has(id))
	if owned.is_empty():
		return
	var head := _label("SELL  //  programs pulled from ICE", 22, Game.COLOR_GOLD)
	_list.add_child(head)
	for id in owned:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 18)
		var name_label := _label(id, 24, Game.COLOR_TEXT, Game.FONT_HEAD)
		name_label.custom_minimum_size = Vector2(Game.fs(300), 0)
		row.add_child(name_label)
		var p: Dictionary = Combat.programs()[id]
		row.add_child(_stats(int(p["size"]), int(p["cost"])))
		var desc := _label(Combat.level_spec(id, 1)["desc"], 19, Game.COLOR_DIM, Game.FONT_BODY)
		desc.custom_minimum_size = Vector2(640, 0)
		desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		row.add_child(desc)
		var b := Button.new()
		b.text = "SELL \u00a5%d" % int(prices[id])
		b.custom_minimum_size = Vector2(150, 48)
		b.mouse_entered.connect(func(): Audio.play_sfx("hover"))
		b.pressed.connect(func():
			Game.sell_program(id)
			_status.text = "%s sold. Tokiwa will sell it back, at a markup." % id
			Audio.play_sfx("win")
			_fill())
		row.add_child(b)
		_list.add_child(row)


## Size the list to show every offer, or as many as fit on the screen with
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


func _buy_program(id: String) -> void:
	Game.programs[id] = 1
	var size := int(Combat.programs()[id]["size"])
	if Game.memory_used(Game.loadout) + size <= int(Game.deck["memory"]):
		Game.loadout = Combat.programs().keys().filter(
			func(p): return p in Game.loadout or p == id)
		_status.text = "%s is loaded into your deck." % id
	else:
		_status.text = "%s won't fit in memory yet. Choose a loadout in your DECK." % id


func _buy_back(id: String) -> void:
	Game.set_flag("sold_" + id, false)
	Game.set_flag("missed_" + id, false)
	_buy_program(id)


func _upgrade(id: String) -> void:
	Game.programs[id] = int(Game.programs[id]) + 1
	_status.text = "%s installed." % Combat.display_name(id, Game.programs[id])


func _buy_part(part: Dictionary) -> void:
	Game.install_part(part["id"])
	_status.text = "Installed. %s: %d memory, %d cycles, %d integrity." % [
		Game.deck["name"], Game.deck["memory"], Game.deck["cycles"], Game.deck["integrity"]]


func close() -> void:
	Audio.play_sfx("click")
	Game.save_game()
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		close()
