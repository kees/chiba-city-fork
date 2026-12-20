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

	quit(1 if failures > 0 else 0)
