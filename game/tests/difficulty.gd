# SPDX-License-Identifier: Apache-2.0
## Plays ICE fights headlessly with the decks a player has when the story
## reaches each one (design/combat.md, "Difficulty by progression"). Fights
## are deterministic, so three policies play them:
##
## - sloppy: autopilot. DRILL while there is shell, SPIKE after, PATCH when
##   low, GHOST near the trace limit; never PROBE or MIRROR.
## - greedy: looks one turn ahead, trying every way to spend the turn's
##   cycles, and keeps the turn that leaves the best position.
## - best: a beam search over whole fights. It reports the safest win it
##   finds (most integrity left, then fewest rounds) and, under "fast", the
##   fastest. A win it finds is a proof that the deck can win; a loss is
##   not a proof of the opposite.
##
## Every policy knows the ICE's whole pattern, as a player does who has
## probed it once or retried the run. Pulled programs and the copy's
## parting gifts are never counted: a deck here is the starting deck plus
## purchases. Used by difficulty_test.gd (make difficulty) and
## combat_test.gd (make test).
extends RefCounted

## The starting deck, which every player has.
const STARTER := {"PROBE": 1, "DRILL": 1, "SPIKE": 1, "MIRROR": 1, "PATCH": 1, "GHOST": 1}
const STARTER_DECK := {"cycles": 3, "integrity": 20, "memory": 8, "leak": 0}
## The copy COUNTERs the program used most; these are the likely ones.
const HABITS := ["SPIKE", "DRILL"]
const MAX_ROUNDS := 20
var beam_width := 300

## Story eras, from tests/eras.json: each era's targets, the money a player
## can have by then (budget), and its typical purchases.
var eras: Array = []
var required: Array = []
var starter_wins: Array = []
var finale: Array = []
## Fights only a four-cycle deck wins, and the routes to the fourth cycle:
## {"targets": [...], "routes": [RAIJU, cycle splitter]} (eras.json).
var fourth_cycle: Dictionary = {}
## Everything the shops sell that changes a deck: id -> {price, requires,
## after}. Ids are PROGRAM (bought), PROGRAM:LEVEL (an upgrade), or a deck
## part's id; "after" is the purchase this one needs first.
var catalog := {}


func _init() -> void:
	var spec: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(
		"res://tests/eras.json"))
	eras = spec["eras"]
	required = spec["required"]
	starter_wins = spec["starter_wins"]
	finale = spec["finale"]
	fourth_cycle = spec.get("fourth_cycle", {})
	var shops: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(
		"res://data/shops.json"))
	# A purchase's requires lists the flags it needs: its own, and the one
	# that opens its shop (eras.json shop_requires).
	for sid in shops:
		var shop: Dictionary = shops[sid]
		var gate: Array = [spec["shop_requires"][sid]] if spec["shop_requires"].has(sid) else []
		for id in shop.get("programs", []):
			catalog[id] = {"price": int(Combat.level_spec(id, 1)["price"]), "requires": gate,
				"after": ""}
		for part in shop.get("deck", []):
			catalog[part["id"]] = {"price": int(part["price"]), "after": "", "part": part,
				"requires": gate + ([part["requires"]] if part.has("requires") else [])}
		if shop.get("upgrades", false):
			for id in Combat.programs():
				var levels: Array = Combat.programs()[id]["levels"]
				for n in range(2, levels.size() + 1):
					var lv: Dictionary = levels[n - 1]
					if lv.has("price"):
						catalog["%s:%d" % [id, n]] = {"price": int(lv["price"]),
							"requires": gate + ([lv["requires"]] if lv.has("requires") else []),
							"after": "%s:%d" % [id, n - 1] if n > 2 else ""}


func era_of(target: String) -> Dictionary:
	for era in eras:
		if target in era["targets"]:
			return era
	return {}


## A purchase set with everything it needs first, in catalog order.
func closure(buys: Array) -> Array:
	var want := {}
	for id in buys:
		var at: String = id
		while at != "":
			want[at] = true
			at = catalog[at]["after"]
	return catalog.keys().filter(func(id): return want.has(id))


func cost(buys: Array) -> int:
	var total := 0
	for id in closure(buys):
		total += int(catalog[id]["price"])
	return total


## The deck and programs a purchase set gives: {"deck", "owned"}.
func deck_from(buys: Array) -> Dictionary:
	var deck := STARTER_DECK.duplicate()
	var owned := STARTER.duplicate()
	for id in closure(buys):
		if catalog[id].has("part"):
			for stat in ["memory", "integrity", "cycles", "leak"]:
				deck[stat] = int(deck[stat]) + int(catalog[id]["part"].get(stat, 0))
		elif ":" in id:
			var p: PackedStringArray = id.split(":")
			owned[p[0]] = maxi(int(owned.get(p[0], 1)), int(p[1]))
		else:
			owned[id] = 1
	return {"deck": deck, "owned": owned}


func measure_buys(target: String, buys: Array, policy: String) -> Dictionary:
	var d := deck_from(buys)
	return measure(target, d["deck"], d["owned"], policy)


## A minimal winning purchase set, found by starting from a set that wins
## and dropping the dearest purchase that still leaves a win, until none
## can go. Every set it reports was won by the beam search. Returns {} if
## the starting set does not win. After the first test, which tries every
## loadout, each smaller set is tried with the last winning loadout less
## what was dropped, topped up to the memory (fast, and still a proof).
func minimal_set(target: String, start: Array) -> Dictionary:
	var current := closure(start)
	var r := measure_buys(target, current, "best")
	if not r["won"]:
		return {}
	var progress := true
	while progress:
		progress = false
		# Programs the winning line never ran go first (their removal almost
		# always still wins), then the dearest.
		var plan: String = r["plan"]
		var order := current.duplicate()
		order.sort_custom(func(a, b):
			var ua: bool = not ":" in a and not catalog[a].has("part") and not a in plan
			var ub: bool = not ":" in b and not catalog[b].has("part") and not b in plan
			if ua != ub:
				return ua
			return catalog[a]["price"] > catalog[b]["price"])
		for id in order:
			# Dropping a purchase drops whatever needs it.
			var drop := [id]
			for other in current:
				var at: String = catalog[other]["after"]
				while at != "":
					if at == id:
						drop.append(other)
					at = catalog[at]["after"]
			var test := current.filter(func(x): return not x in drop)
			var d := deck_from(test)
			var load := topped_up(r["loadout"], d["owned"], int(d["deck"]["memory"]))
			var tr := measure_loadout(target, d["deck"], d["owned"], "best", load)
			tr["loadout"] = load
			if tr["won"]:
				current = test
				r = tr
				progress = true
				break
	return {"buys": current, "cost": cost(current), "result": r}


## A loadout's programs that are still owned and fit, then the default
## order's others while memory lasts.
func topped_up(load: Array, owned: Dictionary, memory: int) -> Array:
	var out := []
	var used := 0
	for id in load + loadout_for(owned, memory):
		if owned.has(id) and not id in out:
			var size := int(Combat.programs()[id]["size"])
			if used + size <= memory:
				out.append(id)
				used += size
	return out


## One measurement, with the loadout a player would pick: the best of
## every loadout that fills the memory (autopilot takes the default).
func measure(target: String, deck: Dictionary, owned: Dictionary, policy: String) -> Dictionary:
	var memory := int(deck.get("memory", 8))
	var choices: Array = [loadout_for(owned, memory)] if policy == "sloppy" \
		else loadouts(owned, memory)
	if policy == "best" and choices.size() > 4:
		# The beam search is costly: with many loadouts to choose from (a
		# deck stuffed with programs), run it on the two that competent
		# play does best with.
		var scored := []
		for load in choices:
			scored.append([rank(measure_loadout(target, deck, owned, "greedy", load)), load])
		scored.sort_custom(func(a, b): return a[0] > b[0])
		choices = [scored[0][1], scored[1][1]]
	var best := {}
	for load in choices:
		var r := measure_loadout(target, deck, owned, policy, load)
		r["loadout"] = load
		if best.is_empty() or rank(r) > rank(best):
			best = r
	return best


## Every loadout that holds PROBE, DRILL, and SPIKE, fits the memory, and
## has no room left for another owned program.
func loadouts(owned: Dictionary, memory: int) -> Array:
	var ids: Array = owned.keys()
	var out := []
	for mask in 1 << ids.size():
		var pick := []
		var used := 0
		for i in ids.size():
			if mask & (1 << i):
				pick.append(ids[i])
				used += int(Combat.programs()[ids[i]]["size"])
		if used > memory or not ("PROBE" in pick and "DRILL" in pick and "SPIKE" in pick):
			continue
		var full := true
		for id in ids:
			if not id in pick and used + int(Combat.programs()[id]["size"]) <= memory:
				full = false
		if full:
			out.append(pick)
	return out


## One measurement with a given loadout: a single fight, the finale chain
## (integrity carried, one loadout throughout), or the copy with the worse
## of its habits.
func measure_loadout(target: String, deck: Dictionary, owned: Dictionary, policy: String,
		load: Array) -> Dictionary:
	# The same deck, programs, and loadout come up again and again (the
	# cheapest-set search re-tests sets), and the result never changes.
	var k := str([target, deck, owned, policy, load, beam_width])
	if not _measured.has(k):
		_measured[k] = _measure_loadout(target, deck, owned, policy, load)
	return _measured[k].duplicate(true)


var _measured := {}


func _measure_loadout(target: String, deck: Dictionary, owned: Dictionary, policy: String,
		load: Array) -> Dictionary:
	if target == "finale":
		var hp := int(deck["integrity"])
		var total := {"won": true, "rounds": 0, "integrity": hp, "trace": 0, "plan": "",
			"stages": []}
		for t in finale:
			var d := deck.duplicate()
			d["start_integrity"] = hp
			var r := play(t, d, owned, policy, "", load)
			total["rounds"] += r["rounds"]
			total["trace"] = maxi(total["trace"], r["trace"])
			total["plan"] += "%s: %s; " % [t, r["plan"]]
			total["stages"].append(r)
			if not r["won"]:
				total["won"] = false
				total["why"] = "%s %s" % [t, r["why"]]
				return total
			hp = r["integrity"]
			total["integrity"] = hp
		return total
	if target == "copy_duel":
		var worst := {}
		for habit in HABITS:
			var r := play(target, deck, owned, policy, habit, load)
			if worst.is_empty() or rank(r) < rank(worst):
				worst = r
		return worst
	return play(target, deck, owned, policy, "", load)


func rank(r: Dictionary) -> int:
	return (100000 if r["won"] else 0) + r["integrity"] * 100 - r["rounds"]


func fast_rank(c: Combat) -> int:
	return -c.round_number * 100 + c.integrity


func new_fight(target: String, deck: Dictionary, owned: Dictionary, habit: String,
		load: Array) -> Combat:
	var c := Combat.new(target, deck, owned, load)
	c.habit = habit
	return c


## The programs a player loads: the most useful that fit the memory. A
## program bought for a fight is loaded before PATCH and GHOST.
func loadout_for(owned: Dictionary, memory: int) -> Array:
	var order := ["PROBE", "DRILL", "SPIKE", "MIRROR", "DECOY", "WORM", "HAMMER", "PATCH",
		"GHOST", "SCRUB"]
	var out := []
	var used := 0
	for id in order:
		if owned.has(id):
			var size := int(Combat.programs()[id]["size"])
			if used + size <= memory:
				out.append(id)
				used += size
	return out


func play(target: String, deck: Dictionary, owned: Dictionary, policy: String,
		habit: String, load: Array) -> Dictionary:
	var c := new_fight(target, deck, owned, habit, load)
	match policy:
		"sloppy":
			return play_sloppy(c)
		"greedy":
			return play_greedy(c)
	return play_best(c)


func result(c: Combat, plan: String) -> Dictionary:
	var why := ""
	if not c.won:
		why = "flatlined" if c.integrity == 0 else ("traced" if c.trace >= 100 else "too slow")
	return {"won": c.won, "rounds": c.round_number, "integrity": c.integrity,
		"trace": c.trace, "plan": plan, "why": why}


# ---------------------------------------------------------------- policies

func play_sloppy(c: Combat) -> Dictionary:
	var plan := ""
	while not c.over and c.round_number <= MAX_ROUNDS:
		var turn := []
		if c.integrity <= 8 and c.can_run("PATCH"):
			c.run("PATCH")
			turn.append("PATCH")
		if c.trace >= 75 and c.can_run("GHOST"):
			c.run("GHOST")
			turn.append("GHOST")
		while not c.over:
			var pick := ""
			if c.shell > 0 and c.can_run("DRILL"):
				pick = "DRILL"
			elif c.can_run("SPIKE"):
				pick = "SPIKE"
			elif c.can_run("DRILL"):
				pick = "DRILL"
			if pick == "":
				break
			c.run(pick)
			turn.append(pick)
		plan += " ".join(turn) + " | "
		c.end_turn()
	return result(c, plan)


func play_greedy(c: Combat) -> Dictionary:
	var node := {"c": c, "plan": ""}
	while not node["c"].over and node["c"].round_number <= MAX_ROUNDS:
		var best := {}
		var best_score := -INF
		for n in expand(node):
			var s := score(n["c"])
			if s > best_score:
				best_score = s
				best = n
		node = best
	return result(node["c"], node["plan"])


func play_best(c: Combat) -> Dictionary:
	var beam := [{"c": c, "plan": ""}]
	var wins := []
	var losses := []
	for _r in MAX_ROUNDS:
		var next := {}
		for node in beam:
			for n in expand(node):
				var nc: Combat = n["c"]
				if nc.over:
					(wins if nc.won else losses).append(n)
					continue
				# Each position is scored once, not again in every comparison.
				n["s"] = score(nc)
				var k := key(nc)
				if not next.has(k) or n["s"] > next[k]["s"]:
					next[k] = n
		if next.is_empty():
			break
		var nodes := next.values()
		nodes.sort_custom(func(a, b): return a["s"] > b["s"])
		beam = nodes.slice(0, beam_width)
	if not wins.is_empty():
		wins.sort_custom(func(a, b): return rank(result(a["c"], "")) > rank(result(b["c"], "")))
		var safe := result(wins[0]["c"], wins[0]["plan"])
		wins.sort_custom(func(a, b): return fast_rank(a["c"]) > fast_rank(b["c"]))
		safe["fast"] = result(wins[0]["c"], wins[0]["plan"])
		return safe
	# No win: report the loss that got furthest.
	var pool := losses if not losses.is_empty() else beam
	pool.sort_custom(func(a, b): return score(a["c"]) > score(b["c"]))
	var r := result(pool[0]["c"], pool[0]["plan"])
	r["won"] = false
	return r


## How good a position is, for the greedy turn and the beam.
func score(c: Combat) -> float:
	if c.over:
		if c.won:
			return 1e6 + c.integrity * 100 - c.round_number
		return -1e6 - c.core - c.shell
	var s := -4.0 * (c.core + c.shell) + 3.0 * c.integrity - 0.6 * c.trace
	s += 4.0 * c.charges.get("PATCH", 0) + 5.0 * c.charges.get("GHOST", 0)
	s -= 10.0 * c.seized.size()
	if c.worm_turns > 0:
		s += 4.0 * c.worm_turns * c.worm_damage
	return s


## Every distinct position after one turn: every order of the programs
## that fit this turn's cycles, then the ICE's action.
func expand(node: Dictionary) -> Array:
	var out := {}
	var seen := {}
	var stack := [node]
	while not stack.is_empty():
		var n: Dictionary = stack.pop_back()
		var c: Combat = n["c"]
		var ended := clone(c)
		ended.end_turn()
		var k := key(ended)
		if not out.has(k):
			out[k] = {"c": ended, "plan": n["plan"] + " |"}
		for id in c.loadout:
			if not c.can_run(id) or pointless(c, id):
				continue
			var nc := clone(c)
			nc.run(id)
			var plan: String = n["plan"] + " " + id
			if nc.over:
				out[key(nc) + plan] = {"c": nc, "plan": plan}
				continue
			var tk := key(nc) + "/" + str(nc.ran_this_turn.back()) + "/" + str(nc.cycles)
			if seen.has(tk):
				continue
			seen[tk] = true
			stack.append({"c": nc, "plan": plan})
	return out.values()


## Moves that can only waste a cycle or a charge.
func pointless(c: Combat, id: String) -> bool:
	var lv := Combat.level_spec(id, c.levels[id])
	if lv.has("trace") and not lv.has("release") and c.trace == 0:
		return true
	if lv.has("heal") and not lv.has("ward") and c.integrity >= c.max_integrity:
		return true
	if lv.has("expose") and c.exposed_turns >= 2:
		return true
	return false


func key(c: Combat) -> String:
	var ran := c.ran_this_turn.duplicate()
	ran.sort()
	return str([c.shell, c.max_shell, c.core, c.integrity, c.trace, c.intent_index, c.cycles,
		c.ward, c.charges, c.locked, c.locked_turns, c.decoy, c.worm_turns, c.exposed_turns,
		c.stunned, c.deflect_next, c.reflect, c.retained, c.player_read, c.seized, c.loadout,
		ran, c.over, c.won])


## Every state variable clone() copies (the rest come from the target's
## spec). missing_copies() names any Combat has grown since.
const COPIED := ["integrity", "max_integrity", "max_cycles", "cycles", "ward", "trace",
	"trace_per_round", "round_number", "loadout", "levels", "charges", "locked", "locked_turns",
	"decoy", "worm_damage", "worm_turns", "target_id", "ice_name", "target_name", "family",
	"win", "shell", "max_shell", "core", "max_core", "pattern", "intent_index", "revealed",
	"exposed_turns", "pull", "pulled", "owned_ids", "stunned", "deflect_next", "reflect",
	"color", "retained", "habit", "player_read", "seized", "skimmed", "ran_this_turn", "over",
	"won"]


func missing_copies() -> Array:
	var out := []
	var c := Combat.new("housing_registry")
	for p in c.get_script().get_script_property_list():
		var pname: String = p["name"]
		if p["usage"] & PROPERTY_USAGE_SCRIPT_VARIABLE and not pname.begins_with("_") \
				and not pname.ends_with(".gd") and not pname in COPIED:
			out.append(pname)
	return out


## A copy of a fight. It starts from a blank one: setting up a fight from
## its target's spec cost most of a copy's time, and every field is
## overwritten here anyway.
func clone(c: Combat) -> Combat:
	var n: Combat = Combat.new()
	n.target_id = c.target_id
	n.ice_name = c.ice_name
	n.target_name = c.target_name
	n.family = c.family
	n.win = c.win
	n.color = c.color
	n.integrity = c.integrity
	n.max_integrity = c.max_integrity
	n.max_cycles = c.max_cycles
	n.cycles = c.cycles
	n.ward = c.ward
	n.trace = c.trace
	n.trace_per_round = c.trace_per_round
	n.round_number = c.round_number
	n.loadout = c.loadout.duplicate()
	n.levels = c.levels
	n.charges = c.charges.duplicate()
	n.locked = c.locked
	n.locked_turns = c.locked_turns
	n.decoy = c.decoy
	n.worm_damage = c.worm_damage
	n.worm_turns = c.worm_turns
	n.shell = c.shell
	n.max_shell = c.max_shell
	n.core = c.core
	n.max_core = c.max_core
	n.pattern = c.pattern
	n.intent_index = c.intent_index
	n.revealed = c.revealed
	n.exposed_turns = c.exposed_turns
	n.pull = c.pull
	n.pulled = c.pulled
	n.owned_ids = c.owned_ids
	n.stunned = c.stunned
	n.deflect_next = c.deflect_next
	n.reflect = c.reflect
	n.retained = c.retained
	n.habit = c.habit
	n.player_read = c.player_read
	n.seized = c.seized.duplicate()
	n.skimmed = c.skimmed
	n.ran_this_turn = c.ran_this_turn.duplicate()
	n.over = c.over
	n.won = c.won
	n._rng.state = c._rng.state
	return n
