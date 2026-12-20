# SPDX-License-Identifier: Apache-2.0
## Turn-based ICE combat rules, independent of presentation.
##
## Each turn the player spends cycles on programs; then the ICE carries
## out the intent it telegraphed. Trace rises every round; at 100 the
## run is traced and fails. Breaking the ICE's core wins.
class_name Combat
extends RefCounted

signal changed
signal event(kind: String, info: Dictionary)

const PROGRAMS := {
	"PROBE": {"cost": 1, "desc": "Scan the ICE. Reveals its intents and exposes it until the end of your next turn (+50% damage)."},
	"DRILL": {"cost": 2, "desc": "Deal 5 damage. Hits the shell first; the excess carries into the core."},
	"SPIKE": {"cost": 1, "desc": "Deal 3 damage to the core, or 1 to the shell while any shell remains."},
	"MIRROR": {"cost": 1, "desc": "Gain 5 ward. Ward absorbs damage until your next turn."},
	"PATCH": {"cost": 2, "charges": 2, "desc": "Restore 6 integrity."},
	"GHOST": {"cost": 1, "charges": 1, "desc": "Reduce trace by 20."},
}

const ICE := {
	"housing_registry": {
		"name": "TENANCY WARDEN",
		"target": "Chiba Housing Registry",
		"shell": 8, "core": 24,
		"pattern": [
			{"kind": "AUDIT", "damage": 4, "desc": "Audit: 4 damage"},
			{"kind": "REINFORCE", "shell": 5, "desc": "Reinforce: +5 shell"},
			{"kind": "LOCK", "damage": 2, "desc": "Lock: 2 damage, disables a program"},
			{"kind": "EVICT", "damage": 8, "desc": "Evict: 8 damage"},
		],
	},
}

const MAX_CYCLES := 3
const TRACE_PER_ROUND := 10

var integrity := 20
var max_integrity := 20
var cycles := MAX_CYCLES
var ward := 0
var trace := 0
var round_number := 1
var charges := {}
var locked := ""

var ice_name := ""
var target_name := ""
var shell := 0
var max_shell := 0
var core := 0
var max_core := 0
var pattern: Array = []
var intent_index := 0
var revealed := false
var exposed_turns := 0

var over := false
var won := false
var _rng := RandomNumberGenerator.new()


func _init(target: String, seed := 917) -> void:
	_rng.seed = seed
	var spec: Dictionary = ICE[target]
	ice_name = spec["name"]
	target_name = spec["target"]
	shell = spec["shell"]
	max_shell = shell
	core = spec["core"]
	max_core = core
	pattern = spec["pattern"]
	for p in PROGRAMS:
		if PROGRAMS[p].has("charges"):
			charges[p] = PROGRAMS[p]["charges"]


func intent(offset := 0) -> Dictionary:
	return pattern[(intent_index + offset) % pattern.size()]


func exposed() -> bool:
	return exposed_turns > 0


func can_run(program: String) -> bool:
	if over or program == locked:
		return false
	if charges.has(program) and charges[program] <= 0:
		return false
	return PROGRAMS[program]["cost"] <= cycles


func _damage_ice(amount: int, core_only := false) -> void:
	if exposed():
		amount = int(amount * 1.5)
	if not core_only and shell > 0:
		var absorbed := mini(shell, amount)
		shell -= absorbed
		amount -= absorbed
		event.emit("shell_hit", {"amount": absorbed})
		if shell == 0:
			event.emit("shell_break", {})
	if amount > 0:
		core = maxi(core - amount, 0)
		event.emit("core_hit", {"amount": amount})
	if core == 0:
		over = true
		won = true
		event.emit("ice_down", {})


func run(program: String) -> void:
	if not can_run(program):
		return
	cycles -= PROGRAMS[program]["cost"]
	if charges.has(program):
		charges[program] -= 1
	event.emit("program", {"name": program})
	match program:
		"PROBE":
			revealed = true
			exposed_turns = 2
			event.emit("exposed", {})
		"DRILL":
			_damage_ice(5)
		"SPIKE":
			if shell > 0:
				_damage_ice(1)
			else:
				_damage_ice(3, true)
		"MIRROR":
			ward += 5
		"PATCH":
			integrity = mini(integrity + 6, max_integrity)
		"GHOST":
			trace = maxi(trace - 20, 0)
	changed.emit()


## The ICE acts, trace rises, and a new player turn begins.
func end_turn() -> void:
	if over:
		return
	var act := intent()
	event.emit("ice_act", act)
	if act.has("damage"):
		var dmg: int = act["damage"]
		var blocked := mini(ward, dmg)
		dmg -= blocked
		integrity = maxi(integrity - dmg, 0)
		event.emit("player_hit", {"amount": dmg, "blocked": blocked})
	if act.has("shell"):
		shell = mini(shell + act["shell"], max_shell + 4)
		max_shell = maxi(max_shell, shell)
	locked = ""
	if act["kind"] == "LOCK":
		var options := PROGRAMS.keys().filter(func(p): return p != "PROBE")
		locked = options[_rng.randi() % options.size()]
		event.emit("locked", {"name": locked})
	intent_index += 1
	if integrity == 0:
		over = true
		event.emit("flatline", {})
		changed.emit()
		return
	trace = mini(trace + TRACE_PER_ROUND, 100)
	if trace >= 100:
		over = true
		event.emit("traced", {})
		changed.emit()
		return
	if trace >= 70:
		event.emit("trace_warn", {})
	exposed_turns = maxi(exposed_turns - 1, 0)
	ward = 0
	cycles = MAX_CYCLES
	round_number += 1
	changed.emit()
