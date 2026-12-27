# SPDX-License-Identifier: Apache-2.0
## Global game state: the player, story flags, money, and scene changes.
extends Node

const PRONOUNS := {
	"she": {"they": "she", "them": "her", "their": "her", "theirs": "hers",
		"themself": "herself", "is": "is", "was": "was", "has": "has",
		"s": "s", "es": "es"},
	"he": {"they": "he", "them": "him", "their": "his", "theirs": "his",
		"themself": "himself", "is": "is", "was": "was", "has": "has",
		"s": "s", "es": "es"},
	"they": {"they": "they", "them": "them", "their": "their",
		"theirs": "theirs", "themself": "themself", "is": "are",
		"was": "were", "has": "have", "s": "", "es": ""},
}

const FONT_HEAD := preload("res://fonts/chakrapetch/ChakraPetch-SemiBold.ttf")
const FONT_BODY := preload("res://fonts/ibmplexsans/IBMPlexSans-VF.ttf")
const FONT_MONO := preload("res://fonts/sharetechmono/ShareTechMono-Regular.ttf")

const COLOR_TEXT := Color("e6edf3")
const COLOR_DIM := Color("8b9bab")
const COLOR_ACCENT := Color("ff2e8c")
const COLOR_CYAN := Color("33d9ff")
const COLOR_GOLD := Color("ffb840")
const COLOR_PANEL := Color(0.03, 0.04, 0.06, 0.86)

var player_name := "Ren Takagi"
var pronouns := "they"
## Index into the player portrait presets (art/portraits/player_NN.png).
var portrait := 7
const PORTRAIT_COUNT := 8
## The order the title screen offers the presets in: the default face first,
## so it shows as 1 of 8. Saves keep the preset's own number.
const PORTRAIT_ORDER := [7, 1, 2, 3, 4, 5, 6, 8]
var flags := {}
var money := 0
var location := "hotel_corridor"
## Set when returning from cyberspace so the street scene can react.
var pending_return := false
## The run that just ended flatlined: the street plays its flatlined node
## instead of the return node (jack_out).
var pending_flatline := false

## Settings for the current cyberspace run.
var cyber_target := ""

## The player's deck: memory slots, cycles per turn, and integrity.
## Broke: the NetBooth's minute (¥200) comes from Juno's parking job.
const STARTING_MONEY := 0
## leak: trace a leaky deck adds every round, on top of the ICE's own.
const STARTING_DECK := {"name": "TANUKI MK2", "memory": 8, "cycles": 3, "integrity": 20,
	"leak": 0}
const STARTING_PROGRAMS := {"PROBE": 1, "DRILL": 1, "SPIKE": 1, "MIRROR": 1,
	"PATCH": 1, "GHOST": 1}
var deck: Dictionary = STARTING_DECK.duplicate()
## Programs owned, {id: level}, and the ids loaded into the deck.
var programs: Dictionary = STARTING_PROGRAMS.duplicate()
var loadout: Array = STARTING_PROGRAMS.keys()
## How often the player has run each program, across all fights. The copy
## studies this: its COUNTER locks the most used one.
var program_use: Dictionary = {}


func favorite_program() -> String:
	var best := ""
	for id in program_use:
		if id != "PROBE" and (best == "" or program_use[id] > program_use[best]):
			best = id
	return best


var _shops := {}


## Shop stock from data/shops.json.
func shops() -> Dictionary:
	if _shops.is_empty():
		var f := FileAccess.open("res://data/shops.json", FileAccess.READ)
		if f:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				_shops = parsed
	return _shops


## A deck part from any shop's "deck" list, by id; empty if none.
func deck_part(id: String) -> Dictionary:
	for sid in shops():
		for part in shops()[sid].get("deck", []):
			if part["id"] == id:
				return part
	return {}


## Install a deck part (bought, or given by $ install): flag bought_ID and
## add its stats. A part with a name is a new deck, and takes the name;
## parts already installed move over to it.
func install_part(id: String) -> void:
	var part := deck_part(id)
	if part.is_empty() or has_flag("bought_" + id):
		return
	set_flag("bought_" + id)
	for stat in ["memory", "integrity", "cycles", "leak"]:
		deck[stat] = int(deck.get(stat, 0)) + int(part.get(stat, 0))
	if part.has("name"):
		deck["name"] = part["name"]


## The shop whose deck parts are implants (Dr. Imai's).
const IMPLANT_SHOP := "imai"


## The collections Steam achievements reward (data/steam.json), as flags:
## collected_programs once the player owns every program in the game at its
## top level, those pulled from ICE included (one level each; user,
## 2026-12-24); collected_implants once every implant is installed;
## collected_everything with both and the RAIJU. Checked at every save and
## load, so older saves earn them too.
func check_collections() -> void:
	if not has_flag("collected_programs") and Combat.programs().keys().all(
			func(id): return int(programs.get(id, 0)) >= Combat.max_level(id)):
		set_flag("collected_programs")
	if not has_flag("collected_implants") and shops().get(IMPLANT_SHOP, {}).get("deck", []).all(
			func(part): return has_flag("bought_" + part["id"])):
		set_flag("collected_implants")
	if not has_flag("collected_everything") and has_flag("collected_programs") \
			and has_flag("collected_implants") and has_flag("bought_raiju"):
		set_flag("collected_everything")


var _resale := {}


## Every flag a dialog "$ set" command can set, from the compiled dialog
## (data/dialog/*.json): what a save's flags cannot prove came from a run.
func _flags_dialog_sets() -> Dictionary:
	var out := {}
	for file in DirAccess.get_files_at("res://data/dialog"):
		if not file.ends_with(".json") or file == "cast.json":
			continue
		var parsed = JSON.parse_string(FileAccess.get_file_as_string("res://data/dialog/" + file))
		if parsed is Dictionary:
			for steps in parsed.get("nodes", {}).values():
				_collect_sets(steps, out)
	return out


func _collect_sets(steps: Array, out: Dictionary) -> void:
	for s in steps:
		if s.get("type") == "cmd" and s.get("cmd") == "set":
			out[s["args"][0]] = true
		for key in ["then", "else"]:
			_collect_sets(s.get(key, []), out)
		for option in s.get("options", []):
			_collect_sets(option.get("body", []), out)


## A fight's win as things stand (ice.json "win"): its body, flag, money,
## and item, with the first of its "variants" whose "when" holds (the
## syntax of holds()) laid over them. A variant fits a run whose goal
## another route already met: its text says so, and a "flag" of "" sets
## nothing, where the usual flag would contradict a choice the player made.
func win_spec(target: String) -> Dictionary:
	var win: Dictionary = Combat.ice_specs().get(target, {}).get("win", {}).duplicate()
	var variants: Array = win.get("variants", [])
	win.erase("variants")
	for variant in variants:
		if holds(variant["when"]):
			win.merge(variant, true)
			win.erase("when")
			break
	return win


## What a shop pays for pulled programs and sells them back for
## (data/resale.json): its shop, markup, and prices by program.
func resale() -> Dictionary:
	if _resale.is_empty():
		var parsed = JSON.parse_string(FileAccess.get_file_as_string("res://data/resale.json"))
		_resale = parsed if parsed is Dictionary else {}
	return _resale


## Sell an owned program back to the resale shop: it leaves the deck, and
## the shop offers it again (sold_ID) at the markup.
func sell_program(id: String) -> void:
	money += int(resale()["prices"][id])
	programs.erase(id)
	loadout.erase(id)
	if loadout.is_empty():
		# Never leave the deck with nothing loaded: fill it in deck order.
		for p in Combat.programs():
			if programs.has(p) and memory_used(loadout + [p]) <= int(deck["memory"]):
				loadout.append(p)
	set_flag("sold_" + id)


## Open a shop over the current scene and wait until it closes.
func open_shop(id: String) -> void:
	var layer := CanvasLayer.new()
	layer.layer = 40
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.6)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(dim)
	var panel := ShopPanel.new(id)
	layer.add_child(panel)
	get_tree().root.add_child(layer)
	await panel.closed
	layer.queue_free()


## The map after a place is picked, kept over the old place until the
## new one is on screen.
var _travel_cover: CanvasLayer


## Show the street map and wait for a choice. Returns the chosen location
## id, or "" if the player stays.
func open_map() -> String:
	var layer := CanvasLayer.new()
	layer.layer = 40
	var map := CityMap.new()
	layer.add_child(map)
	get_tree().root.add_child(layer)
	var picked: String = await map.closed
	if picked == "":
		layer.queue_free()
	else:
		# The map stays up until the new place is on screen (_process), so
		# the old one never shows while the new one loads.
		_travel_cover = layer
	return picked


## Integrity carried from one chained run into the next (the finale's,
## data/ice.json "next"); -1 when fresh.
var carry_integrity := -1


## The deck as it goes into a run: chained runs keep their integrity. (The
## decision about the copy changes the deck itself, in faraday.dlg.)
func run_deck() -> Dictionary:
	var d := deck.duplicate()
	if carry_integrity >= 0:
		d["start_integrity"] = carry_integrity
	return d


## Go straight on to the next run of a chain, keeping integrity.
func chain_to(target: String, integrity: int, pulled := "", skimmed := 0) -> void:
	set_flag("won_" + cyber_target)
	gain_money(skimmed)
	if pulled != "" and not programs.has(pulled):
		programs[pulled] = 1
	carry_integrity = integrity
	cyber_target = target
	Audio.play_sfx("jack_in")
	goto_scene("res://scenes/cyberspace.tscn")


## Memory the given program ids take up.
func memory_used(ids: Array) -> int:
	var total := 0
	for id in ids:
		total += int(Combat.programs()[id]["size"])
	return total

var theme: Theme


func _ready() -> void:
	# Scene loads must finish even if a change starts while paused.
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_process(false)
	mobile = OS.has_feature("mobile") or "--mobile" in OS.get_cmdline_user_args()
	get_tree().node_added.connect(_on_node_added)
	if mobile:
		# Whatever still falls back to Godot's default theme reads larger too.
		var base := ThemeDB.get_default_theme()
		base.default_font_size = fs(base.default_font_size)
		ThemeDB.fallback_font_size = fs(ThemeDB.fallback_font_size)
	theme = _build_theme()
	get_tree().root.theme = theme
	_parse_test_args()


func first_name() -> String:
	return player_name.split(" ")[0]


func copy_name() -> String:
	return "%s (2)" % first_name()


func portrait_path(index := -1) -> String:
	return "res://art/portraits/player_%02d.png" % (portrait if index < 0 else index)


const GLITCH := preload("res://shaders/glitch.gdshader")


## Resolve a cast portrait reference: "@player" is the player's chosen
## portrait, "@copy" the same portrait as the copy sees itself (glitched;
## see copy_material()). Anything else is a resource path.
func resolve_portrait(ref: String) -> String:
	if ref == "@player" or ref == "@copy":
		return portrait_path()
	return ref


func copy_material() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = GLITCH
	return m


## A portrait in a thin colored frame, for HUDs.
func framed_portrait(path: String, size: Vector2, border := COLOR_CYAN) -> PanelContainer:
	var frame := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0, 0, 0, 0.6)
	sb.border_color = Color(border, 0.7)
	sb.set_border_width_all(2)
	frame.add_theme_stylebox_override("panel", sb)
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var tex := TextureRect.new()
	tex.custom_minimum_size = size
	tex.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	tex.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	if ResourceLoader.exists(path):
		tex.texture = load(path)
	frame.add_child(tex)
	return frame


## Story flags, plus two kinds of computed flag for dialog conditions:
## "money_N" (the player has at least N yen) and "item_ID" (the player
## holds an item; items are stored as flags themselves).
func has_flag(flag: String) -> bool:
	if flag.begins_with("money_"):
		return money >= int(flag.substr(6))
	if flag.begins_with("program_"):
		return programs.has(flag.substr(8))
	return flags.get(flag, false)


var _items := {}


## Item definitions from data/items.json: {id: {name, desc}}.
func item_specs() -> Dictionary:
	if _items.is_empty():
		var f := FileAccess.open("res://data/items.json", FileAccess.READ)
		if f:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				_items = parsed
	return _items


## Item ids the player holds, in definition order.
func held_items() -> Array:
	return item_specs().keys().filter(func(id): return has_flag("item_" + id))


func give_item(id: String) -> void:
	if not item_specs().has(id):
		push_error("unknown item: %s" % id)
		return
	set_flag("item_" + id)
	# Given again (a fresh coaster), it is new again.
	read_items.erase(id)
	toast("Received: %s" % item_specs()[id]["name"])
	journal_changed.emit()


func take_item(id: String) -> void:
	set_flag("item_" + id, false)
	journal_changed.emit()


## Add money the player earned, and say so at the top of the screen.
func gain_money(amount: int) -> void:
	if amount <= 0:
		return
	money += amount
	toast("Received: \u00a5%d" % amount)


var _toasts: Array[CanvasLayer] = []


## A short notice at the top of the screen. Notices shown together stack.
func toast(text: String) -> void:
	_toasts = _toasts.filter(is_instance_valid)
	var layer := CanvasLayer.new()
	layer.layer = 45
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", FONT_HEAD)
	l.add_theme_font_size_override("font_size", 28)
	l.add_theme_color_override("font_color", COLOR_GOLD)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 8)
	l.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	l.offset_top = 110 + 48 * _toasts.size()
	layer.add_child(l)
	get_tree().root.add_child(layer)
	_toasts.append(layer)
	Audio.play_sfx("click")
	var tw := create_tween()
	tw.tween_interval(2.2)
	tw.tween_property(l, "modulate:a", 0.0, 0.6)
	tw.tween_callback(layer.queue_free)


## A flag was set (steam.gd unlocks achievements on it).
signal flag_set(flag: String)


func set_flag(flag: String, value := true) -> void:
	flags[flag] = value
	# A story flag can carry a notebook fact ("when" in notes.json): the
	# fact is learned with it, so conditions may test either name.
	if value:
		for id in note_specs():
			if note_specs()[id].get("when", "") == flag:
				add_note(id)
		flag_set.emit(flag)


# ------------------------------------------------------------------ notebook

var _notes := {}


## Facts the player can learn, by id: topic, title, text, and optionally
## "when", a story flag that also teaches it. A learned fact is the flag
## note_ID, which dialog conditions can test like any flag: facts are
## keys, alone or in combination.
func note_specs() -> Dictionary:
	if _notes.is_empty():
		var f := FileAccess.open("res://data/notes.json", FileAccess.READ)
		if f:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				_notes = parsed
	return _notes


func knows_note(id: String) -> bool:
	# The "when" check covers saves made before the fact existed.
	return has_flag("note_" + id) or has_flag(note_specs()[id].get("when", "note_" + id))


## Note ids the player knows, in definition order.
func known_notes() -> Array:
	return note_specs().keys().filter(knows_note)


var _goals := []


## The GOALS browser's goals, in order (data/goals.json): id, text, show
## and done conditions, and whether it is optional.
func goal_specs() -> Array:
	if _goals.is_empty():
		var f := FileAccess.open("res://data/goals.json", FileAccess.READ)
		if f:
			var parsed = JSON.parse_string(f.get_as_text())
			if parsed is Dictionary:
				_goals = parsed.get("goals", [])
	return _goals


## Whether a condition holds: flags separated by spaces, each "flag" or
## "!flag" for its absence, all of which must hold (a scene effect's
## "when", a goal's show and done). An empty condition holds.
func holds(cond: String) -> bool:
	for term in cond.split(" ", false):
		var neg := term.begins_with("!")
		if has_flag(term.substr(1) if neg else term) == neg:
			return false
	return true


## A goal's state: "done" once any of its done conditions holds, else
## "active" once any of its show conditions does, else "hidden".
func goal_state(goal: Dictionary) -> String:
	if goal.get("done", []).any(holds):
		return "done"
	if goal.get("show", []).any(holds):
		return "active"
	return "hidden"


func add_note(id: String) -> void:
	if not note_specs().has(id):
		push_error("unknown note: %s" % id)
		return
	var fresh := not knows_note(id)
	flags["note_" + id] = true
	if fresh:
		toast("Learned: %s" % note_specs()[id]["title"])
		journal_changed.emit()


# ------------------------------------------------------------------ unread

## Items and knowledge the player has opened the browser on since getting
## them; the HUD and the browsers mark the rest as new.
signal journal_changed
var read_items: Array = []
var read_notes: Array = []


func unread_items() -> Array:
	return held_items().filter(func(id): return id not in read_items)


func unread_notes() -> Array:
	return known_notes().filter(func(id): return id not in read_notes)


func mark_items_read() -> void:
	read_items = held_items()
	journal_changed.emit()


func mark_notes_read() -> void:
	read_notes = known_notes()
	journal_changed.emit()


## A browser entry's title, with a NEW tag when it has not been seen.
func titled(text: String, fresh: bool, size := 26) -> Control:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", FONT_HEAD)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", COLOR_TEXT)
	row.add_child(l)
	if fresh:
		var tag := Label.new()
		tag.text = "NEW"
		tag.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		tag.add_theme_font_override("font", FONT_MONO)
		tag.add_theme_font_size_override("font_size", 16)
		tag.add_theme_color_override("font_color", COLOR_ACCENT)
		row.add_child(tag)
	return row


## Scroll a browser's list from the keyboard: the arrows a line, Page Up
## and Page Down a page (its visible height less a line, so one line of
## context stays). True when the event scrolled.
func page_scroll(event: InputEvent, scroll: ScrollContainer) -> bool:
	if scroll == null:
		return false
	var line := 90
	var page := maxi(int(scroll.size.y) - line, line)
	var step := 0
	if event.is_action_pressed("ui_page_down"):
		step = page
	elif event.is_action_pressed("ui_page_up"):
		step = -page
	elif event.is_action_pressed("ui_down"):
		step = line
	elif event.is_action_pressed("ui_up"):
		step = -line
	if step == 0:
		return false
	scroll.scroll_vertical += step
	return true


## The key hint beside a browser's BACK button.
func browse_hint(text: String) -> Label:
	var l := Label.new()
	l.text = text.replace("TAB", "SWIPE") if mobile else text
	l.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	l.add_theme_font_override("font", FONT_MONO)
	l.add_theme_font_size_override("font_size", 18)
	l.add_theme_color_override("font_color", COLOR_DIM)
	return l


## Tab cycles the browsers: items, knowledge, the deck, goals, then none.
## A step of -1 (a swipe to the right on a phone) goes the other way.
const BROWSERS := ["", "items", "notes", "deck", "goals"]


func cycle_browser(step := 1) -> void:
	var open := get_tree().root.get_node_or_null("Browser")
	var at := 0
	if open:
		at = maxi(0, BROWSERS.find(open.get_meta("kind")))
		open.close()
	var next: String = BROWSERS[posmod(at + step, BROWSERS.size())]
	if next != "":
		open_browser(next)


func open_browser(kind: String) -> void:
	var b := Browser.new(kind)
	b.name = "Browser"
	get_tree().root.add_child(b)


## Replace {name}, {copy}, {job_JOB} (where a repeatable job's run is
## assigned), and pronoun tokens for the chosen pronoun set.
func format_text(text: String) -> String:
	var table: Dictionary = PRONOUNS[pronouns]
	var out := text.replace("{name}", player_name).replace("{copy}", copy_name())
	if "{job_" in out:
		for job in job_specs():
			var place: Dictionary = job_specs()[job]["places"].get(job_place(job), {})
			out = out.replace("{job_%s}" % job, place.get("where", "nowhere yet"))
	for token in table:
		var word: String = table[token]
		out = out.replace("{%s}" % token, word)
		out = out.replace("{%s}" % token.capitalize(), word.capitalize())
	return out


# ------------------------------------------------------------------ loading

## Show the loading screen only when a load takes longer than this, so
## quick changes do not flash it.
const LOADING_DELAY := 0.15
var _load_paths: Array[String] = []
var _load_time := 0.0
var _load_ui: CanvasLayer
var _load_bar: ProgressBar
## Every background load by path: null while loading, then the resource,
## which stays referenced (so a later load() of it is instant) until
## prefetch_nearby() lets it go. Each path is requested once, so each
## request gets exactly one load_threaded_get().
var _cache := {}


## Change scene, loading it and the art it will need (a street location's
## background and character layers) on background threads, with a
## progress bar if that takes a moment. Art prefetched earlier is already
## in memory, so travel to a place on the map is usually instant.
func goto_scene(path: String) -> void:
	_load_paths = [path]
	if path.ends_with("/street.tscn"):
		_load_paths.append_array(_location_art(location))
	for p in _load_paths:
		_request(p, true)
	_load_time = 0.0
	set_process(true)


## Load, in the background, what the player can reach next: the art of
## every place on the city map, and the street and cyberspace scenes.
## Called when a location opens and after each conversation (which can
## reveal places). Art for places no longer reachable is released. A
## phone has the memory for one location at a time: it keeps only the
## current one and loads the next when the player goes there.
func prefetch_nearby() -> void:
	var wanted: Array[String] = ["res://scenes/street.tscn", "res://scenes/cyberspace.tscn"]
	wanted.append_array(_location_art(location))
	var f := FileAccess.open("res://data/map.json", FileAccess.READ) if not mobile else null
	if f:
		var map: Dictionary = JSON.parse_string(f.get_as_text())
		for place in map.get("places", []):
			if not place.has("show_if") or has_flag(place["show_if"]):
				wanted.append_array(_location_art(place["location"]))
	for p in _cache.keys():
		if p not in wanted and p not in _load_paths and _cache[p] != null:
			_cache.erase(p)
	for p in wanted:
		_request(p, false)
	set_process(true)


func _request(p: String, urgent: bool) -> void:
	if _cache.has(p):
		return
	if ResourceLoader.has_cached(p):
		_cache[p] = load(p)
	elif ResourceLoader.load_threaded_request(p, "", urgent) == OK:
		_cache[p] = null


## Poll one path: its ResourceLoader status, collecting it when done.
func _poll(p: String, progress: Array) -> int:
	if not _cache.has(p):
		return ResourceLoader.THREAD_LOAD_FAILED
	if _cache[p] != null:
		return ResourceLoader.THREAD_LOAD_LOADED
	var status := ResourceLoader.load_threaded_get_status(p, progress)
	if status == ResourceLoader.THREAD_LOAD_LOADED:
		_cache[p] = ResourceLoader.load_threaded_get(p)
	elif status != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		push_warning("could not load %s" % p)
		_cache.erase(p)
	return status


func _location_art(id: String) -> Array[String]:
	var out: Array[String] = []
	var f := FileAccess.open("res://data/locations/%s.json" % id, FileAccess.READ)
	if f == null:
		return out
	var data: Dictionary = JSON.parse_string(f.get_as_text())
	if data.has("background"):
		out.append(data["background"])
	for layer in data.get("layers", []):
		out.append(layer["image"])
	return out


func _process(delta: float) -> void:
	var pending := false
	for p in _cache.keys():
		if _cache.has(p) and _cache[p] == null and p not in _load_paths:
			pending = _poll(p, []) == ResourceLoader.THREAD_LOAD_IN_PROGRESS or pending
	if _load_paths.is_empty():
		if not pending:
			set_process(false)
		return
	_load_time += delta
	var done := 0.0
	var finished := true
	for p in _load_paths:
		var progress := []
		if _poll(p, progress) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			done += progress[0] if progress.size() > 0 else 0.0
			finished = false
		else:
			done += 1.0
	if not finished:
		if _load_time > LOADING_DELAY:
			_show_loading(done / _load_paths.size())
		return
	var scene := _cache.get(_load_paths[0]) as PackedScene
	_load_paths.clear()
	if scene:
		get_tree().change_scene_to_packed(scene)
	else:
		push_error("could not load scene")
	if _load_ui:
		_load_bar.value = 1.0
	await get_tree().process_frame
	await get_tree().process_frame
	if _load_ui:
		_load_ui.queue_free()
		_load_ui = null
	if is_instance_valid(_travel_cover):
		_travel_cover.queue_free()
	_travel_cover = null


func _show_loading(fraction: float) -> void:
	if _load_ui == null:
		_load_ui = CanvasLayer.new()
		_load_ui.layer = 120
		var shade := ColorRect.new()
		shade.color = Color(0.01, 0.012, 0.02, 0.94)
		shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_load_ui.add_child(shade)
		var box := VBoxContainer.new()
		box.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
		box.custom_minimum_size = Vector2(560, 0)
		box.offset_left = -280
		box.offset_right = 280
		box.add_theme_constant_override("separation", 14)
		_load_ui.add_child(box)
		var label := Label.new()
		label.text = "LOADING"
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.add_theme_font_override("font", FONT_MONO)
		label.add_theme_font_size_override("font_size", 26)
		label.add_theme_color_override("font_color", COLOR_CYAN)
		box.add_child(label)
		_load_bar = ProgressBar.new()
		_load_bar.min_value = 0.0
		_load_bar.max_value = 1.0
		_load_bar.show_percentage = false
		_load_bar.custom_minimum_size = Vector2(560, 10)
		var bg := StyleBoxFlat.new()
		bg.bg_color = Color(COLOR_CYAN, 0.15)
		var fill := StyleBoxFlat.new()
		fill.bg_color = COLOR_CYAN
		_load_bar.add_theme_stylebox_override("background", bg)
		_load_bar.add_theme_stylebox_override("fill", fill)
		box.add_child(_load_bar)
		get_tree().root.add_child(_load_ui)
	_load_bar.value = max(_load_bar.value, fraction)


# ------------------------------------------------------------------ saving

## The autosave; manual slots are slot_path(1..SAVE_SLOTS).
const SAVE_PATH := "user://save.json"
const SAVE_SLOTS := 3
## Version 2 added deck, programs, and loadout; version 3 has Kuroda
## wait for the hatch (kuroda_here); version 4 records every win
## (won_TARGET) and programs a won run did not pull (missed_ID).
const SAVE_VERSION := 4
## Automated screenshot runs do not save unless given --save.
var saving_enabled := true


func slot_path(slot: int) -> String:
	return SAVE_PATH if slot == 0 else "user://slot%d.json" % slot


## Every save path: the autosave first, then the manual slots.
func save_paths() -> Array:
	var out := []
	for slot in SAVE_SLOTS + 1:
		out.append(slot_path(slot))
	return out


func has_save() -> bool:
	return save_paths().any(func(p): return FileAccess.file_exists(p))


## The most recently written save, or "" if there is none.
func latest_save() -> String:
	var best := ""
	var best_time := ""
	for p in save_paths():
		var info := save_info(p)
		if not info.is_empty() and str(info.get("saved_at", "")) > best_time:
			best = p
			best_time = str(info.get("saved_at", ""))
	return best


func _read_save(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {}
	var data = JSON.parse_string(f.get_as_text())
	if not data is Dictionary or int(data.get("version", 0)) > SAVE_VERSION:
		push_error("%s is unreadable or from a newer version" % path)
		return {}
	return data


## A save's summary for the slot list: player_name, location name, money,
## saved_at. Empty if the slot is unused or unreadable.
func save_info(path: String) -> Dictionary:
	var data := _read_save(path)
	if data.is_empty():
		return {}
	var loc := str(data.get("location", ""))
	var place := loc
	var f := FileAccess.open("res://data/locations/%s.json" % loc, FileAccess.READ)
	if f:
		var spec = JSON.parse_string(f.get_as_text())
		if spec is Dictionary:
			place = spec.get("name", loc)
	return {"player_name": data.get("player_name", ""), "location": place,
		"money": int(data.get("money", 0)), "saved_at": data.get("saved_at", ""),
		"portrait": int(data.get("portrait", 1))}


func new_game() -> void:
	flags = {}
	money = STARTING_MONEY
	location = "hotel_corridor"
	pending_return = false
	pending_flatline = false
	deck = STARTING_DECK.duplicate()
	programs = STARTING_PROGRAMS.duplicate()
	loadout = STARTING_PROGRAMS.keys()
	program_use = {}
	read_items = []
	read_notes = []


## The game was written to a save file (steam.gd checks achievements).
signal saved
## A save was loaded (achievements.gd records what it earned, unannounced).
signal loaded


## Write the game to a save file (the autosave by default). Manual saves
## are written even in screenshot runs so the slot list can be checked.
func save_game(path := SAVE_PATH) -> void:
	# Every save follows a purchase, a talk, or a run: the moments a
	# collection can complete (Steam achievements).
	check_collections()
	if not saving_enabled and path == SAVE_PATH:
		return
	if has_flag("sunny_beaten"):
		# Nothing past the finale's win is saved, so every save loads before
		# the jack-in at Kanshin's console, and playing the finale again
		# shows the epilogue again (user, 2026-12-22).
		if path != SAVE_PATH:
			toast("The finale is under way. Saving resumes after the credits.")
		return
	var data := {
		"version": SAVE_VERSION,
		"player_name": player_name, "pronouns": pronouns, "portrait": portrait,
		"flags": flags, "money": money, "location": location,
		"deck": deck, "programs": programs, "loadout": loadout,
		"program_use": program_use,
		"read_items": read_items, "read_notes": read_notes,
		"saved_at": Time.get_datetime_string_from_system(),
	}
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("cannot write save: %s" % FileAccess.get_open_error())
		return
	f.store_string(JSON.stringify(data, " "))
	saved.emit()


## What the finale's win and SUNNY's fate set (game_finished was set by
## the epilogue before 0.1.8); no save keeps them.
const FINALE_FLAGS := ["sunny_beaten", "sunny_decided", "sunny_shutdown", "sunny_retrained",
	"sunny_rated", "game_finished"]


## Load a save (the autosave by default). Returns false if there is none
## or it is unreadable.
func load_game(path := SAVE_PATH) -> bool:
	var data := _read_save(path)
	if data.is_empty():
		return false
	player_name = data.get("player_name", player_name)
	pronouns = data.get("pronouns", pronouns)
	portrait = int(data.get("portrait", portrait))
	flags = data.get("flags", {})
	# Saves from before 0.1.8 could be made after the finale's win (the
	# epilogue saved itself): go back to before its jack-in, at Kanshin's
	# console. The win and the decision are all the finale left behind.
	if FINALE_FLAGS.any(func(f): return flags.has(f)):
		for f in FINALE_FLAGS:
			flags.erase(f)
		data["location"] = "kcf"
	# Facts added since the save was made, carried by flags it already has.
	for id in note_specs():
		var when: String = note_specs()[id].get("when", "")
		if when != "" and flags.get(when, false):
			flags["note_" + id] = true
	# A run assigned before assignments were marked open is open, and one
	# out before its item existed (Juno's coaster) comes with it.
	for job in job_specs():
		if job_place(job) != "":
			flags[job + "_active"] = true
			var item: String = job_specs()[job].get("item", "")
			if item != "":
				flags["item_" + item] = true
	# Kuroda stood in the hallway from the start until version 3, when he
	# began waiting for the hatch to refuse the player.
	if int(data.get("version", 0)) < 3:
		flags["kuroda_here"] = true
	# Before version 4 a win left no record of its own (won_TARGET), and a
	# run that did not pull its program none at all (missed_ID). A fight
	# whose win flag only the fight sets was won. Two flags a dialog route
	# could set instead, and then the route closed the fight: the records
	# fee notes itself (records_fee), and Fuse read the manifest only for
	# the stamp, which he keeps, so a stamp held, never asked for, or given
	# as a gift (fuse_gift) means the kiosk run read it. A won fight's
	# program, neither owned nor sold, was missed.
	if int(data.get("version", 0)) < 4:
		var by_dialog := _flags_dialog_sets()
		var owned: Dictionary = data.get("programs", STARTING_PROGRAMS)
		for target in Combat.ice_specs():
			var spec: Dictionary = Combat.ice_specs()[target]
			var flag: String = spec.get("win", {}).get("flag", "")
			if flag == "" or not flags.get(flag, false):
				continue
			var won: bool = not flag in by_dialog
			if flag == "lot44_found":
				won = not flags.get("note_records_fee", false)
			elif flag == "manifest_found":
				won = flags.get("fuse_gift", false) or flags.get("item_sold_stamp", false) \
					or not flags.get("asked_stamp", false)
			if not won:
				continue
			flags["won_" + target] = true
			var carried: String = spec.get("pull", "")
			if carried != "" and not owned.has(carried) and not flags.get("sold_" + carried, false):
				flags["missed_" + carried] = true
	# The depot opens on the map once Kuroda has left the corridor; a save
	# that has already been there has him at his office.
	if flags.get("met_depot", false):
		flags["kuroda_left"] = true
	# SUNNY's duplicate line (heard_two) was heard by anyone it rated or
	# turned away at the street door.
	if flags.get("rated_sunny", false) or flags.get("street_locked", false):
		flags["heard_two"] = true
	money = int(data.get("money", 0))
	location = data.get("location", location)
	deck = STARTING_DECK.duplicate()
	deck.merge(data.get("deck", {}), true)
	programs = {}
	for id in data.get("programs", STARTING_PROGRAMS):
		if Combat.programs().has(id):
			programs[id] = int(data.get("programs", STARTING_PROGRAMS)[id])
	loadout = data.get("loadout", programs.keys()).filter(
		func(id): return programs.has(id))
	program_use = data.get("program_use", {})
	# Saves from before read tracking count everything they hold as read.
	read_items = data.get("read_items", held_items())
	read_notes = data.get("read_notes", known_notes())
	pending_return = false
	pending_flatline = false
	# Saves from before the collection flags existed earn them now.
	check_collections()
	journal_changed.emit()
	loaded.emit()
	return true


## Load a save and go to its location; with no path, the latest save.
func continue_game(path := "") -> void:
	if path == "":
		path = latest_save()
	if path != "" and load_game(path):
		goto_scene("res://scenes/street.tscn")


# ------------------------------------------------------------------ pause

## Tab, before the GUI can take it for focus: cycle the browsers in the
## street, or close one that is open.
func _input(event: InputEvent) -> void:
	if mobile:
		_track_touch(event)
	if not event.is_action_pressed("browse"):
		return
	if _can_browse():
		get_viewport().set_input_as_handled()
		cycle_browser()


func _can_browse() -> bool:
	var open := get_tree().root.get_node_or_null("Browser")
	var scene := get_tree().current_scene
	return open != null or (scene != null and scene.name == "Street" and not get_tree().paused)


# ------------------------------------------------------------------ phones

## On a phone (or with --mobile, to try it on a desktop), taps act when the
## finger lifts, so a swipe or a long press is never also a click. A long
## press toggles every hotspot's label in a location (there is no hover),
## a swipe left or right cycles the browsers as Tab does, the back gesture
## is Esc, text is larger, and only the current location's art stays
## loaded (prefetch_nearby). Touches arrive as emulated mouse events.
var mobile := false
const MOBILE_TEXT_SCALE := 1.4
const LONG_PRESS := 0.5        # seconds held in place
const TAP_SLOP := 32.0         # how far a tap may drift, in viewport pixels
const SWIPE := 160.0           # how far sideways a swipe must travel
signal long_pressed
var _touch_from := Vector2.ZERO
var _touch_down := false
var _touch_gesture := false    # the current touch moved or was held
var _touch_serial := 0


## A font size, or the width of a box sized for text, larger on a phone.
func fs(size: int) -> int:
	return roundi(size * MOBILE_TEXT_SCALE) if mobile else size


## Line up a table built of rows (HBoxContainers with the same columns):
## every cell of a column becomes as wide as the widest, so a long name in
## one row moves every row's later columns alike. Anything in rows that is
## not an HBoxContainer (a heading), or that is on its way out, is left
## alone. It measures a frame after the call, once the rows are in the
## tree: a phone scales their text in a deferred call (_scale_fonts), and a
## label reports its new width only after the next frame.
func align_columns(nodes: Array) -> void:
	await get_tree().process_frame
	var rows := nodes.filter(func(n): return is_instance_valid(n) and n is HBoxContainer \
		and not n.is_queued_for_deletion())
	var widths: Array[float] = []
	for row in rows:
		for i in row.get_child_count():
			var w: float = row.get_child(i).get_combined_minimum_size().x
			if i < widths.size():
				widths[i] = maxf(widths[i], w)
			else:
				widths.append(w)
	for row in rows:
		for i in row.get_child_count():
			var cell: Control = row.get_child(i)
			cell.custom_minimum_size.x = widths[i]


## Whether a mouse event is a click on what it hits: a left press on a
## desktop, a left release that ends a tap on a phone. Controls that act
## on clicks should also accept the press, so they receive the release.
func tapped(event: InputEvent) -> bool:
	if not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		return false
	if not mobile:
		return event.pressed
	return not event.pressed and not _touch_gesture


## Whether the current or last touch moved or was held, so that its
## release is a gesture, not a tap. Always false on a desktop.
func gesture() -> bool:
	return mobile and _touch_gesture


## Where the current or last touch began, in viewport pixels.
func touch_start() -> Vector2:
	return _touch_from


func _track_touch(event: InputEvent) -> void:
	if event is InputEventMouseMotion and _touch_down:
		if event.position.distance_to(_touch_from) > TAP_SLOP:
			_touch_gesture = true
		return
	if not (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		return
	if event.pressed:
		_touch_from = event.position
		_touch_down = true
		_touch_gesture = false
		_touch_serial += 1
		var serial := _touch_serial
		get_tree().create_timer(LONG_PRESS).timeout.connect(func():
			if _touch_down and not _touch_gesture and serial == _touch_serial:
				_touch_gesture = true
				long_pressed.emit())
		return
	_touch_down = false
	var d: Vector2 = event.position - _touch_from
	if absf(d.x) >= SWIPE and absf(d.x) > 2.0 * absf(d.y):
		swipe(1 if d.x < 0 else -1)


## A sideways swipe: forward (as Tab) when the finger moves left.
func swipe(step: int) -> void:
	if _can_browse():
		cycle_browser(step)


func _notification(what: int) -> void:
	# Android's back gesture (project setting quit_on_go_back is off) is Esc.
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		for pressed in [true, false]:
			var e := InputEventAction.new()
			e.action = "ui_cancel"
			e.pressed = pressed
			Input.parse_input_event(e)


## A theme passes from a control to its children and from the window to its
## controls, but stops at a CanvasLayer: the controls directly under one
## (the pause menu, the browsers, cyberspace's HUD, toasts) would get
## Godot's default theme, so each gets ours.
func _on_node_added(node: Node) -> void:
	if not node is Control:
		return
	if node.get_parent() is CanvasLayer and node.theme == null:
		node.theme = theme
	if mobile:
		_scale_fonts.call_deferred(node)


## Every font size a control overrides, scaled once for a phone, after the
## code that built it has set them. Untyped: the control may have been
## freed by then.
func _scale_fonts(node) -> void:
	if not is_instance_valid(node) or node.has_meta("phone_text"):
		return
	node.set_meta("phone_text", true)
	for prop in ["font_size", "normal_font_size", "italics_font_size",
			"bold_font_size", "bold_italics_font_size", "mono_font_size"]:
		if node.has_theme_font_size_override(prop):
			node.add_theme_font_size_override(prop, fs(node.get_theme_font_size(prop)))


func _unhandled_input(event: InputEvent) -> void:
	if not event.is_action_pressed("ui_cancel"):
		return
	var scene := get_tree().current_scene
	if scene and scene.has_method("pausable") and scene.pausable() \
			and not get_tree().paused:
		get_viewport().set_input_as_handled()
		get_tree().root.add_child(PauseMenu.new())


## Walk to another street location. Silent: whatever sent the player (a map
## pick, a dialog choice) has already clicked.
func travel(to_location: String) -> void:
	location = to_location
	save_game()
	goto_scene("res://scenes/street.tscn")


## Jack in to a target. When some owned programs are not loaded, the deck
## panel comes up first so the player can choose a loadout (or back out).
func jack_in(target: String, choose := true) -> void:
	if choose and programs.keys().any(func(id): return not id in loadout):
		var layer := CanvasLayer.new()
		layer.layer = 40
		var dim := ColorRect.new()
		dim.color = Color(0, 0, 0, 0.6)
		dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		layer.add_child(dim)
		var panel := DeckPanel.new("JACK IN")
		layer.add_child(panel)
		get_tree().root.add_child(layer)
		var confirmed: bool = await panel.closed
		layer.queue_free()
		if confirmed:
			jack_in(target, false)
		return
	cyber_target = target
	Audio.play_sfx("jack_in")
	goto_scene("res://scenes/cyberspace.tscn")


## Who bills a traced connection: the jack it came through, by location.
const JACK_SITES := {"hotel_corridor": "The NetBooth", "pachinko": "Tokiwa's booth",
	"auction": "The catalog terminal", "depot": "Kuroda's claims terminal",
	"karaoke": "Encore's karaoke machine", "clinic": "Imai's records terminal",
	"harbor": "The customs kiosk", "datacenter": "The maintenance console",
	"callcenter": "Aoki's terminal", "kcf": "The onboarding console"}


## Leave cyberspace, applying the target's rewards (data/ice.json "win")
## after a win. A flatlined run wakes the player in Imai's clinic once it
## is on the map (clinic.dlg, flatlined; carried there from anywhere
## else), and before that where they jacked in, beside their deck in
## pieces (runs.dlg, flatlined; user, 2026-12-23).
func jack_out(won: bool, pulled := "", skimmed := 0, traced := false,
		flatlined := false) -> void:
	set_flag("combat_tutorial")
	pending_flatline = flatlined and not won
	if pending_flatline:
		set_flag("was_flatlined")   # a Steam achievement (data/steam.json)
	if pending_flatline and has_flag("note_place_clinic") and has_flag("lease_recovered") \
			and location != "clinic":
		set_flag("flatline_carried")
		set_flag("visited_clinic")
		location = "clinic"
	carry_integrity = -1
	# Skimmed money counts before a trace fine, as it always has; the toast
	# announces everything earned on the run at once, after the fine.
	var earned := skimmed
	money += skimmed
	if traced:
		# Being traced has a street cost: the jack bills the connection.
		var fine := mini(money, 500)
		money -= fine
		flags["times_traced"] = int(flags.get("times_traced", 0)) + 1
		set_flag("was_traced")   # a Steam achievement (data/steam.json)
		var site: String = JACK_SITES.get(location, "The connection")
		toast("Traced. %s bills you \u00a5%d for an unauthorized connection." % [site, fine]
			if fine > 0 else "Traced. %s tried to bill you, and found nothing to bill." % site)
	if won:
		# Every win is recorded (won_TARGET), apart from the flag it sets:
		# a fight whose goal another route met stays open until it is won.
		set_flag("won_" + cyber_target)
		var reward := win_spec(cyber_target)
		if reward.get("flag", "") != "":
			set_flag(reward["flag"])
		earned += int(reward.get("money", 0))
		money += int(reward.get("money", 0))
		if reward.has("item"):
			set_flag("item_" + reward["item"])
		for job in job_specs():
			if job_specs()[job].get("ice", "") == cyber_target:
				# The run is done; the giver has the next one.
				finish_job(job)
		# A program the ICE carried but the run did not pull (it broke
		# without being exposed) turns up at the resale shop's window
		# (missed_ID; user, 2026-12-27), so no program is lost for good.
		var carried: String = Combat.ice_specs().get(cyber_target, {}).get("pull", "")
		if carried != "" and pulled != carried and not programs.has(carried):
			set_flag("missed_" + carried)
	if earned > 0:
		toast("Received: \u00a5%d" % earned)
	if pulled != "" and not programs.has(pulled):
		programs[pulled] = 1
		if memory_used(loadout) + int(Combat.programs()[pulled]["size"]) <= int(deck["memory"]):
			loadout = Combat.programs().keys().filter(
				func(id): return id in loadout or id == pulled)
	save_game()
	pending_return = true
	goto_scene("res://scenes/street.tscn")


## Apply a dialog "$" command. Returns true if the dialog must end now.
func run_command(cmd: String, args: Array) -> bool:
	match cmd:
		"set":
			set_flag(args[0])
		"clear":
			set_flag(args[0], false)
		"money":
			if int(args[0]) > 0:
				gain_money(int(args[0]))
			else:
				money += int(args[0])
		"give":
			give_item(args[0])
		"take":
			take_item(args[0])
		"note":
			add_note(args[0])
		"program":
			# Grant a program at level 1 (loaded if it fits).
			var id: String = args[0]
			if not programs.has(id):
				programs[id] = 1
				if memory_used(loadout) + int(Combat.programs()[id]["size"]) <= int(deck["memory"]):
					loadout = Combat.programs().keys().filter(
						func(p): return p in loadout or p == id)
				toast("New program: %s" % id)
		"deck":
			# Raise a deck stat: memory, cycles, or integrity.
			deck[args[0]] = int(deck[args[0]]) + int(args[1])
			toast("Deck %s +%s" % [args[0], args[1]])
		"install":
			# Install a shop's deck part for free (data/shops.json "deck").
			if not has_flag("bought_" + args[0]):
				install_part(args[0])
				toast("Installed: %s" % deck_part(args[0]).get("label", args[0]))
		"ending":
			goto_scene.call_deferred("res://scenes/ending.tscn")
			return true
		"jack_in":
			jack_in.call_deferred(args[0])
			return true
		"goto":
			travel.call_deferred(args[0])
			return true
		"job":
			assign_job(args[0])
		_:
			push_error("unknown dialog command: %s" % cmd)
	return false


# ------------------------------------------------------------------ jobs

var _jobs := {}
var _job_rng := RandomNumberGenerator.new()


## Repeatable jobs (data/jobs.json). The giver assigns each run to one
## place ($ job JOB): JOB_at_LOCATION, which opens that place's jack, and
## JOB_active, so the giver knows a run is out. Winning the run closes it
## (finish_job): JOB_at_ becomes JOB_last_, which the next assignment
## avoids, so the player jacks in somewhere new each time.
func job_specs() -> Dictionary:
	if _jobs.is_empty():
		var parsed = JSON.parse_string(FileAccess.get_file_as_string("res://data/jobs.json"))
		_jobs = parsed if parsed is Dictionary else {}
	return _jobs


## Where a job's open run is assigned ("" when none is), or with kind
## "last", where its last run was.
func job_place(job: String, kind := "at") -> String:
	for loc in job_specs().get(job, {}).get("places", {}):
		if has_flag("%s_%s_%s" % [job, kind, loc]):
			return loc
	return ""


## The places a job's run can go now: the map shows them, and the player
## can use their terminal (the place's "needs" flags).
func job_places(job: String) -> Array:
	var shown := {}
	var f := FileAccess.open("res://data/map.json", FileAccess.READ)
	var parsed = JSON.parse_string(f.get_as_text()) if f else null
	for place in (parsed.get("places", []) if parsed is Dictionary else []):
		shown[place["location"]] = not place.has("show_if") or has_flag(place["show_if"])
	var out := []
	var places: Dictionary = job_specs().get(job, {}).get("places", {})
	for loc in places:
		if shown.get(loc, false) and places[loc]["needs"].all(has_flag):
			out.append(loc)
	return out


## Assign a job's next run to a random place it can go, never where the
## last run was unless no other place will do.
func assign_job(job: String) -> void:
	var last := job_place(job, "last")
	var open := job_places(job)
	var options := open.filter(func(loc): return loc != last)
	if options.is_empty():
		options = open
	if options.is_empty():
		return
	_job_rng.randomize()
	for loc in job_specs()[job]["places"]:
		set_flag("%s_at_%s" % [job, loc], false)
		set_flag("%s_last_%s" % [job, loc], false)
	set_flag("%s_at_%s" % [job, options[_job_rng.randi_range(0, options.size() - 1)]])
	set_flag(job + "_active")


## Close a job's run once won: its jack shuts, the giver has the next, and
## the item naming its place (jobs.json "item", Juno's coaster) goes back.
func finish_job(job: String) -> void:
	var now := job_place(job)
	if now == "":
		return
	set_flag("%s_at_%s" % [job, now], false)
	set_flag("%s_last_%s" % [job, now])
	set_flag(job + "_active", false)
	var item: String = job_specs()[job].get("item", "")
	if item != "" and has_flag("item_" + item):
		take_item(item)


# ------------------------------------------------------------------ theme

func _box(bg: Color, border: Color, width := 1, radius := 2,
		pad := Vector4(14, 8, 14, 8)) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(width)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad.x
	sb.content_margin_top = pad.y
	sb.content_margin_right = pad.z
	sb.content_margin_bottom = pad.w
	return sb


func _build_theme() -> Theme:
	var t := Theme.new()
	t.default_font = FONT_BODY
	t.default_font_size = fs(26)
	t.set_color("font_color", "Label", COLOR_TEXT)
	t.set_color("default_color", "RichTextLabel", COLOR_TEXT)
	t.set_stylebox("normal", "Button",
		_box(Color(0.05, 0.07, 0.1, 0.9), Color(COLOR_CYAN, 0.35)))
	t.set_stylebox("hover", "Button",
		_box(Color(0.08, 0.14, 0.2, 0.95), COLOR_CYAN))
	t.set_stylebox("pressed", "Button",
		_box(Color(0.15, 0.05, 0.1, 0.95), COLOR_ACCENT))
	t.set_stylebox("disabled", "Button",
		_box(Color(0.04, 0.04, 0.05, 0.7), Color(0.3, 0.3, 0.3, 0.4)))
	t.set_stylebox("focus", "Button",
		_box(Color(0, 0, 0, 0), Color(COLOR_CYAN, 0.6)))
	t.set_color("font_color", "Button", COLOR_TEXT)
	t.set_color("font_hover_color", "Button", Color.WHITE)
	t.set_color("font_disabled_color", "Button", Color(0.5, 0.5, 0.5))
	t.set_font("font", "Button", FONT_HEAD)
	t.set_font_size("font_size", "Button", fs(24))
	# Toggles are a label and a switch, without a button's frame.
	var flat := StyleBoxEmpty.new()
	flat.set_content_margin_all(4)
	for state in ["normal", "pressed", "hover", "hover_pressed", "focus", "disabled"]:
		t.set_stylebox(state, "CheckButton", flat)
	t.set_stylebox("panel", "PanelContainer",
		_box(COLOR_PANEL, Color(COLOR_CYAN, 0.25), 1, 3, Vector4(28, 20, 28, 20)))
	t.set_stylebox("normal", "LineEdit",
		_box(Color(0.02, 0.03, 0.05, 0.95), Color(COLOR_CYAN, 0.5)))
	t.set_stylebox("focus", "LineEdit",
		_box(Color(0.02, 0.03, 0.05, 0.95), COLOR_CYAN))
	t.set_font("font", "LineEdit", FONT_MONO)
	t.set_font_size("font_size", "LineEdit", fs(30))
	t.set_color("font_color", "LineEdit", COLOR_TEXT)
	return t


# ------------------------------------------------------------------ testing

## Command line options after "--", for automated screenshots:
##   --scene=street|cyberspace   start there instead of the title
##   --flags=a,b                 set story flags
##   --mobile                    behave as on a phone (touch, larger text)
var test_args := {}


func _parse_test_args() -> void:
	for arg in OS.get_cmdline_user_args():
		var parts := arg.trim_prefix("--").split("=", true, 1)
		test_args[parts[0]] = parts[1] if parts.size() > 1 else "1"
	if test_args.has("flags"):
		for f in str(test_args["flags"]).split(",", false):
			set_flag(f)
	if test_args.has("parts"):
		# --parts=raiju,memory_1 installs deck parts as if bought.
		for id in str(test_args["parts"]).split(",", false):
			install_part(id)
	if test_args.has("pronouns"):
		pronouns = test_args["pronouns"]
	if test_args.has("portrait"):
		portrait = int(test_args["portrait"])
	if test_args.has("location"):
		location = test_args["location"]
	if test_args.has("money"):
		money = int(test_args["money"])
	if test_args.has("programs"):
		# --programs=HAMMER:1,DRILL:2 adds or upgrades owned programs.
		for item in str(test_args["programs"]).split(",", false):
			var kv := item.split(":")
			programs[kv[0]] = int(kv[1]) if kv.size() > 1 else 1
	if test_args.has("loadout"):
		loadout = Array(str(test_args["loadout"]).split(",", false))
	if test_args.has("scene"):
		if test_args.has("target"):
			cyber_target = test_args["target"]
		goto_scene.call_deferred("res://scenes/%s.tscn" % test_args["scene"])
	if test_args.has("shot"):
		saving_enabled = test_args.has("save")
		_test_drive.call_deferred()


## Optionally run --action=... on the scene after --wait seconds, then save
## a screenshot to --shot=path after --delay more seconds and quit.
func _test_drive() -> void:
	await get_tree().create_timer(float(test_args.get("wait", "1.5"))).timeout
	if test_args.has("action"):
		var scene := get_tree().current_scene
		for action in str(test_args["action"]).split(";", false):
			if scene.has_method("test_action"):
				scene.test_action(action)
			await get_tree().create_timer(0.3).timeout
	await get_tree().create_timer(float(test_args.get("delay", "1.0"))).timeout
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	img.save_png(test_args["shot"])
	print("screenshot: ", test_args["shot"])
	get_tree().quit()
