# SPDX-License-Identifier: Apache-2.0
## Time loading each location's art (background and character layers),
## cold: godot --path game -s res://tests/load_time.gd
extends SceneTree


func _init() -> void:
	var total := 0.0
	var dir := DirAccess.open("res://data/locations")
	for f in dir.get_files():
		if not f.ends_with(".json") or f.ends_with(".regions.json"):
			continue
		var data: Dictionary = JSON.parse_string(
			FileAccess.open("res://data/locations/" + f, FileAccess.READ).get_as_text())
		var paths: Array = [data["background"]]
		for layer in data.get("layers", []):
			paths.append(layer["image"])
		var t0 := Time.get_ticks_usec()
		var held := []
		for p in paths:
			held.append(load(p))
		var ms := (Time.get_ticks_usec() - t0) / 1000.0
		total += ms
		print("%-16s %6.1f ms  (%d images)" % [f.get_basename(), ms, paths.size()])
	print("all locations: %.0f ms" % total)
	quit()
