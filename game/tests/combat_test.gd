# SPDX-License-Identifier: Apache-2.0
## Headless combat checks: each ICE's rule, with expectations read from
## ice.json where they are numbers, then whole fights played by the
## policies in tests/difficulty.gd with the deck of each target's era.
## Run with `make test`; `make difficulty` measures the fights in depth.
extends SceneTree

const Difficulty := preload("res://tests/difficulty.gd")
const DECK := {"cycles": 3, "integrity": 20}
var failures := 0


func play(target: String, script: String, owned := {}, load_ids := []) -> Combat:
	var c := Combat.new(target, DECK, owned, load_ids)
	for step in script.split(",", false):
		if c.over:
			break
		if step == "END":
			c.end_turn()
		elif not c.can_run(step):
			print("  (cannot run %s on round %d)" % [step, c.round_number])
		else:
			c.run(step)
	return c


func expect(label: String, c: Combat, won: bool, rounds := -1) -> void:
	var ok := c.over and c.won == won and (rounds < 0 or c.round_number == rounds)
	print("%s %s: %s round %d, integrity %d, trace %d, core %d" % [
		"ok  " if ok else "FAIL", label, "won" if c.won else ("lost" if c.over else "unfinished"),
		c.round_number, c.integrity, c.trace, c.core])
	if not ok:
		failures += 1


func check(label: String, ok: bool, detail := "") -> void:
	print("%s %s%s" % ["ok  " if ok else "FAIL", label, "" if ok else ": " + detail])
	if not ok:
		failures += 1


## The intent of target's pattern with this kind (the first one).
func intent(target: String, kind: String) -> Dictionary:
	for it in Combat.ice_specs()[target]["pattern"]:
		if it["kind"] == kind:
			return it
	return {}


func intent_index(target: String, kind: String) -> int:
	var pattern: Array = Combat.ice_specs()[target]["pattern"]
	for i in pattern.size():
		if pattern[i]["kind"] == kind:
			return i
	return -1


func _initialize() -> void:
	rules()
	fights()
	quit(1 if failures > 0 else 0)


func rules() -> void:
	# The housing registry with the starting deck: the tutorial fight is a
	# gentle win in about five rounds.
	var housing := "PROBE,DRILL,END,DRILL,SPIKE,END,PROBE,DRILL,END,MIRROR,DRILL,END,PATCH,SPIKE"
	var c := play("housing_registry", housing)
	expect("housing, starting deck", c, true, 5)
	check("housing tutorial leaves integrity to spare", c.integrity >= 10, str(c.integrity))
	# The tutorial's lock hint shows on round 3, so LOCK acts second.
	c = play("housing_registry", "END,END")
	check("housing LOCK holds a program on round 3", c.round_number == 3 and c.locked != "",
		"round %d, locked '%s'" % [c.round_number, c.locked])

	# Doing nothing loses to the trace or the damage.
	expect("housing, idle", play("housing_registry", "END,".repeat(20)), false)
	expect("bank, idle", play("bank_ledger", "END,".repeat(20)), false)

	# Pulling: the scripted housing win ends unexposed, so nothing is
	# pulled; probing on the last turn pulls EVICT.
	c = play("housing_registry", housing)
	check("housing pulls nothing unexposed", c.pulled == "", c.pulled)
	var housing_probe := housing.replace("PATCH,SPIKE", "PROBE,SPIKE")
	c = play("housing_registry", housing_probe)
	expect("housing, probe at the end", c, true)
	check("housing pulls EVICT", c.pulled == "EVICT", c.pulled)
	# Owning the program already means nothing new is pulled.
	c = play("housing_registry", housing_probe, {"PROBE": 1, "DRILL": 1, "SPIKE": 1,
		"MIRROR": 1, "PATCH": 1, "GHOST": 1, "EVICT": 1},
		["PROBE", "DRILL", "SPIKE", "MIRROR", "PATCH", "GHOST"])
	check("nothing pulled when owned", c.pulled == "", c.pulled)

	# The bank's trace: FREEZE makes the ICE skip VERIFY, so only the
	# round's trace is added.
	c = play("bank_ledger", "FREEZE,END", {"FREEZE": 1, "PROBE": 1})
	check("FREEZE skips VERIFY", c.trace == c.trace_per_round and c.integrity == 20
		and c.intent_index == 1, "trace %d, integrity %d, intent %d" % [c.trace, c.integrity,
		c.intent_index])

	# SUNNY tier 1: DEFLECT (round 2's intent) eats the next program.
	c = play("sunny_support", "SPIKE,END,SPIKE,END,DRILL")
	# Round 1: SPIKE hits shell (1). GREET heals nothing (full core).
	# Round 2: SPIKE hits shell (1). DEFLECT arms. Round 3: DRILL deflected.
	check("DEFLECT eats DRILL", c.core == c.max_core and c.shell == c.max_shell - 2,
		"shell %d, core %d" % [c.shell, c.core])
	# REDIRECT sends ESCALATE's damage into the core.
	c = Combat.new("sunny_support", DECK, {"REDIRECT": 1})
	c.intent_index = intent_index("sunny_support", "ESCALATE")
	c.run("REDIRECT")
	c.end_turn()
	check("REDIRECT reflects ESCALATE",
		c.core == c.max_core - int(intent("sunny_support", "ESCALATE")["damage"])
		and c.integrity == 20, "core %d, integrity %d" % [c.core, c.integrity])

	# Mizuchi's APPRAISER: DEPRECIATE ignores ward.
	c = Combat.new("mizuchi_ledger", DECK, {"MIRROR": 1})
	c.intent_index = intent_index("mizuchi_ledger", "DEPRECIATE")
	c.run("MIRROR")
	c.end_turn()
	check("DEPRECIATE ignores ward",
		c.integrity == 20 - int(intent("mizuchi_ledger", "DEPRECIATE")["damage"]),
		str(c.integrity))

	# The EXAMINER: answering a quiz damages it; ignoring one adds trace.
	c = Combat.new("licensing_bureau", DECK, {"PROBE": 1, "SPIKE": 1})
	var quiz := intent("licensing_bureau", "QUIZ")
	c.run("PROBE")
	c.end_turn()
	var answered := c.core == c.max_core - int(int(quiz["pass"]) * Combat.EXPOSED_FACTOR)
	c.end_turn()                # MIRROR quiz, unanswered
	check("EXAMINER quizzes: answered hurts it, missed adds trace",
		answered and c.trace == 2 * c.trace_per_round + int(quiz["trace"]),
		"core %d, trace %d" % [c.core, c.trace])
	# OVERCLOCK grants a cycle.
	c = Combat.new("licensing_bureau", DECK, {"OVERCLOCK": 1})
	c.run("OVERCLOCK")
	check("OVERCLOCK: 4 cycles", c.cycles == 4, str(c.cycles))

	# The customs INSPECTOR's STAMP locks a program for two turns, and
	# CLEARANCE lifts it.
	c = Combat.new("customs_ledger", DECK, {"SPIKE": 1, "CLEARANCE": 1})
	c.end_turn()                # STAMP
	var stamped := c.locked
	c.end_turn()                # INSPECT: still locked
	var still := c.locked == stamped and stamped != ""
	c.run("CLEARANCE")
	check("STAMP locks two turns; CLEARANCE lifts it", still and c.locked == "" and c.ward == 3,
		"stamped %s, still %s, now '%s', ward %d" % [stamped, still, c.locked, c.ward])

	# LAUNDRY's LAYER heals; SKIM pays 100 yen per point of core damage.
	c = Combat.new("laundry_node", DECK, {"SKIM": 1})
	c.shell = 0
	c.run("SKIM")
	check("SKIM: 3 core damage, 300 yen", c.core == c.max_core - 3 and c.skimmed == 300,
		"core %d, skimmed %d" % [c.core, c.skimmed])
	c = Combat.new("laundry_node", DECK, {"SPIKE": 1})
	c.shell = 0
	c.intent_index = intent_index("laundry_node", "LAYER")
	c.run("SPIKE")
	c.end_turn()
	check("LAYER restores core", c.core == c.max_core, str(c.core))

	# The REPOSSESSOR's SEIZE takes the costliest loaded program for the
	# rest of the run; RECLAIM brings it back and adds two cycles.
	c = Combat.new("claims_ledger", DECK, {"PROBE": 1, "DRILL": 1, "SPIKE": 1, "RECLAIM": 1})
	c.intent_index = intent_index("claims_ledger", "SEIZE")
	c.end_turn()                # SEIZE
	var took: String = c.seized[0] if not c.seized.is_empty() else ""
	var gone := not c.can_run("DRILL")
	c.run("RECLAIM")
	check("SEIZE takes DRILL; RECLAIM returns it with 2 cycles",
		took == "DRILL" and gone and "DRILL" in c.loadout and c.cycles == 4,
		"took %s, gone %s, loadout %s, cycles %d" % [took, gone, c.loadout, c.cycles])

	# TRIAGE heals itself; WORM keeps eating the core under it.
	c = Combat.new("clinic_network", DECK, {"WORM": 1, "SPIKE": 1})
	c.run("WORM")
	c.end_turn()                # TRIAGE (core full), then the worm bites
	check("WORM bites the core each turn", c.core == c.max_core - 2 and c.worm_turns == 2,
		"core %d, worm %d" % [c.core, c.worm_turns])

	# ESCALATION's MIMIC copies the last program of the turn: end on
	# DRILL and take its damage; end on MIRROR and it gains shell instead.
	c = Combat.new("sunny_escalation", DECK, {"DRILL": 1, "MIRROR": 1, "SPIKE": 1})
	c.intent_index = intent_index("sunny_escalation", "MIMIC")
	c.run("DRILL")
	c.end_turn()
	var hit := c.integrity == 20 - 5
	c = Combat.new("sunny_escalation", DECK, {"DRILL": 1, "MIRROR": 1, "SPIKE": 1})
	c.intent_index = intent_index("sunny_escalation", "MIMIC")
	c.run("DRILL")
	c.run("MIRROR")
	c.end_turn()
	check("MIMIC copies DRILL as damage and MIRROR as shell",
		hit and c.integrity == 20 and c.shell == c.max_shell,
		"hit %s, integrity %d, shell %d" % [hit, c.integrity, c.shell])
	# ECHO repeats the previous program for free.
	c = Combat.new("sunny_escalation", DECK, {"SPIKE": 1, "ECHO": 1})
	c.run("SPIKE")
	c.run("ECHO")
	check("ECHO repeats SPIKE for free", c.cycles == 2 and c.shell == c.max_shell - 2,
		"cycles %d, shell %d" % [c.cycles, c.shell])
	# A lasting effect marks its program active; a one-shot never is.
	c = Combat.new("sunny_escalation", DECK, {"MIRROR": 1, "SPIKE": 1})
	var before: bool = c.active("MIRROR")
	c.run("MIRROR")
	c.run("SPIKE")
	check("MIRROR is active while its ward holds; SPIKE never is",
		not before and c.active("MIRROR") and not c.active("SPIKE"),
		"before %s, MIRROR %s, SPIKE %s" % [before, c.active("MIRROR"), c.active("SPIKE")])
	# ECHO repeats a spent one-charge program, and spends none of its charges.
	c = Combat.new("sunny_escalation", DECK, {"EVICT": 1, "ECHO": 1})
	var whole: int = c.shell + c.core
	c.run("EVICT")
	c.run("ECHO")
	check("ECHO repeats a spent EVICT",
		c.shell + c.core == whole - 24 and c.charges["EVICT"] == 0 and c.cycles == 0,
		"shell+core %d of %d, EVICT charges %d, cycles %d"
			% [c.shell + c.core, whole, c.charges["EVICT"], c.cycles])

	# RETENTION never damages; HOLD keeps the player in, UNSUBSCRIBE lets go.
	c = Combat.new("sunny_retention", DECK, {"UNSUBSCRIBE": 1})
	var harmless: bool = Combat.ice_specs()["sunny_retention"]["pattern"].all(
		func(it): return not it.has("damage"))
	c.end_turn()                # HOLD
	var held := c.retained
	c.run("UNSUBSCRIBE")
	check("HOLD blocks jacking out; UNSUBSCRIBE releases it",
		harmless and held and not c.retained and c.integrity == 20,
		"harmless %s, held %s, retained %s" % [harmless, held, c.retained])

	# LEGAL's TERMS lock a program for three turns; LOOPHOLE lifts it. TERMS
	# and ARBITRATE also deflect the next program, so a cheap one goes first,
	# as a four-cycle deck can afford.
	c = Combat.new("sunny_legal", DECK, {"SPIKE": 1, "MIRROR": 1, "LOOPHOLE": 1})
	c.end_turn()                # TERMS
	var termed := c.locked
	c.end_turn()
	c.end_turn()                # ARBITRATE
	var held3 := c.locked == termed and termed != ""
	var deflects := c.deflect_next
	c.run("SPIKE")              # deflected
	c.run("LOOPHOLE")
	check("TERMS lock three turns, the next program is deflected, and LOOPHOLE lifts them",
		held3 and deflects and c.locked == "",
		"termed %s, held %s, deflects %s, now '%s'" % [termed, held3, deflects, c.locked])

	# The copy: READ makes its next hit +50%; COUNTER locks the habit for
	# two player turns.
	c = Combat.new("copy_duel", DECK, {"PROBE": 1, "DRILL": 1, "SPIKE": 1, "MIRROR": 1})
	c.habit = "SPIKE"
	c.end_turn()                # READ
	c.end_turn()                # DRILL, read
	var read_ok := c.integrity == 20 - int(int(intent("copy_duel", "DRILL")["damage"])
		* Combat.EXPOSED_FACTOR)
	c.end_turn()                # COUNTER: SPIKE locked
	var locked1 := c.locked == "SPIKE"
	c.end_turn()                # MIRROR: still locked
	var locked2 := c.locked == "SPIKE"
	c.end_turn()                # READ: lock expired
	check("copy READs and COUNTERs the habit for two turns",
		read_ok and locked1 and locked2 and c.locked != "SPIKE",
		"read %s, locked %s/%s, then '%s'" % [read_ok, locked1, locked2, c.locked])

	# The civil REGISTRAR's REVOKE pierces ward and takes a program.
	c = Combat.new("civil_registry", DECK, {"DRILL": 1, "SPIKE": 1, "MIRROR": 1})
	c.intent_index = intent_index("civil_registry", "REVOKE")
	c.run("MIRROR")
	c.end_turn()
	check("REVOKE pierces ward and seizes DRILL",
		c.integrity == 20 - int(intent("civil_registry", "REVOKE")["damage"])
		and c.seized == ["DRILL"], "integrity %d, seized %s" % [c.integrity, c.seized])

	# The finale: CUSTOMER FUTURES seizes.
	c = Combat.new("kcf_core", DECK, {"DRILL": 1, "SPIKE": 1})
	c.intent_index = intent_index("kcf_core", "PENDING")
	c.end_turn()
	check("PENDING seizes DRILL", c.seized == ["DRILL"], str(c.seized))


## Whole fights (tests/eras.json): competent play with each era's typical
## purchases wins; the starting deck wins the opening and the repeatable
## job and loses everything after; autopilot loses the late fights.
## make difficulty proves the starting deck's losses with a beam search;
## here the competent policy stands in for it.
func fights() -> void:
	var d := Difficulty.new()
	for era in d.eras:
		for target in era["targets"]:
			var r: Dictionary = d.measure_buys(target, era["typical"], "greedy")
			check("%s, %s purchases, competent: won round %d, integrity %d, trace %d" % [
				target, era["id"], r["rounds"], r["integrity"], r["trace"]], r["won"],
				r.get("why", ""))
			var s: Dictionary = d.measure_buys(target, [], "greedy")
			if target in d.starter_wins:
				check("%s, starting deck, competent: won round %d, integrity %d" % [target,
					s["rounds"], s["integrity"]], s["won"], s.get("why", ""))
			else:
				check("%s, starting deck, competent: loses (%s)" % [target, s.get("why", "")],
					not s["won"], "won round %d" % s["rounds"])
	# The RAIJU PROTO-1, on offer once the director has called (the claim
	# settled, act2_mid at the earliest): its leak never turns a won fight
	# into a loss, and alone it is no substitute for an era's purchases.
	var late := false
	for era in d.eras:
		late = late or era["id"] == "act2_mid"
		if not late:
			continue
		for target in era["targets"]:
			var r: Dictionary = d.measure_buys(target, era["typical"] + ["raiju"], "greedy")
			check("%s, %s purchases and the RAIJU: won round %d, trace %d" % [target,
				era["id"], r["rounds"], r["trace"]], r["won"], r.get("why", ""))
			var alone: Dictionary = d.measure_buys(target, ["raiju"], "greedy")
			check("%s, the RAIJU alone: loses (%s)" % [target, alone.get("why", "")],
				not alone["won"], "won round %d" % alone["rounds"])
	# The fights that need a fourth cycle (eras.json fourth_cycle) are won
	# with either route to it, the cycle splitter in the RAIJU's place, and
	# lost by competent play with neither (make difficulty proves the loss
	# with a beam search, from the previous era's purchases).
	var routes: Array = d.fourth_cycle.get("routes", [])
	for target in d.fourth_cycle.get("targets", []):
		var typical: Array = d.era_of(target)["typical"]
		var three: Array = typical.filter(func(id): return not id in routes)
		var split: Dictionary = d.measure_buys(target, three + [routes[1]], "greedy")
		check("%s, %s for the RAIJU, competent: won round %d, trace %d" % [target, routes[1],
			split["rounds"], split["trace"]], split["won"], split.get("why", ""))
		var none: Dictionary = d.measure_buys(target, three, "greedy")
		check("%s, three cycles, competent: loses (%s)" % [target, none.get("why", "")],
			not none["won"], "won round %d" % none["rounds"])
	# Autopilot (never PROBE, never MIRROR) loses the late fights.
	for target in ["mizuchi_ledger", "copy_duel", "finale"]:
		var r: Dictionary = d.measure_buys(target, d.era_of(target)["typical"], "sloppy")
		check("%s, autopilot loses (%s)" % [target, r.get("why", "")], not r["won"],
			"won round %d" % r["rounds"])
	# Purchases are priced and chained as the shops sell them.
	check("DRILL III needs DRILL II", d.cost(["DRILL:3"]) == d.cost(["DRILL:2", "DRILL:3"])
		and d.closure(["DRILL:3"]) == ["DRILL:2", "DRILL:3"], str(d.closure(["DRILL:3"])))
	var buffed: Dictionary = d.deck_from(["neural_buffer", "SPIKE:2"])
	check("deck parts and upgrades build the deck", buffed["deck"]["integrity"] == 24
		and buffed["owned"]["SPIKE"] == 2, str(buffed))
	var raiju: Dictionary = d.deck_from(["raiju", "memory_1"])["deck"]
	check("the RAIJU: +2 memory over the parts, +1 cycle, leaks 5 trace a round",
		raiju["memory"] == 12 and raiju["cycles"] == 4 and raiju["leak"] == 5, str(raiju))
	var tight := Combat.new("bank_ledger", {}, {"SPIKE": 1})
	var leaky := Combat.new("bank_ledger", raiju, {"SPIKE": 1})
	leaky.end_turn()
	check("a leaky deck adds its leak to every round's trace",
		leaky.trace_per_round == tight.trace_per_round + 5 and leaky.trace >= 15,
		"%d a round, trace %d" % [leaky.trace_per_round, leaky.trace])
