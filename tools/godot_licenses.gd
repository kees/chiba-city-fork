# SPDX-License-Identifier: Apache-2.0
## Write the Godot Engine's license and its bundled components' notices,
## as the Licenses screen shows them (game/scripts/licenses.gd), to a text
## file for shipping beside the desktop builds (make licenses):
##
##   godot --headless --path game -s tools/godot_licenses.gd -- OUT.txt
extends SceneTree

const Licenses := preload("res://scripts/licenses.gd")


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		push_error("godot_licenses.gd: give the output path")
		quit(1)
		return
	var f := FileAccess.open(args[0], FileAccess.WRITE)
	if f == null:
		push_error("godot_licenses.gd: cannot write %s" % args[0])
		quit(1)
		return
	f.store_string(Licenses.godot_text() + "\n\n" + Licenses.engine_parts_text())
	quit(0)
