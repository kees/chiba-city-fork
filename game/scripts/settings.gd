# SPDX-License-Identifier: Apache-2.0
## Player settings: volumes, text speed, display mode, and scene effects,
## persisted to user://settings.cfg and applied to the audio buses and
## window.
extends Node

## Emitted when a setting that scenes show changes (scene effects).
signal display_changed

const PATH := "user://settings.cfg"
const BUSES := ["Master", "Music", "SFX", "Voice"]

## Linear volume 0..1 per bus.
var volume := {"Master": 0.8, "Music": 0.7, "SFX": 0.8, "Voice": 1.0}
## Multiplier for dialog typing speed; 4.0 is effectively instant.
var text_speed := 1.0
var fullscreen := false
## Animated lights, screens, steam, and the like in street scenes; off
## for weak machines.
var scene_fx := true


func _ready() -> void:
	for bus in BUSES:
		if AudioServer.get_bus_index(bus) == -1:
			AudioServer.add_bus()
			var idx := AudioServer.bus_count - 1
			AudioServer.set_bus_name(idx, bus)
			AudioServer.set_bus_send(idx, "Master")
	load_settings()
	apply()


func load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) != OK:
		return
	for bus in BUSES:
		volume[bus] = clampf(cfg.get_value("audio", bus, volume[bus]), 0.0, 1.0)
	text_speed = clampf(cfg.get_value("text", "speed", text_speed), 0.25, 4.0)
	fullscreen = cfg.get_value("display", "fullscreen", fullscreen)
	scene_fx = cfg.get_value("display", "scene_fx", scene_fx)


func save_settings() -> void:
	var cfg := ConfigFile.new()
	for bus in BUSES:
		cfg.set_value("audio", bus, volume[bus])
	cfg.set_value("text", "speed", text_speed)
	cfg.set_value("display", "fullscreen", fullscreen)
	cfg.set_value("display", "scene_fx", scene_fx)
	cfg.save(PATH)


func apply() -> void:
	for bus in BUSES:
		var idx := AudioServer.get_bus_index(bus)
		var v: float = volume[bus]
		AudioServer.set_bus_volume_db(idx, linear_to_db(maxf(v, 0.0001)))
		AudioServer.set_bus_mute(idx, v <= 0.001)
	# A phone is always full screen (immersive); windowed would bring back
	# its system bars.
	if DisplayServer.get_name() != "headless" and not OS.has_feature("mobile"):
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if fullscreen
			else DisplayServer.WINDOW_MODE_WINDOWED)
