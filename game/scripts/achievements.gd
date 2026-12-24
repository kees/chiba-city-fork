# SPDX-License-Identifier: Apache-2.0
## Achievements in builds without Steam (Steam's own overlay announces them
## in Steam builds, steam.gd): the same list, data/steam.json, unlocked the
## same way, when the player holds any of an achievement's flags (as a flag
## is set, and at every save, which also catches computed flags such as
## pulled programs). What is earned is kept in user://achievements.json,
## across every save, the way Steam keeps it per account. A new unlock is
## announced at the top right (AchievementNotice); loading a save records
## what it had already earned without announcing it. The title screen
## lists them (AchievementsPanel). Screenshot runs (Game.saving_enabled
## off) record and announce nothing.
extends Node

const PATH := "user://achievements.json"
## How long each notice stays up, and how long one takes to slide in.
const NOTICE_SECONDS := 4.0
const SLIDE := 0.35

var _achievements: Array = []
var _unlocked := {}
var _queue: Array = []
var _showing := false


func _ready() -> void:
	if not enabled():
		return
	# Notices slide in and out (tweens this node owns) while the game is
	# paused too: a browser or the pause menu is open.
	process_mode = Node.PROCESS_MODE_ALWAYS
	var spec = JSON.parse_string(FileAccess.get_file_as_string("res://data/steam.json"))
	if spec is Dictionary:
		_achievements = spec.get("achievements", [])
	var saved = JSON.parse_string(FileAccess.get_file_as_string(PATH)) \
		if FileAccess.file_exists(PATH) else null
	if saved is Dictionary:
		_unlocked = saved.get("unlocked", {})
	# A flag set unlocks only the achievements that name it, so a flag set
	# while a save loads announces nothing the save had already earned.
	Game.flag_set.connect(func(flag): _check(true, flag))
	Game.saved.connect(func(): _check(true))
	Game.loaded.connect(func(): _check(false))


## Whether this build keeps its own achievements: every build but Steam's.
func enabled() -> bool:
	return not OS.has_feature("steam")


## The achievements, in data/steam.json's order: id, name, desc, hidden.
func all() -> Array:
	return _achievements


func is_unlocked(id: String) -> bool:
	return _unlocked.has(id)


func unlocked_count() -> int:
	return _achievements.filter(func(a): return is_unlocked(a["id"])).size()


## The icon of an achievement, earned or locked (game/art/achievements/,
## tools/achievement_icons.py).
func icon(id: String, earned: bool) -> Texture2D:
	return load("res://art/achievements/%s%s.png" % [id, "" if earned else "_locked"])


## Unlock every achievement whose flags the player holds (only those that
## name only_flag, if given); announce the new ones when asked.
func _check(announce: bool, only_flag := "") -> void:
	if not Game.saving_enabled:
		return
	var fresh := []
	for a in _achievements:
		if only_flag != "" and not only_flag in a["flags"]:
			continue
		if not is_unlocked(a["id"]) and a["flags"].any(func(f): return Game.has_flag(f)):
			_unlocked[a["id"]] = Time.get_datetime_string_from_system()
			fresh.append(a)
	if fresh.is_empty():
		return
	var f := FileAccess.open(PATH, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify({"unlocked": _unlocked}, " "))
	if announce:
		for a in fresh:
			notify(a["id"])


## Announce an achievement (queued, one at a time). Test action
## achievement:ID in the street calls it for screenshots.
func notify(id: String) -> void:
	_queue.append(id)
	if not _showing:
		_show_next()


func _show_next() -> void:
	if _queue.is_empty():
		_showing = false
		return
	_showing = true
	var id: String = _queue.pop_front()
	var spec: Dictionary = {}
	for a in _achievements:
		if a["id"] == id:
			spec = a
	if spec.is_empty():
		_show_next()
		return
	var layer := CanvasLayer.new()
	layer.layer = 90
	layer.process_mode = Node.PROCESS_MODE_ALWAYS
	var notice := _notice(spec)
	# Unseen until its size is known and it waits past the right edge.
	notice.modulate.a = 0.0
	layer.add_child(notice)
	get_tree().root.add_child(layer)
	# Slide in from the right edge, wait, slide back out, then the next.
	await get_tree().process_frame
	var shown := notice.position.x
	notice.position.x = shown + notice.size.x + 60
	notice.modulate.a = 1.0
	Audio.play_sfx("win")
	var tw := create_tween()
	tw.tween_property(notice, "position:x", shown, SLIDE).set_trans(Tween.TRANS_CUBIC) \
		.set_ease(Tween.EASE_OUT)
	tw.tween_interval(NOTICE_SECONDS)
	tw.tween_property(notice, "position:x", shown + notice.size.x + 60, SLIDE) \
		.set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	await tw.finished
	layer.queue_free()
	_show_next()


## The notice: the achievement's icon, ACHIEVEMENT UNLOCKED, and its name.
func _notice(spec: Dictionary) -> PanelContainer:
	var panel := PanelContainer.new()
	var sb: StyleBoxFlat = Game.theme.get_stylebox("panel", "PanelContainer").duplicate()
	sb.bg_color = Color(0.02, 0.025, 0.04, 0.96)
	sb.border_color = Game.COLOR_CYAN
	sb.set_border_width_all(2)
	sb.content_margin_left = 14
	sb.content_margin_right = 22
	sb.content_margin_top = 12
	sb.content_margin_bottom = 12
	panel.add_theme_stylebox_override("panel", sb)
	panel.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	panel.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	panel.offset_top = 130
	panel.offset_right = -40
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	panel.add_child(row)
	var pic := TextureRect.new()
	pic.texture = icon(spec["id"], true)
	pic.custom_minimum_size = Vector2(72, 72)
	pic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	pic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	row.add_child(pic)
	var words := VBoxContainer.new()
	words.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_child(words)
	var head := Label.new()
	head.text = "ACHIEVEMENT UNLOCKED"
	head.add_theme_font_override("font", Game.FONT_MONO)
	head.add_theme_font_size_override("font_size", 18)
	head.add_theme_color_override("font_color", Game.COLOR_CYAN)
	words.add_child(head)
	var title := Label.new()
	title.text = spec.get("name", spec["id"])
	title.add_theme_font_override("font", Game.FONT_HEAD)
	title.add_theme_font_size_override("font_size", 28)
	title.add_theme_color_override("font_color", Game.COLOR_GOLD)
	words.add_child(title)
	return panel
