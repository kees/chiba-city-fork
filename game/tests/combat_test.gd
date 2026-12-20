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

	# The customs INSPECTOR's STAMP locks a program for two turns, and
	# CLEARANCE lifts it.
	c = Combat.new("customs_ledger", {"cycles": 3, "integrity": 20},
		{"SPIKE": 1, "CLEARANCE": 1})
	c.end_turn()                # STAMP
	var stamped := c.locked
	c.end_turn()                # INSPECT: still locked
	var still := c.locked == stamped and stamped != ""
	c.run("CLEARANCE")
	if not still or c.locked != "" or c.ward != 3:
		print("FAIL STAMP/CLEARANCE: stamped %s, still %s, now '%s', ward %d" % [
			stamped, still, c.locked, c.ward])
		failures += 1
	else:
		print("ok   STAMP locks two turns; CLEARANCE lifts it")
	var customs := "PROBE,DRILL,END,DRILL,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END," \
		+ "PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE"
	expect("customs, Act 2 deck", play("customs_ledger", customs, act2), true)

	# LAUNDRY's LAYER heals; SKIM pays 100 yen per point of core damage.
	c = Combat.new("laundry_node", {"cycles": 3, "integrity": 20}, {"SKIM": 1})
	c.shell = 0
	c.run("SKIM")
	if c.core != 26 - 3 or c.skimmed != 300:
		print("FAIL SKIM: core %d, skimmed %d" % [c.core, c.skimmed])
		failures += 1
	else:
		print("ok   SKIM: 3 core damage, 300 yen")
	var laundry := "PROBE,DRILL,END,DRILL,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END," \
		+ "PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE"
	expect("laundry, Act 2 deck", play("laundry_node", laundry, act2), true)

	# The REPOSSESSOR's SEIZE takes the costliest loaded program for the
	# rest of the run; RECLAIM brings it back and adds two cycles.
	c = Combat.new("claims_ledger", {"cycles": 3, "integrity": 20},
		{"PROBE": 1, "DRILL": 1, "SPIKE": 1, "RECLAIM": 1})
	c.end_turn()                # NOTICE
	c.end_turn()                # SEIZE
	var took: String = c.seized[0] if not c.seized.is_empty() else ""
	var gone := not c.can_run("DRILL")
	c.run("RECLAIM")
	if took != "DRILL" or not gone or not "DRILL" in c.loadout or c.cycles != 4:
		print("FAIL SEIZE/RECLAIM: took %s, gone %s, loadout %s, cycles %d" % [
			took, gone, c.loadout, c.cycles])
		failures += 1
	else:
		print("ok   SEIZE takes DRILL; RECLAIM returns it with 2 cycles")
	var claims := "PROBE,DRILL,END,DRILL,SPIKE,END,PROBE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE,END," \
		+ "PROBE,SPIKE,SPIKE,END,PATCH,SPIKE,END,PROBE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE,END," \
		+ "PROBE,SPIKE,SPIKE"
	expect("claims, Act 2 deck", play("claims_ledger", claims, act2), true)

	# ESCALATION's MIMIC copies the last program of the turn: end on
	# DRILL and take 5; end on MIRROR and it gains shell instead.
	c = Combat.new("sunny_escalation", {"cycles": 3, "integrity": 20},
		{"DRILL": 1, "MIRROR": 1, "ECHO": 1, "SPIKE": 1})
	c.intent_index = 1          # MIMIC comes next
	c.run("DRILL")
	c.end_turn()
	var hit := c.integrity == 15
	c = Combat.new("sunny_escalation", {"cycles": 3, "integrity": 20},
		{"DRILL": 1, "MIRROR": 1, "SPIKE": 1})
	c.intent_index = 1
	c.run("DRILL")
	c.run("MIRROR")
	c.end_turn()
	if not hit or c.integrity != 20 or c.shell != 8 - 5 + 5:
		print("FAIL MIMIC: hit %s, integrity %d, shell %d" % [hit, c.integrity, c.shell])
		failures += 1
	else:
		print("ok   MIMIC copies DRILL as damage and MIRROR as shell")
	# ECHO repeats the previous program for free.
	c = Combat.new("sunny_escalation", {"cycles": 3, "integrity": 20}, {"SPIKE": 1, "ECHO": 1})
	c.run("SPIKE")
	c.run("ECHO")
	if c.cycles != 2 or c.shell != 8 - 2:
		print("FAIL ECHO: cycles %d, shell %d" % [c.cycles, c.shell])
		failures += 1
	else:
		print("ok   ECHO repeats SPIKE for free")

	# The copy: READ makes its next hit +50%; COUNTER locks the habit for
	# two player turns.
	c = Combat.new("copy_duel", {"cycles": 3, "integrity": 20}, act2)
	c.habit = "SPIKE"
	c.end_turn()                # READ
	c.end_turn()                # DRILL 6, read: 9
	var read_ok := c.integrity == 11
	c.end_turn()                # COUNTER: 2 damage, SPIKE locked
	var locked1 := c.locked == "SPIKE"
	c.end_turn()                # MIRROR: still locked
	var locked2 := c.locked == "SPIKE"
	c.end_turn()                # READ: lock expired
	if not read_ok or not locked1 or not locked2 or c.locked == "SPIKE":
		print("FAIL copy: read %s, locked %s/%s, then '%s'" % [read_ok, locked1, locked2, c.locked])
		failures += 1
	else:
		print("ok   copy READs and COUNTERs the habit for two turns")
	# Growth beats the past: an upgraded deck that spreads its attacks wins.
	var duel := "PROBE,DRILL,END,DRILL,MIRROR,END,PROBE,DRILL,END,MIRROR,SPIKE,SPIKE,END," \
		+ "PROBE,DRILL,END,DRILL,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE"
	var duelist := {"PROBE": 1, "DRILL": 3, "SPIKE": 2, "MIRROR": 2, "PATCH": 2, "GHOST": 1}
	c = Combat.new("copy_duel", {"cycles": 3, "integrity": 20}, duelist)
	c.habit = "SPIKE"
	for step in duel.split(",", false):
		if c.over:
			break
		if step == "END":
			c.end_turn()
		elif c.can_run(step):
			c.run(step)
	expect("copy duel, grown deck", c, true)

	# RETENTION never damages; HOLD keeps the player in, UNSUBSCRIBE lets go.
	c = Combat.new("sunny_retention", {"cycles": 3, "integrity": 20}, {"UNSUBSCRIBE": 1})
	c.end_turn()                # HOLD
	var held := c.retained
	c.run("UNSUBSCRIBE")
	if not held or c.retained or c.integrity != 20:
		print("FAIL RETENTION: held %s, retained %s" % [held, c.retained])
		failures += 1
	else:
		print("ok   HOLD blocks jacking out; UNSUBSCRIBE releases it")
	var retention := "PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,GHOST,END," \
		+ "PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE"
	expect("retention, Act 2 deck", play("sunny_retention", retention, act2), true)

	# TRIAGE heals itself every other round; WORM outlasts it.
	var clinic := "PROBE,DRILL,END,WORM,SPIKE,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END," \
		+ "PROBE,WORM,SPIKE,END,SPIKE,SPIKE,SPIKE,END,PROBE,SPIKE,SPIKE,END,SPIKE,SPIKE,SPIKE"
	var with_worm := act2.duplicate()
	with_worm["WORM"] = 1
	expect("clinic, WORM deck", play("clinic_network", clinic, with_worm), true)

	# The finale chain: integrity carries from one run into the next, and
	# a copy given the player's name makes SUNNY's trace stand still.
	var finale := {"PROBE": 1, "DRILL": 3, "SPIKE": 3, "MIRROR": 2, "PATCH": 2, "GHOST": 2,
		"WORM": 1}
	var fin_script := "PROBE,DRILL,END,WORM,SPIKE,SPIKE,END,PROBE,DRILL,END,MIRROR,SPIKE,SPIKE,END," \
		+ "PROBE,DRILL,END,PATCH,SPIKE,END,PROBE,SPIKE,SPIKE,SPIKE,END,DRILL,SPIKE,END," \
		+ "PROBE,DRILL,END,SPIKE,SPIKE,SPIKE,END,PROBE,DRILL,END,SPIKE,SPIKE,SPIKE"
	var hp := 24
	for target in ["kcf_sandbox", "kcf_core", "sunny_core"]:
		c = Combat.new(target, {"cycles": 4, "integrity": 24, "start_integrity": hp}, finale)
		for step in fin_script.split(",", false):
			if c.over:
				break
			if step == "END":
				c.end_turn()
			elif c.can_run(step):
				c.run(step)
		expect("finale %s, carried %d integrity" % [target, hp], c, true)
		hp = c.integrity
	c = Combat.new("sunny_core", {"cycles": 3, "integrity": 20, "no_trace": true}, {})
	c.end_turn()
	c.end_turn()
	c.end_turn()                # GREET, DEFLECT, ESCALATE: no trace from rounds
	if c.trace != 0:
		print("FAIL no_trace: trace %d" % c.trace)
		failures += 1
	else:
		print("ok   nobody can't be traced: trace stays 0")

	quit(1 if failures > 0 else 0)
