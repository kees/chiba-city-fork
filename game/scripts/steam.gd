# SPDX-License-Identifier: Apache-2.0
## Steam, in Steam builds only: those exported by make export-steam, with
## GodotSteam's export templates (Steamworks compiled into the engine) and
## the custom feature "steam". Everywhere else (the public builds,
## Android, the editor, anyone's own build) it does nothing, and nothing
## here names the Steam class, so every build compiles it.
##
## It starts Steamworks (callbacks run by GodotSteam itself) and unlocks
## the achievements of data/steam.json when the player holds any of an
## achievement's flags: as a flag is set, and on every save and load,
## which also catches programs (computed flags) and saves made before the
## player had Steam. Cloud saves need no code: Steam Auto-Cloud syncs the
## user:// folder (design/steam.md).
extends Node

var _steam: Object = null
var _achievements: Array = []
var _unlocked := {}
var _dirty := false


func _ready() -> void:
	if not OS.has_feature("steam") or not Engine.has_singleton("Steam"):
		return
	var spec = JSON.parse_string(FileAccess.get_file_as_string("res://data/steam.json"))
	if not spec is Dictionary:
		push_warning("Steam: data/steam.json is unreadable")
		return
	var steam := Engine.get_singleton("Steam")
	var init: Dictionary = steam.steamInitEx(int(spec.get("app_id", 0)), true)
	if int(init.get("status", -1)) != 0:
		push_warning("Steam: %s" % init.get("verbal", "not available"))
		return
	_steam = steam
	_achievements = spec.get("achievements", [])
	Game.flag_set.connect(_on_flag)
	Game.saved.connect(sync)
	Game.journal_changed.connect(sync)
	sync()


## Whether Steamworks started (a Steam build, run through Steam).
func active() -> bool:
	return _steam != null


func _on_flag(flag: String) -> void:
	for a in _achievements:
		if flag in a["flags"]:
			_unlock(a["id"])
	_store()


## Unlock every achievement whose flags the player holds.
func sync() -> void:
	for a in _achievements:
		if not _unlocked.has(a["id"]) and a["flags"].any(func(f): return Game.has_flag(f)):
			_unlock(a["id"])
	_store()


func _unlock(id: String) -> void:
	if _unlocked.has(id):
		return
	_unlocked[id] = true
	_steam.setAchievement(id)
	_dirty = true


func _store() -> void:
	if _dirty:
		_steam.storeStats()
		_dirty = false
