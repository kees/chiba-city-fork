# SPDX-License-Identifier: Apache-2.0
## Headless combat checks: scripted runs against each ICE, with expected
## outcomes. Run with `make test`.
extends SceneTree

var failures := 0


func play(target: String, script: String, owned := {}, load_ids := []) -> Combat:
	var c := Combat.new(target, {"cycles": 3, "integrity": 20}, owned, load_ids)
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


func _initialize() -> void:
	# The housing registry with the starting deck: the tutorial fight is
	# tuned to be won on round 6 with little integrity left.
	var housing := "PROBE,DRILL,END,DRILL,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END," \
		+ "SPIKE,SPIKE,SPIKE,END,SPIKE,SPIKE"
	var c := play("housing_registry", housing)
	expect("housing, starting deck", c, true, 6)
	if c.integrity != 2:
		print("FAIL housing integrity changed: %d (was 2)" % c.integrity)
		failures += 1

	# Doing nothing loses to the trace or the damage.
	expect("housing, idle", play("housing_registry", "END,".repeat(12)), false)
	expect("bank, idle", play("bank_ledger", "END,".repeat(12)), false)

	# The bank with the starting deck: winnable, using GHOST well.
	var bank := "PROBE,SPIKE,SPIKE,END,DRILL,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,GHOST,END," \
		+ "SPIKE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE"
	expect("bank, starting deck", play("bank_ledger", bank), true)

	# The same plan without GHOST should be traced.
	var bank_no_ghost := bank.replace("GHOST,", "SPIKE,")
	expect("bank, no GHOST", play("bank_ledger", bank_no_ghost), false)

	# Pulling: the scripted housing win ends unexposed, so nothing is
	# pulled; probing on the last turn pulls EVICT.
	if c.pulled != "":
		print("FAIL housing pulled %s without being exposed" % c.pulled)
		failures += 1
	var housing_probe := housing.replace("END,SPIKE,SPIKE,SPIKE,END,SPIKE,SPIKE",
		"END,SPIKE,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE")
	c = play("housing_registry", housing_probe)
	expect("housing, probe at the end", c, true)
	if c.pulled != "EVICT":
		print("FAIL housing should pull EVICT, pulled '%s'" % c.pulled)
		failures += 1
	# Owning the program already means nothing new is pulled.
	c = play("housing_registry", housing_probe, {"PROBE": 1, "DRILL": 1, "SPIKE": 1,
		"MIRROR": 1, "PATCH": 1, "GHOST": 1, "EVICT": 1},
		["PROBE", "DRILL", "SPIKE", "MIRROR", "PATCH", "GHOST"])
	if c.pulled != "":
		print("FAIL pulled %s although it is owned" % c.pulled)
		failures += 1

	# FREEZE makes the ICE skip its next action: no trace from VERIFY.
	c = play("bank_ledger", "FREEZE,END", {"FREEZE": 1, "PROBE": 1})
	if c.trace != 12 or c.integrity != 20 or c.intent_index != 1:
		print("FAIL FREEZE: trace %d, integrity %d, intent %d" % [c.trace, c.integrity,
			c.intent_index])
		failures += 1
	else:
		print("ok   FREEZE skips VERIFY: trace %d" % c.trace)

	# SUNNY tier 1: DEFLECT (round 2's intent) eats the next program, so a
	# good plan opens round 3 with a cheap one.
	var sunny := "PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE,END,PROBE,DRILL"
	c = play("sunny_support", sunny)
	expect("sunny, sacrifice to the deflect", c, true)
	c = play("sunny_support", "SPIKE,END,SPIKE,END,DRILL")
	if c.core != 22 - 0 or c.shell != 6 - 1 - 1:
		# Round 1: SPIKE hits shell (1). GREET heals nothing (full core).
		# Round 2: SPIKE hits shell (1). DEFLECT arms. Round 3: DRILL deflected.
		print("FAIL deflect: shell %d, core %d" % [c.shell, c.core])
		failures += 1
	else:
		print("ok   DEFLECT ate DRILL: shell %d, core %d" % [c.shell, c.core])
	# REDIRECT sends ESCALATE's 6 damage into the core.
	c = Combat.new("sunny_support", {"cycles": 3, "integrity": 20}, {"REDIRECT": 1})
	c.intent_index = 3          # ESCALATE comes next
	c.run("REDIRECT")
	c.end_turn()
	if c.core != 22 - 6 or c.integrity != 20:
		print("FAIL REDIRECT: core %d, integrity %d" % [c.core, c.integrity])
		failures += 1
	else:
		print("ok   REDIRECT reflects ESCALATE: core %d" % c.core)

	# Mizuchi's APPRAISER: DEPRECIATE ignores ward.
	c = Combat.new("mizuchi_ledger", {"cycles": 3, "integrity": 20}, {"MIRROR": 1})
	c.intent_index = 2          # DEPRECIATE comes next
	c.run("MIRROR")
	c.end_turn()
	if c.integrity != 15:
		print("FAIL DEPRECIATE should pierce ward: integrity %d" % c.integrity)
		failures += 1
	else:
		print("ok   DEPRECIATE ignores ward")
	# A sensible run with an upgraded DRILL, the kind of deck a player has
	# by Act 2, wins.
	var act2 := {"PROBE": 1, "DRILL": 2, "SPIKE": 1, "MIRROR": 1, "PATCH": 1, "GHOST": 1}
	var ledger := "PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,PROBE,DRILL,END,MIRROR,PATCH,END," \
		+ "PROBE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE"
	expect("ledger, Act 2 deck", play("mizuchi_ledger", ledger, act2), true)

	# The EXAMINER: answering a quiz damages it; ignoring one adds trace.
	c = Combat.new("licensing_bureau", {"cycles": 3, "integrity": 20},
		{"PROBE": 1, "SPIKE": 1})
	c.run("PROBE")
	c.end_turn()
	var answered := c.core == 34 - 6         # 4, exposed by PROBE: +50%
	c.end_turn()                # MIRROR quiz, unanswered
	if not answered or c.trace != 10 + 15 + 10:
		print("FAIL quiz: core %d, trace %d" % [c.core, c.trace])
		failures += 1
	else:
		print("ok   EXAMINER quizzes: answered -4 core, missed +15 trace")
	# OVERCLOCK grants a cycle.
	c = Combat.new("licensing_bureau", {"cycles": 3, "integrity": 20}, {"OVERCLOCK": 1})
	c.run("OVERCLOCK")
	if c.cycles != 4:
		print("FAIL OVERCLOCK: cycles %d" % c.cycles)
		failures += 1
	else:
		print("ok   OVERCLOCK: 4 cycles")
	# A run that answers every quiz wins with an Act 2 deck.
	var exam := "PROBE,DRILL,END,MIRROR,SPIKE,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END," \
		+ "PROBE,SPIKE,SPIKE,END,MIRROR,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE"
	expect("examiner, Act 2 deck", play("licensing_bureau", exam, act2), true)

	quit(1 if failures > 0 else 0)
