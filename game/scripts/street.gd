# SPDX-License-Identifier: Apache-2.0
## A first-person street location: painted background, scene effects
## (SceneFx), hotspots, light overlays, HUD, and dialog. Data comes from
## data/locations/<id>.json and <id>.fx.json.
extends Control

var data := {}
var regions := {}
var stage: Control
var dialog: DialogBox
var hover_label: Label
var hotspots: Array[Hotspot] = []
var lights: Array[TextureRect] = []
var layers: Array[TextureRect] = []
var hud_status: Label
var hud_money: Label
var busy := false
var scene_fx: SceneFx
var fx_below: Control
var fx_above: Control


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Color.BLACK
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	data = _load_json("res://data/locations/%s.json" % Game.location)
	regions = _load_json(data["regions"])

	stage = Control.new()
	stage.set_anchors_preset(Control.PRESET_CENTER)
	stage.offset_left = -960
	stage.offset_right = 960
	stage.offset_top = -540
	stage.offset_bottom = 540
	add_child(stage)

	var tex := TextureRect.new()
	tex.texture = load(data["background"])
	tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tex.stretch_mode = TextureRect.STRETCH_SCALE
	tex.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	tex.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stage.add_child(tex)

	# Scene effects go just over the background (lights dim with their
	# spill on walls) or over the characters (steam in front of a face).
	fx_below = _fx_parent()
	for spec in data.get("layers", []):
		_add_layer(spec)
	fx_above = _fx_parent()
	scene_fx = SceneFx.new()
	scene_fx.test_mode = str(Game.test_args.get("fx", ""))
	add_child(scene_fx)
	_build_fx()
	Settings.display_changed.connect(_build_fx)
	for spec in data.get("lights", []):
		_add_light(spec)
	if data.get("weather", "") == "rain":
		_add_rain()
	for spec in data["hotspots"]:
		_add_hotspot(spec)
	Game.long_pressed.connect(_toggle_reveal)
	_build_hud()

	dialog = DialogBox.new()
	add_child(dialog)

	hover_label = Label.new()
	hover_label.add_theme_font_override("font", Game.FONT_HEAD)
	hover_label.add_theme_font_size_override("font_size", 26)
	hover_label.add_theme_color_override("font_color", Game.COLOR_CYAN)
	hover_label.add_theme_color_override("font_outline_color", Color.BLACK)
	hover_label.add_theme_constant_override("outline_size", 8)
	hover_label.visible = false
	hover_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(hover_label)

	Audio.play_music(data.get("music", ""))
	var fade := ColorRect.new()
	fade.color = Color.BLACK
	fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fade)
	var tw := create_tween()
	tw.tween_property(fade, "modulate:a", 0.0, 1.2)
	tw.tween_callback(fade.queue_free)

	# Start loading the places the player can go next while they look around.
	Game.prefetch_nearby()
	await get_tree().create_timer(0.8).timeout
	if Game.pending_return:
		Game.pending_return = false
		var flatlined := Game.pending_flatline
		Game.pending_flatline = false
		if flatlined and dialog.has_node_named(data["dialog"], "flatlined"):
			# The clinic, where a flatlined player wakes (Game.jack_out).
			await _talk("flatlined")
		else:
			if flatlined:
				await _talk("flatlined", "runs")
			await _talk(data.get("returned", ""))
	elif not Game.has_flag("visited_" + Game.location):
		Game.set_flag("visited_" + Game.location)
		await _talk(data.get("intro", ""))


func _load_json(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("cannot open %s" % path)
		return {}
	var parsed = JSON.parse_string(f.get_as_text())
	return parsed if parsed is Dictionary else {}


## Whether a layer or hotspot is present, given its show_if / hide_if flags.
func _present(spec: Dictionary) -> bool:
	if spec.has("hide_if") and Game.has_flag(spec["hide_if"]):
		return false
	if spec.has("show_if") and not Game.has_flag(spec["show_if"]):
		return false
	return true


## Falling rain over the painted scene: two particle sheets, a faint far
## one and a brighter near one, slanted a little by the wind. The slant
## is in the direction alone, with each streak turned along its motion:
## rotating the emitter too turned the direction straight back down.
const RAIN_SLANT := -0.22


func _add_rain() -> void:
	for near in [false, true]:
		var rain := CPUParticles2D.new()
		rain.amount = 500 if near else 900
		rain.lifetime = 0.6 if near else 1.1
		rain.preprocess = 1.2
		rain.position = Vector2(1060, -60)
		rain.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
		rain.emission_rect_extents = Vector2(1200, 10)
		rain.direction = Vector2(RAIN_SLANT, 1)
		rain.spread = 2
		rain.gravity = Vector2.ZERO
		rain.initial_velocity_min = 1900.0 if near else 1100.0
		rain.initial_velocity_max = 2300.0 if near else 1400.0
		var streak := GradientTexture2D.new()
		streak.width = 2 if near else 1
		streak.height = 34 if near else 20
		streak.fill_from = Vector2(0, 0)
		streak.fill_to = Vector2(0, 1)
		var g := Gradient.new()
		g.set_color(0, Color(0.75, 0.85, 1.0, 0.0))
		g.set_color(1, Color(0.75, 0.85, 1.0, 0.55 if near else 0.3))
		streak.gradient = g
		rain.texture = streak
		rain.particle_flag_align_y = true
		rain.local_coords = false
		stage.add_child(rain)


func _fx_parent() -> Control:
	var c := Control.new()
	c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stage.add_child(c)
	return c


## (Re)build the scene effects, or none when the setting is off.
func _build_fx() -> void:
	scene_fx.clear()
	if Settings.scene_fx and scene_fx.test_mode != "none":
		scene_fx.build(Game.location, fx_below, fx_above)


## A character or prop rendered as its own transparent layer.
func _add_layer(spec: Dictionary) -> void:
	var rect: Array = regions.get("layers", {}).get(spec["id"], [])
	if rect.size() != 4:
		push_error("no region for layer %s" % spec["id"])
		return
	var r := TextureRect.new()
	r.texture = load(spec["image"])
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_SCALE
	r.position = Vector2(rect[0] * 1920.0, rect[1] * 1080.0)
	r.size = Vector2(rect[2] * 1920.0, rect[3] * 1080.0)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.set_meta("spec", spec)
	r.visible = _present(spec)
	stage.add_child(r)
	layers.append(r)


func _add_hotspot(spec: Dictionary) -> void:
	var rect: Array = regions["hotspots"].get(spec["id"], [])
	if rect.size() != 4:
		push_error("no region for hotspot %s" % spec["id"])
		return
	var h := Hotspot.new()
	h.spec = spec
	h.visible = _present(spec)
	h.position = Vector2(rect[0] * 1920.0, rect[1] * 1080.0)
	h.size = Vector2(rect[2] * 1920.0, rect[3] * 1080.0)
	# A character with its own layer is clickable on its silhouette only,
	# so whatever stands behind it (a door) stays clickable around it.
	for layer in layers:
		if layer.get_meta("spec").get("id") == spec["id"]:
			h.use_layer(layer)
	h.activated.connect(_on_hotspot)
	h.hover_changed.connect(_on_hover)
	stage.add_child(h)
	hotspots.append(h)


func _add_light(spec: Dictionary) -> void:
	var at: Array = regions["markers"].get(spec["marker"], [])
	if at.size() != 2:
		return
	var grad := Gradient.new()
	grad.set_color(0, Color(1, 1, 1, 1))
	grad.set_color(1, Color(1, 1, 1, 0))
	grad.add_point(0.18, Color(1, 1, 1, 0.85))
	var gt := GradientTexture2D.new()
	gt.gradient = grad
	gt.fill = GradientTexture2D.FILL_RADIAL
	gt.fill_from = Vector2(0.5, 0.5)
	gt.fill_to = Vector2(0.5, 0.0)
	gt.width = 128
	gt.height = 128
	var r := TextureRect.new()
	r.texture = gt
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	var size: float = spec.get("size", 60)
	r.size = Vector2(size, size)
	# "offset" nudges the glow from its marker, in 1920x1080 pixels.
	var off: Array = spec.get("offset", [0, 0])
	r.position = Vector2(at[0] * 1920.0 + off[0], at[1] * 1080.0 + off[1]) - r.size / 2
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mat := CanvasItemMaterial.new()
	mat.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	r.material = mat
	r.set_meta("spec", spec)
	stage.add_child(r)
	lights.append(r)
	_update_light(r)
	var pulse := create_tween().set_loops()
	pulse.tween_property(r, "modulate:a", 0.55, 1.1).set_trans(Tween.TRANS_SINE)
	pulse.tween_property(r, "modulate:a", 1.0, 1.1).set_trans(Tween.TRANS_SINE)


func _update_light(r: TextureRect) -> void:
	var spec: Dictionary = r.get_meta("spec")
	var color: String = spec["color"]
	var alts: Dictionary = spec.get("color_if", {})
	for flag in alts:
		if Game.has_flag(flag):
			color = alts[flag]
	r.self_modulate = Color(color)


func _build_hud() -> void:
	var bar := HBoxContainer.new()
	bar.set_anchors_preset(Control.PRESET_TOP_WIDE)
	bar.offset_left = 40
	bar.offset_right = -40
	bar.offset_top = 24
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.add_theme_constant_override("separation", 16)
	add_child(bar)
	bar.add_child(Game.framed_portrait(Game.portrait_path(), Vector2(64, 80)))
	# The player's name, then their money in gold, as the shop and the deck
	# show it.
	for color in [Game.COLOR_DIM, Game.COLOR_GOLD]:
		var l := Label.new()
		l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		l.add_theme_font_override("font", Game.FONT_MONO)
		l.add_theme_font_size_override("font_size", 24)
		l.add_theme_color_override("font_color", color)
		l.add_theme_color_override("font_outline_color", Color.BLACK)
		l.add_theme_constant_override("outline_size", 6)
		bar.add_child(l)
		if color == Game.COLOR_DIM:
			hud_status = l
		else:
			hud_money = l
			l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var right := VBoxContainer.new()
	right.mouse_filter = Control.MOUSE_FILTER_IGNORE
	right.add_theme_constant_override("separation", 6)
	bar.add_child(right)
	var place := Label.new()
	place.text = data.get("name", "")
	place.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	place.add_theme_font_override("font", Game.FONT_HEAD)
	place.add_theme_font_size_override("font_size", 26)
	place.add_theme_color_override("font_color", Game.COLOR_TEXT)
	place.add_theme_color_override("font_outline_color", Color.BLACK)
	place.add_theme_constant_override("outline_size", 6)
	right.add_child(place)
	# The browsers, each with a badge while something in it is new.
	var browse := HBoxContainer.new()
	browse.alignment = BoxContainer.ALIGNMENT_END
	browse.mouse_filter = Control.MOUSE_FILTER_IGNORE
	browse.add_theme_constant_override("separation", 14)
	right.add_child(browse)
	hud_items = _browse_button(browse, "ITEMS", "items")
	hud_notes = _browse_button(browse, "KNOWLEDGE", "notes")
	_browse_button(browse, "DECK", "deck").text = "DECK"
	_browse_button(browse, "GOALS", "goals").text = "GOALS"
	var tab := Label.new()
	tab.text = "SWIPE" if Game.mobile else "TAB"
	tab.add_theme_font_override("font", Game.FONT_MONO)
	tab.add_theme_font_size_override("font_size", 16)
	tab.add_theme_color_override("font_color", Color(Game.COLOR_DIM, 0.7))
	tab.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	browse.add_child(tab)
	Game.journal_changed.connect(_update_hud)
	_update_hud()


var hud_items: Button
var hud_notes: Button


func _browse_button(parent: Control, text: String, kind: String) -> Button:
	var b := Button.new()
	b.flat = true
	b.focus_mode = Control.FOCUS_NONE
	b.set_meta("label", text)
	b.add_theme_font_override("font", Game.FONT_MONO)
	b.add_theme_font_size_override("font_size", 20)
	b.add_theme_color_override("font_color", Game.COLOR_DIM)
	b.add_theme_color_override("font_outline_color", Color.BLACK)
	b.add_theme_constant_override("outline_size", 5)
	b.pressed.connect(func():
		if not get_tree().paused:
			Game.open_browser(kind))
	parent.add_child(b)
	return b


func _update_hud() -> void:
	hud_status.text = "%s  //" % Game.player_name.to_upper()
	# The space and the bar's gap match the two spaces before the "//".
	hud_money.text = " \u00a5%d" % Game.money
	for pair in [[hud_items, Game.unread_items().size()], [hud_notes, Game.unread_notes().size()]]:
		var b: Button = pair[0]
		var n: int = pair[1]
		b.text = "%s  \u25cf %d" % [b.get_meta("label"), n] if n > 0 else b.get_meta("label")
		b.add_theme_color_override("font_color", Game.COLOR_ACCENT if n > 0 else Game.COLOR_DIM)


func _on_hover(h: Hotspot, on: bool) -> void:
	if hover_label == null:   # the pointer can rest on a hotspot during _ready
		return
	hover_label.visible = on and not busy
	if on:
		hover_label.text = h.label()


func _process(_delta: float) -> void:
	if hover_label.visible:
		hover_label.position = get_local_mouse_position() + Vector2(24, 18)


## A phone's long press: show or hide every hotspot's label, which stays
## until the next long press (and hides during a conversation).
var _reveal := false


func _toggle_reveal() -> void:
	if busy or get_tree().paused or get_tree().root.has_node("Browser"):
		return
	_reveal = not _reveal
	Audio.play_sfx("hover")
	_show_reveal()


func _show_reveal() -> void:
	for h in hotspots:
		h.reveal(_reveal and not busy)


func _on_hotspot(h: Hotspot) -> void:
	if busy:
		return
	Audio.play_sfx("click")
	await _talk(h.spec["node"])


## Run a dialog node: the location's, or one of another file (runs.dlg's
## narration after a run, wherever the player jacked in).
func _talk(node: String, file := "") -> void:
	if file == "":
		file = data["dialog"]
	if node == "" or not dialog.has_node_named(file, node):
		return
	busy = true
	hover_label.visible = false
	_show_reveal()
	for h in hotspots:
		h.mouse_filter = Control.MOUSE_FILTER_IGNORE
		h.hovered = false
		h.queue_redraw()
	await dialog.run(file, node)
	if not is_inside_tree():
		return
	for r in lights:
		_update_light(r)
	for r in layers:
		var present := _present(r.get_meta("spec"))
		if r.visible and not present:   # someone leaves: fade them out
			var tw := create_tween()
			tw.tween_property(r, "modulate:a", 0.0, 0.8)
			tw.tween_callback(r.hide)
		elif present and not r.visible:
			r.modulate.a = 1.0
			r.show()
	_update_hud()
	for h in hotspots:
		h.visible = _present(h.spec)
		h.mouse_filter = Control.MOUSE_FILTER_STOP
	busy = false
	_show_reveal()
	Game.save_game()   # autosave after every conversation
	Game.prefetch_nearby()   # it may have revealed new places


func pausable() -> bool:
	return true


# ------------------------------------------------------------------ testing

func test_action(action: String) -> void:
	var parts := action.split(":", true, 1)
	match parts[0]:
		"install":
			Game.install_part(parts[1])
		"pause":
			get_tree().root.add_child(PauseMenu.new())
		"save":
			Game.save_game()
		"achievement":
			# achievement:ID[,ID...] shows their unlock notices, one after
			# another (achievements.gd).
			for id in parts[1].split(","):
				Achievements.notify(id)
		"flatline":
			# As if a run jacked in from here had just flatlined.
			Game.jack_out(false, "", 0, false, true)
		"goto":
			Game.travel(parts[1])
		"loading":
			Game._show_loading(0.4)
		"notebook":
			Game.open_browser("notes")
		"browse":
			# Tab presses: browse:1 opens items, browse:2 knowledge.
			for i in int(parts[1]) if parts.size() > 1 else 1:
				Game.cycle_browser()
		"swipe":
			# swipe:1 swipes left (forward, as Tab), swipe:-1 right.
			Game.swipe(int(parts[1]) if parts.size() > 1 else 1)
		"longpress":
			Game.long_pressed.emit()
		"touch":
			# touch:X,Y,X2,Y2,HOLD presses at X,Y (viewport pixels), holds for
			# HOLD seconds, moves to X2,Y2, and lifts, as a finger would.
			var n := Array(parts[1].split(",")).map(func(s): return float(s))
			var at := Vector2(n[0], n[1])
			var to := Vector2(n[2], n[3])
			var down := InputEventMouseButton.new()
			down.button_index = MOUSE_BUTTON_LEFT
			down.pressed = true
			down.position = at
			down.global_position = at
			Input.parse_input_event(down)
			await get_tree().create_timer(n[4]).timeout
			for k in range(1, 5):
				var move := InputEventMouseMotion.new()
				move.button_mask = MOUSE_BUTTON_MASK_LEFT
				move.position = at.lerp(to, k / 4.0)
				move.global_position = move.position
				Input.parse_input_event(move)
				await get_tree().process_frame
			var up := down.duplicate()
			up.pressed = false
			up.position = to
			up.global_position = to
			Input.parse_input_event(up)
		"back":
			Game._notification(NOTIFICATION_WM_GO_BACK_REQUEST)
		"settings":
			var menu := PauseMenu.new()
			get_tree().root.add_child(menu)
			menu._open_settings()
		"achievements":
			var menu := PauseMenu.new()
			get_tree().root.add_child(menu)
			menu._open_achievements()
		"deck":
			Game.open_browser("deck")
		"jack":
			Game.jack_in(parts[1])
		"shop":
			Game.open_shop(parts[1])
		"map":
			# map:ID picks ID half a second after the map opens and travels
			# there, as the dialog's $ map does.
			if parts.size() > 1:
				get_tree().create_timer(0.5).timeout.connect(func():
					for m in get_tree().root.find_children("*", "", true, false):
						if m is CityMap:
							m._pick(parts[1]))
			var where: String = await Game.open_map()
			if where != "":
				Game.travel(where)
		"items":
			Game.open_browser("items")
		"saveslot":
			Game.save_game(Game.slot_path(int(parts[1])))
		"saves":
			var menu := PauseMenu.new()
			get_tree().root.add_child(menu)
			menu._open_saves(parts[1] == "save")
		"hover":
			for h in hotspots:
				if h.spec["id"] == parts[1]:
					h._set_hover(true)
					hover_label.visible = true
					hover_label.position = h.position + stage.position \
						+ h.size / 2
		"talk":
			_talk(parts[1])
		"gain":
			# gain:500 or gain:500:ITEM, as a dialog's $ money (and $ give).
			var args := parts[1].split(":")
			Game.run_command("money", [args[0]])
			if args.size() > 1:
				Game.give_item(args[1])
		"keys":
			# keys:space,1,esc presses keys a second apart (advance a line,
			# pick a choice, close a panel). Numbers are their digit keys.
			var named := {"esc": KEY_ESCAPE, "space": KEY_SPACE, "enter": KEY_ENTER}
			for k in parts[1].split(","):
				await get_tree().create_timer(1.0).timeout
				var e := InputEventKey.new()
				e.pressed = true
				e.keycode = named.get(k, KEY_0 + int(k))
				e.physical_keycode = e.keycode   # actions bind physical keys
				Input.parse_input_event(e)
				var up := e.duplicate()
				up.pressed = false
				Input.parse_input_event(up)
		"fx":
			# fx:off holds light groups dark, fx:full as rendered, fx: animates.
			# fx:dump prints what the effects built.
			if parts.size() > 1 and parts[1] == "dump":
				scene_fx.dump()
			else:
				scene_fx.test_mode = parts[1] if parts.size() > 1 else ""
		"regions":
			for h in hotspots:
				h.hovered = true
				h.queue_redraw()
		"dump":
			print("street rect=", get_rect(), " busy=", busy)
			print("dialog visible=", dialog.visible, " running=", dialog.running,
				" rect=", dialog.get_rect())
			print("panel rect=", dialog._panel.get_rect(), " a=", dialog._panel.modulate.a,
				" text=", dialog._text.text.left(60))
