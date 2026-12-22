# SPDX-License-Identifier: Apache-2.0
## The license texts the game ships, by section: its own (Apache-2.0 code,
## CC BY-SA 4.0 assets), the credits for third-party assets, the fonts'
## OFL, and the Godot Engine's MIT license with every component bundled in
## the engine, read from the running engine itself. The Licenses screen
## (licenses_panel.gd) shows them; tools/godot_licenses.gd writes the
## engine's for the desktop builds. Uses no autoloads, so a bare script
## run (godot -s) can load it.
extends RefCounted

const SECTIONS := ["THIS GAME", "CREDITS", "FONTS", "GODOT ENGINE", "ENGINE PARTS"]
const FONTS := {"chakrapetch": "Chakra Petch", "ibmplexsans": "IBM Plex Sans",
	"sharetechmono": "Share Tech Mono", "notosansjp": "Noto Sans JP (signs in the art)"}


static func text_for(section: String) -> String:
	match section:
		"THIS GAME":
			return ("Chiba City Fork is free, and published with its source.\n\n"
				+ "Its code is licensed under the Apache License 2.0, and its own art, "
				+ "voices, and music under Creative Commons Attribution-ShareAlike 4.0. "
				+ "Third-party material keeps its own license (CREDITS).\n\n"
				+ "================ Apache License 2.0 ================\n\n"
				+ _read("res://licenses/LICENSE.txt")
				+ "\n\n================ CC BY-SA 4.0 ================\n\n"
				+ _read("res://licenses/LICENSE-ASSETS.txt"))
		"CREDITS":
			return _read("res://licenses/CREDITS.md")
		"FONTS":
			var out := ""
			for id in FONTS:
				out += "================ %s ================\n\n%s\n\n" % [FONTS[id],
					_read("res://licenses/OFL-%s.txt" % id)]
			return out
		"GODOT ENGINE":
			return godot_text()
		"ENGINE PARTS":
			return engine_parts_text()
	return ""


static func _read(path: String) -> String:
	var f := FileAccess.open(path, FileAccess.READ)
	return f.get_as_text() if f else "(missing: %s)" % path


## The Godot Engine's own license, from the engine this game runs on.
static func godot_text() -> String:
	# The version without the build's name: the desktop builds' notices are
	# written by the build host's engine, not the template they ship.
	var info := Engine.get_version_info()
	var version := "%d.%d.%d-%s" % [info["major"], info["minor"], info["patch"], info["status"]]
	return ("This game uses the Godot Engine %s, available under the following "
		+ "license.\n\n%s") % [version, Engine.get_license_text()]


## Every third-party component bundled in the engine, with its copyright
## and license, then the full text of each license they use.
static func engine_parts_text() -> String:
	var out := "Third-party components bundled in the Godot Engine:\n\n"
	for component in Engine.get_copyright_info():
		out += "- %s\n" % component["name"]
		for part in component["parts"]:
			for line in part["copyright"]:
				out += "    (c) %s\n" % line
			out += "    License: %s\n" % part["license"]
		out += "\n"
	var licenses := Engine.get_license_info()
	for name in licenses:
		out += "================ %s ================\n\n%s\n\n" % [name, licenses[name]]
	return out
