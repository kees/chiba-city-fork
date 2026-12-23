# SPDX-License-Identifier: Apache-2.0
## Turn-based ICE combat rules, independent of presentation.
##
## Each turn the player spends cycles on the programs loaded in their
## deck; then the ICE carries out the intent it telegraphed. Trace rises
## every round; at 100 the run is traced and fails. Breaking the ICE's
## core wins. Programs come from data/programs.json and ICE from
## data/ice.json; see design/combat.md.
class_name Combat
extends RefCounted

signal changed
signal event(kind: String, info: Dictionary)

const TRACE_PER_ROUND := 10
const EXPOSED_FACTOR := 1.5

static var _programs := {}
static var _ice := {}


static func _load(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("cannot open %s" % path)
		return {}
	var parsed = JSON.parse_string(f.get_as_text())
	return parsed if parsed is Dictionary else {}


## Every program, keyed by id, in display order.
static func programs() -> Dictionary:
	if _programs.is_empty():
		_programs = _load("res://data/programs.json")
	return _programs


static func ice_specs() -> Dictionary:
	if _ice.is_empty():
		_ice = _load("res://data/ice.json")
	return _ice


## The parameters of a program at a level (1-based), clamped to the levels
## that exist.
static func level_spec(id: String, level: int) -> Dictionary:
	var levels: Array = programs()[id]["levels"]
	return levels[clampi(level, 1, levels.size()) - 1]


static func max_level(id: String) -> int:
	return programs()[id]["levels"].size()


## Display name: "DRILL", "DRILL II", ...
static func display_name(id: String, level: int) -> String:
	const NUMERALS := ["", "", " II", " III", " IV"]
	return id + NUMERALS[clampi(level, 1, 4)]


var integrity := 20
var max_integrity := 20
var max_cycles := 3
var cycles := 3
var ward := 0
var trace := 0
var trace_per_round := TRACE_PER_ROUND
var round_number := 1
## Programs in the deck, in display order, and their levels.
var loadout: Array = []
var levels := {}
var charges := {}
var locked := ""
var locked_turns := 0
var decoy := false
var worm_damage := 0
var worm_turns := 0

var target_id := ""
var ice_name := ""
var target_name := ""
var family := ""
var win: Dictionary = {}
var shell := 0
var max_shell := 0
var core := 0
var max_core := 0
var pattern: Array = []
var intent_index := 0
var revealed := false
var exposed_turns := 0

## The program this ICE yields when it goes down while exposed, and the
## one actually pulled ("" until then, or if the player owns it already).
var pull := ""
var pulled := ""
var owned_ids: Array = []
var stunned := false
## The ICE's DEFLECT: the player's next program is spent without effect.
var deflect_next := false
## The player's REDIRECT: the ICE's next damage this round hits its core.
var reflect := false
var color := ""
## RETENTION's hold: while set, the player cannot jack out.
var retained := false
## The copy's tells: the player's most used program (set by the scene),
## which COUNTER locks, and READ, which makes its next hit 50% stronger.
var habit := ""
var player_read := false
## Programs the REPOSSESSOR has taken for the rest of the run.
var seized: Array = []
## Yen skimmed by SKIM during this run, paid out on jacking out.
var skimmed := 0
## Programs run this turn, for the EXAMINER's quizzes.
var ran_this_turn: Array = []

var over := false
var won := false
var _rng := RandomNumberGenerator.new()


## deck: {"cycles", "integrity", "leak"}; owned: {id: level}; loadout: ids
## to load. With no loadout, every owned program is loaded. With no target,
## a blank fight for a copy to fill in (tests/difficulty.gd clone()).
func _init(target := "", deck := {}, owned := {}, load_ids := [], seed := 917) -> void:
	_rng.seed = seed
	target_id = target
	if target == "":
		return
	var spec: Dictionary = ice_specs()[target]
	ice_name = spec["name"]
	target_name = spec["target"]
	family = spec.get("family", "")
	win = spec.get("win", {})
	pull = spec.get("pull", "")
	color = spec.get("color", "")
	shell = int(spec["shell"])
	max_shell = shell
	core = int(spec["core"])
	max_core = core
	pattern = spec["pattern"]
	trace_per_round = int(spec.get("trace_per_round", TRACE_PER_ROUND))
	max_cycles = int(deck.get("cycles", 3))
	cycles = max_cycles
	max_integrity = int(deck.get("integrity", 20))
	integrity = mini(int(deck.get("start_integrity", max_integrity)), max_integrity)
	# A leaky deck adds to the trace every round, on top of the ICE's own.
	trace_per_round += int(deck.get("leak", 0))
	var own := owned.duplicate()
	if own.is_empty():
		for id in ["PROBE", "DRILL", "SPIKE", "MIRROR", "PATCH", "GHOST"]:
			own[id] = 1
	owned_ids = own.keys()
	var ids: Array = load_ids if not load_ids.is_empty() else own.keys()
	for id in programs():
		if id in ids and own.has(id):
			loadout.append(id)
			levels[id] = int(own[id])
			var p: Dictionary = programs()[id]
			var lv := level_spec(id, levels[id])
			if lv.has("charges") or p.has("charges"):
				charges[id] = int(lv.get("charges", p.get("charges", 0)))


func cost(id: String) -> int:
	return int(programs()[id]["cost"])


func desc(id: String) -> String:
	return level_spec(id, levels.get(id, 1))["desc"]


func intent(offset := 0) -> Dictionary:
	return pattern[(intent_index + offset) % pattern.size()]


func exposed() -> bool:
	return exposed_turns > 0


## The damage a program's hit would deal right now, exposure included, as
## _apply deals it; 0 for a program that deals none at once (a worm's
## ticks come later). Shown on the buttons while the ICE is exposed.
func hit_now(id: String) -> int:
	var lv := level_spec(id, levels.get(id, 1))
	var amount := 0
	if lv.has("damage"):
		amount = int(lv["damage"])
	elif lv.has("core"):
		amount = int(lv["shell"]) if shell > 0 else int(lv["core"])
	elif lv.has("core_only"):
		amount = int(lv["core_only"])
	elif lv.has("shell_only") and shell > 0:
		amount = int(lv["shell_only"])
	if exposed():
		amount = int(amount * EXPOSED_FACTOR)
	return amount


func can_run(id: String) -> bool:
	if over or id == locked or not levels.has(id) or not id in loadout:
		return false
	if charges.has(id) and charges[id] <= 0:
		return false
	return cost(id) <= cycles


## Whether a program's lasting effect is in play: PROBE's exposure, a ward,
## a decoy, a worm, a reflection, or a freeze. One-shot effects never are.
func active(id: String) -> bool:
	if not levels.has(id):
		return false
	var lv := level_spec(id, levels[id])
	return (lv.has("expose") and exposed()) or (lv.has("ward") and ward > 0) \
		or (lv.has("decoy") and decoy) or (lv.has("worm") and worm_turns > 0) \
		or (lv.has("reflect") and reflect) or (lv.has("stun") and stunned)


func _damage_ice(amount: int, core_only := false, shell_only := false) -> void:
	if exposed():
		amount = int(amount * EXPOSED_FACTOR)
	if not core_only and shell > 0:
		var absorbed := mini(shell, amount)
		shell -= absorbed
		amount -= absorbed
		event.emit("shell_hit", {"amount": absorbed})
		if shell == 0:
			event.emit("shell_break", {})
	if shell_only:
		return
	if amount > 0:
		core = maxi(core - amount, 0)
		event.emit("core_hit", {"amount": amount})
	if core == 0:
		over = true
		won = true
		event.emit("ice_down", {})
		# Breaking exposed ICE leaves its code readable: copy one ability.
		if exposed() and pull != "" and not pull in owned_ids:
			pulled = pull
			event.emit("pulled", {"name": pull})


func run(id: String) -> void:
	if not can_run(id):
		return
	cycles -= cost(id)
	if charges.has(id):
		charges[id] -= 1
	_apply(id)
	changed.emit()


## A program's effect, once it has been paid for: by run(), or for free,
## charges untouched, by ECHO.
func _apply(id: String) -> void:
	event.emit("program", {"name": id})
	ran_this_turn.append(id)
	if deflect_next:
		deflect_next = false
		event.emit("deflected", {"name": id})
		return
	var lv := level_spec(id, levels[id])
	var core_before := core
	if lv.has("expose"):
		revealed = true
		exposed_turns = int(lv["expose"])
		event.emit("exposed", {})
	if lv.has("damage"):
		_damage_ice(int(lv["damage"]))
	if lv.has("core"):
		if shell > 0:
			_damage_ice(int(lv["shell"]))
		else:
			_damage_ice(int(lv["core"]), true)
	if lv.has("core_only"):
		_damage_ice(int(lv["core_only"]), true)
	if lv.has("shell_only"):
		if shell > 0:
			_damage_ice(int(lv["shell_only"]), false, true)
		else:
			event.emit("no_effect", {"name": id})
	if lv.has("ward"):
		ward += int(lv["ward"])
	if lv.has("heal"):
		integrity = mini(integrity + int(lv["heal"]), max_integrity)
	if lv.has("trace"):
		trace = maxi(trace - int(lv["trace"]), 0)
	if lv.has("decoy"):
		decoy = true
	if lv.has("stun"):
		stunned = true
		event.emit("stun", {})
	if lv.has("reflect"):
		reflect = true
		event.emit("reflect_ready", {})
	if lv.has("cycles"):
		cycles += int(lv["cycles"])
	if lv.has("skim") and core < core_before:
		var got := (core_before - core) * int(lv["skim"])
		skimmed += got
		event.emit("skimmed", {"amount": got})
	if lv.has("release") and retained:
		retained = false
		event.emit("released", {})
	if lv.has("echo"):
		# Repeat the previous program this turn: free, and without spending
		# its charges, so a one-charge program can run twice.
		var prev := ""
		for i in range(ran_this_turn.size() - 2, -1, -1):
			if ran_this_turn[i] != "ECHO":
				prev = ran_this_turn[i]
				break
		if prev != "" and levels.has(prev):
			event.emit("echo", {"name": prev})
			_apply(prev)
		else:
			event.emit("no_effect", {"name": "ECHO"})
	if lv.has("reclaim"):
		cycles += 2
		if not seized.is_empty():
			var back: String = seized.pop_back()
			loadout = programs().keys().filter(func(p): return p in loadout or p == back)
			event.emit("reclaimed", {"name": back})
	if lv.has("unlock") and locked != "":
		event.emit("unlocked", {"name": locked})
		locked = ""
		locked_turns = 0
	if lv.has("worm"):
		worm_damage = int(lv["worm"])
		worm_turns = int(lv["turns"])
		event.emit("worm", {"turns": worm_turns})


## ESCALATION's MIMIC: the player's last program this turn, turned around.
## Attacks hit the player, defenses and heals help the ICE, and trace
## reducers raise the trace. With nothing run, nothing happens.
func _mimic() -> void:
	var last := ""
	for i in range(ran_this_turn.size() - 1, -1, -1):
		if ran_this_turn[i] != "ECHO":
			last = ran_this_turn[i]
			break
	if last == "":
		event.emit("mimic", {"name": "", "effect": "nothing to copy"})
		return
	var lv := level_spec(last, levels.get(last, 1))
	var effect := ""
	var dmg := int(lv.get("damage", lv.get("core", lv.get("core_only", lv.get("shell_only", 0)))))
	if dmg > 0:
		var blocked := mini(ward, dmg)
		integrity = maxi(integrity - (dmg - blocked), 0)
		effect = "%d damage" % (dmg - blocked)
		event.emit("player_hit", {"amount": dmg - blocked, "blocked": blocked})
	elif lv.has("ward"):
		shell += int(lv["ward"])
		max_shell = maxi(max_shell, shell)
		effect = "+%d shell" % int(lv["ward"])
	elif lv.has("heal"):
		core = mini(core + int(lv["heal"]), max_core)
		effect = "+%d core" % int(lv["heal"])
	elif lv.has("trace"):
		trace = mini(trace + int(lv["trace"]), 100)
		effect = "+%d trace" % int(lv["trace"])
	else:
		effect = "no effect"
	event.emit("mimic", {"name": last, "effect": effect})


## The ICE acts, trace rises, and a new player turn begins.
func end_turn() -> void:
	if over:
		return
	var act := intent()
	if stunned:
		# Frozen: the intent is spent without effect.
		stunned = false
		event.emit("stunned", act)
		act = {"kind": "NONE", "desc": ""}
	else:
		event.emit("ice_act", act)
	if act.has("damage"):
		var dmg: int = act["damage"]
		if reflect:
			reflect = false
			event.emit("reflected", {"amount": dmg})
			_damage_ice(dmg, true)
			if over:
				changed.emit()
				return
		elif decoy:
			decoy = false
			event.emit("decoyed", {"amount": dmg})
		else:
			if player_read:
				player_read = false
				dmg = int(dmg * EXPOSED_FACTOR)
			var blocked := 0 if act.has("pierce") else mini(ward, dmg)
			dmg -= blocked
			integrity = maxi(integrity - dmg, 0)
			event.emit("player_hit", {"amount": dmg, "blocked": blocked})
	if act.has("shell"):
		shell = mini(shell + int(act["shell"]), max_shell + 4)
		max_shell = maxi(max_shell, shell)
	if act.has("heal"):
		core = mini(core + int(act["heal"]), max_core)
		event.emit("ice_heal", {"amount": act["heal"]})
	if act.has("deflect"):
		deflect_next = true
		event.emit("deflect_set", {})
	if act.has("retain"):
		retained = true
		event.emit("retained", {})
	if act.has("read"):
		player_read = true
		event.emit("read_you", {})
	if act.has("counter") and habit != "" and habit in loadout:
		locked = habit
		locked_turns = int(act["counter"]) + 1     # survives this turn's countdown
		event.emit("countered", {"name": habit, "turns": int(act["counter"])})
	if act.has("mimic"):
		_mimic()
		if integrity == 0:
			over = true
			event.emit("flatline", {})
			changed.emit()
			return
	if act.has("quiz"):
		# Answered by running the named program this turn: the ICE takes
		# core damage. Unanswered: trace rises.
		if act["quiz"] in ran_this_turn:
			event.emit("quiz_pass", {"name": act["quiz"]})
			_damage_ice(int(act.get("pass", 4)), true)
			if over:
				changed.emit()
				return
		else:
			trace = mini(trace + int(act["trace"]), 100)
			event.emit("quiz_fail", {"name": act["quiz"], "amount": act["trace"]})
	elif act.has("trace"):
		trace = mini(trace + int(act["trace"]), 100)
		event.emit("trace_up", {"amount": act["trace"]})
	# A lock lasts "lock" player turns (usually one).
	if locked_turns > 0:
		locked_turns -= 1
	if locked_turns == 0:
		locked = ""
	if act.has("lock"):
		# Never PROBE, and never the program that lifts locks.
		var options := loadout.filter(func(p): return p != "PROBE" \
			and not level_spec(p, levels[p]).has("unlock"))
		if not options.is_empty():
			locked = options[_rng.randi() % options.size()]
			locked_turns = int(act["lock"])
			event.emit("locked", {"name": locked, "turns": locked_turns})
	if act.has("seize"):
		# Takes the most expensive program still loaded, for the rest of
		# the run (RECLAIM can take it back).
		var options := loadout.filter(func(p): return p != "PROBE" \
			and not level_spec(p, levels[p]).has("reclaim"))
		if not options.is_empty():
			options.sort_custom(func(a, b): return cost(a) > cost(b))
			seized.append(options[0])
			loadout.erase(options[0])
			event.emit("seized", {"name": options[0]})
	intent_index += 1
	decoy = false
	reflect = false
	if integrity == 0:
		over = true
		event.emit("flatline", {})
		changed.emit()
		return
	trace = mini(trace + trace_per_round, 100)
	if trace >= 100:
		over = true
		event.emit("traced", {})
		changed.emit()
		return
	if trace >= 70:
		event.emit("trace_warn", {})
	exposed_turns = maxi(exposed_turns - 1, 0)
	# The decoded intents last as long as the exposure (PROBE's two turns),
	# so reading the ICE costs a cycle each time, not once per fight.
	if exposed_turns == 0:
		revealed = false
	ward = 0
	cycles = max_cycles
	ran_this_turn.clear()
	round_number += 1
	if worm_turns > 0:
		worm_turns -= 1
		event.emit("worm_tick", {"left": worm_turns})
		_damage_ice(worm_damage, true)
	changed.emit()
