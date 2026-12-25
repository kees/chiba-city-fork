# SPDX-License-Identifier: Apache-2.0
## Measures ICE fights with the decks of each target's era
## (tests/difficulty.gd, tests/eras.json): the starting deck, the era's
## typical purchases, and the cheapest winning purchase sets it can find.
## tools/difficulty.py (`make difficulty`) runs one target per process in
## parallel and merges the results; by hand:
##
##   godot --headless --path game --script res://tests/difficulty_test.gd \
##       -- --only=TARGET [--report=OUT.json] [--beam=N] [--ice=TRIAL.json] \
##       [--no-sets] [--part=base|typical|open|splitter]
##
## --ice merges trial numbers over ice.json; --no-sets skips the purchase
## search. --part measures one part, as tools/difficulty.py runs them in
## parallel: base (everything but the purchase search), or one search for
## the cheapest winning set, down from the era's typical purchases, from
## everything on open sale, or from the typical purchases with the cycle
## splitter for the RAIJU ({"set": ...}). Prints rounds (r), integrity
## left (i), and trace at the end (t) per policy.
extends SceneTree

const Difficulty := preload("res://tests/difficulty.gd")


func _initialize() -> void:
	var d := Difficulty.new()
	var missing := d.missing_copies()
	if not missing.is_empty():
		push_error("tests/difficulty.gd: clone() does not copy Combat's %s" % ", ".join(missing))
		quit(2)
		return
	var only := ""
	var report := ""
	var sets := true
	var part := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--only="):
			only = arg.substr(7)
		elif arg.begins_with("--part="):
			part = arg.substr(7)
		elif arg.begins_with("--beam="):
			d.beam_width = int(arg.substr(7))
		elif arg.begins_with("--report="):
			report = arg.substr(9)
		elif arg == "--no-sets":
			sets = false
		elif arg.begins_with("--ice="):
			# Trial numbers: targets in this file replace those in ice.json.
			Combat.ice_specs().merge(JSON.parse_string(
				FileAccess.get_file_as_string(arg.substr(6))), true)
	var rows := {}
	var previous: Array = []
	for era in d.eras:
		for target in era["targets"]:
			if only != "" and target != only:
				continue
			if part in ["typical", "open", "splitter"]:
				rows[target] = {"set": search(d, era, target, part)}
			else:
				rows[target] = measure_target(d, era, previous, target, sets and part == "")
		previous = era["typical"]
	if report != "":
		var f := FileAccess.open(report, FileAccess.WRITE)
		f.store_string(JSON.stringify(rows, "\t") + "\n")
	quit(0)


func measure_target(d, era: Dictionary, previous: Array, target: String,
		sets: bool) -> Dictionary:
	var row := {"era": era["id"], "budget": era["budget"], "typical_buys": era["typical"],
		"typical_cost": d.cost(era["typical"]), "previous_buys": previous}
	# The starting deck and the previous era's purchases, searched wide: a
	# win for either is what make difficulty must not find from the bank on.
	var width: int = d.beam_width
	d.beam_width = width * 3 / 2
	row["starter"] = d.measure_buys(target, [], "best")
	print("%-17s starter    best %s" % [target, cell(row["starter"])])
	row["previous"] = {}
	if not previous.is_empty():
		row["previous"] = d.measure_buys(target, previous, "best")
		print("%-17s previous   best %s" % [target, cell(row["previous"])])
	d.beam_width = width
	row["typical"] = {}
	for policy in ["sloppy", "greedy", "best"]:
		row["typical"][policy] = d.measure_buys(target, era["typical"], policy)
	var t: Dictionary = row["typical"]
	print("%-17s typical    sloppy %s  greedy %s  fast %s  safe %s" % [target,
		cell(t["sloppy"]), cell(t["greedy"]), cell(t["best"].get("fast", {})),
		cell(t["best"])])
	row["sets"] = []
	if sets and not row["starter"]["won"]:
		var seen := {}
		for start in ["typical", "open", "splitter"]:
			var m := search(d, era, target, start)
			if m.is_empty() or seen.has(str(m["buys"])):
				continue
			seen[str(m["buys"])] = true
			row["sets"].append(m)
	return row


## The cheapest winning set found descending from the era's typical
## purchases ("typical"), from everything the shops sell without a license
## or a clinic record ("open"), or, for a fight that needs a fourth cycle
## (eras.json fourth_cycle), from the typical purchases with the other
## route to it, the cycle splitter, in the RAIJU's place ("splitter");
## {} if that start does not win, or does not apply.
func search(d, era: Dictionary, target: String, start: String) -> Dictionary:
	var buys: Array = era["typical"]
	if start == "splitter":
		var routes: Array = d.fourth_cycle.get("routes", [])
		if not target in d.fourth_cycle.get("targets", []) or routes.size() < 2:
			return {}
		buys = buys.filter(func(id): return id != routes[0]) + [routes[1]]
	elif start == "open":
		buys = d.catalog.keys().filter(func(id): return d.closure([id]).all(
			func(x): return d.catalog[x]["requires"].is_empty()))
	var m: Dictionary = d.minimal_set(target, buys)
	if not m.is_empty():
		print("%-17s cheapest   %s (¥%d): %s" % [target, ", ".join(m["buys"]), m["cost"],
			cell(m["result"])])
	return m


func cell(r: Dictionary) -> String:
	if r.is_empty():
		return "-"
	if r["won"]:
		return "won r%d i%d t%d" % [r["rounds"], r["integrity"], r["trace"]]
	return "LOST r%d (%s)" % [r["rounds"], r["why"]]
