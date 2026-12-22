#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Measure every ICE fight against the decks of its era (make difficulty).

Runs game/tests/difficulty_test.gd once per target, in parallel, then
merges the results into game/tests/difficulty.json, which
tools/simulate.py reads: per fight, whether the starting deck wins and the
cheapest purchase sets the beam search proved winning. Eras, budgets, and
typical purchases are in game/tests/eras.json; design/combat.md
("Difficulty by progression") explains them.

    tools/difficulty.py [--only=TARGET,...]

Fails (exit 1) if the starting deck wins a fight it must lose (every fight
but the opening and the repeatable job), loses one it must win, or if no
purchase set within the era's budget wins a required fight.
"""

import concurrent.futures as cf
import hashlib
import json
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
OUT = ROOT / "build" / "difficulty"
GODOT = os.environ.get("GODOT", "godot")
TIMEOUT = 5400          # seconds per target
# The files whose contents decide the results; simulate.py refuses results
# measured on other versions of them.
INPUTS = ["data/ice.json", "data/programs.json", "data/shops.json", "scripts/combat.gd",
          "tests/difficulty.gd", "tests/difficulty_test.gd", "tests/eras.json"]


def md5(rel):
    return hashlib.md5((GAME / rel).read_bytes()).hexdigest()


def measure(target):
    report = OUT / f"{target}.json"
    if report.exists():
        report.unlink()
    with open(OUT / f"{target}.log", "w", encoding="utf-8") as log:
        # A script error leaves headless Godot idling instead of exiting.
        try:
            subprocess.run([GODOT, "--headless", "--path", str(GAME), "--script",
                            "res://tests/difficulty_test.gd", "--", f"--only={target}",
                            f"--report={report}"], stdout=log, stderr=subprocess.STDOUT,
                           timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            pass
    if not report.exists():
        sys.exit(f"difficulty: {target} wrote no report; see {OUT / (target + '.log')}")
    return json.loads(report.read_text(encoding="utf-8"))[target]


def cell(r):
    if not r:
        return "-"
    if r["won"]:
        return f"r{r['rounds']} i{r['integrity']} t{r['trace']}"
    return f"lost r{r['rounds']} ({r['why']})"


def main():
    eras = json.loads((GAME / "tests" / "eras.json").read_text(encoding="utf-8"))
    targets = [t for era in eras["eras"] for t in era["targets"]]
    only = next((a.split("=", 1)[1].split(",") for a in sys.argv if a.startswith("--only=")),
                None)
    if only:
        targets = [t for t in targets if t in only]
    OUT.mkdir(parents=True, exist_ok=True)
    before = {rel: md5(rel) for rel in INPUTS}
    with cf.ThreadPoolExecutor(max_workers=len(targets)) as ex:
        rows = dict(zip(targets, ex.map(measure, targets)))
    if {rel: md5(rel) for rel in INPUTS} != before:
        sys.exit("difficulty: an input changed during the run; run it again")
    failures = []
    notes = []
    fights = {}
    print(f"{'target':17s} {'starter':20s} {'previous era':20s} {'typical: autopilot':22s} "
          f"{'competent':16s} {'fastest':16s} cheapest winning purchases")
    for target in targets:
        row = rows[target]
        t = row["typical"]
        sets = [s["buys"] for s in row["sets"]]
        if row["starter"]["won"]:
            sets = [[]]
        cheapest = min(row["sets"], key=lambda s: s["cost"]) if row["sets"] else None
        print(f"{target:17s} {cell(row['starter']):20s} {cell(row['previous']):20s} "
              f"{cell(t['sloppy']):22s} {cell(t['greedy']):16s} "
              f"{cell(t['best'].get('fast')):16s} "
              + (f"¥{cheapest['cost']}: {', '.join(cheapest['buys'])} "
                 f"({cell(cheapest['result'])})" if cheapest else "-"))
        if row["previous"].get("won"):
            notes.append(f"{target}: the previous era's purchases win it too "
                         f"({cell(row['previous'])})")
        if target in eras["starter_wins"] and not row["starter"]["won"]:
            failures.append(f"{target}: the starting deck must win it, and lost")
        if target not in eras["starter_wins"] and row["starter"]["won"]:
            failures.append(f"{target}: the starting deck wins it without upgrades")
        if target in eras["required"] and not row["starter"]["won"]:
            if not cheapest:
                failures.append(f"{target}: no purchase set wins it")
            elif cheapest["cost"] > row["budget"]:
                failures.append(f"{target}: its cheapest winning purchases cost "
                                f"¥{cheapest['cost']}, more than the era's ¥{row['budget']}")
        entry = {"era": row["era"], "starter": row["starter"]["won"], "sets": sets,
                 "cheapest": cheapest["cost"] if cheapest else None}
        for fid in (eras["finale"] if target == "finale" else [target]):
            fights[fid] = entry
    if only:
        print("difficulty: --only run; game/tests/difficulty.json left as it was")
    else:
        (GAME / "tests" / "difficulty.json").write_text(
            json.dumps({"inputs": before, "fights": fights}, indent="\t", sort_keys=True)
            + "\n", encoding="utf-8")
    for n in notes:
        print("note: " + n)
    for f in failures:
        print("FAIL " + f)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
