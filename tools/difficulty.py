#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Measure every ICE fight against the decks of its era (make difficulty).

Runs game/tests/difficulty_test.gd four times per target, all in
parallel: the base measurements (the starting deck, the previous era's
purchases, and the era's typical ones) and the searches for the cheapest
winning purchases, one down from the typical purchases, one down from
everything on open sale, and one (only for fights that need a fourth
cycle) down from the typical purchases with the cycle splitter in the
RAIJU's place. Then it merges the results into
game/tests/difficulty.json, which tools/simulate.py reads: per fight,
whether the starting deck wins and the cheapest purchase sets the beam
search proved winning. Eras, budgets, and typical purchases are in
game/tests/eras.json; design/combat.md ("Difficulty by progression")
explains them.

Each part's result is kept in build/difficulty/cache/, keyed on what can
change it: the shared rules (programs, what shops sell that changes a
deck, combat.gd, the measuring scripts, eras.json) and that target's own
ICE (each stage, for the finale). A shop's key items are left out, so
repricing the paddle re-measures nothing. The measurement is
deterministic, so a part whose inputs are unchanged is reused, and tuning
one ICE re-measures only its fight; --fresh measures everything again.

    tools/difficulty.py [--only=TARGET,...] [--fresh]

Fails (exit 1) if the starting deck wins a fight it must lose (every fight
but the opening and the repeatable job), loses one it must win, or if no
purchase set within the era's budget wins a required fight. For a fight
that needs a fourth cycle (eras.json fourth_cycle: Legal and the finale),
a fourth search starts from the typical purchases with Imai's cycle
splitter in the RAIJU's place, and it fails if a winning set has neither,
if either route never wins, or if the previous era's purchases win.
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
# The parts of one target's measurement (difficulty_test.gd --part); the
# splitter search applies only to fights that need a fourth cycle.
PARTS = ["base", "typical", "open", "splitter"]
CACHE = OUT / "cache"


# What a fight reads from a shop (difficulty.gd's catalog): its programs,
# whether it upgrades, and its deck parts. Key items (the paddle, the
# forged order, the badge) never enter a fight, so their prices and
# conditions change no result.
SHOP_FIGHT_KEYS = ("programs", "upgrades", "deck")


def input_bytes(rel, game=GAME):
    """The contents of an input that decide results: the file itself, or
    for shops.json only what a fight reads from it, and for ice.json all
    but each fight's "win" (its text and rewards, which no fight reads).
    simulate.py uses this too, to tell whether results are stale."""
    data = (game / rel).read_bytes()
    if rel == "data/ice.json":
        data = json.dumps(fight_specs(json.loads(data)), sort_keys=True).encode()
    if rel == "data/shops.json":
        shops = json.loads(data)
        data = json.dumps({sid: {k: shop[k] for k in SHOP_FIGHT_KEYS if k in shop}
                           for sid, shop in shops.items()}, sort_keys=True).encode()
    return data


def fight_specs(ice):
    """Each ICE entry without its "win"."""
    return {tid: {k: v for k, v in spec.items() if k != "win"} for tid, spec in ice.items()}


def md5(rel):
    return hashlib.md5(input_bytes(rel)).hexdigest()


def part_key(target, part, finale):
    """What one part's result depends on: every input but ice.json whole,
    and of ice.json only the target's own entries."""
    h = hashlib.sha256(part.encode())
    for rel in INPUTS:
        if rel != "data/ice.json":
            h.update(input_bytes(rel))
    ice = fight_specs(json.loads((GAME / "data" / "ice.json").read_text(encoding="utf-8")))
    ids = finale if target == "finale" else [target]
    h.update(json.dumps([ice.get(i) for i in ids], sort_keys=True).encode())
    return h.hexdigest()


def measure(task):
    """One part of one target: (target, part, key, fresh) -> its result,
    from the cache when the key matches."""
    target, part, key, fresh = task
    cached = CACHE / f"{target}.{part}.json"
    if not fresh and cached.exists():
        entry = json.loads(cached.read_text(encoding="utf-8"))
        if entry.get("key") == key:
            return entry["result"]
    report = OUT / f"{target}.{part}.json"
    if report.exists():
        report.unlink()
    log_path = OUT / f"{target}.{part}.log"
    with open(log_path, "w", encoding="utf-8") as log:
        # A script error leaves headless Godot idling instead of exiting.
        try:
            subprocess.run([GODOT, "--headless", "--path", str(GAME), "--script",
                            "res://tests/difficulty_test.gd", "--", f"--only={target}",
                            f"--part={part}", f"--report={report}"], stdout=log,
                           stderr=subprocess.STDOUT, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            pass
    if not report.exists():
        sys.exit(f"difficulty: {target} ({part}) wrote no report; see {log_path}")
    result = json.loads(report.read_text(encoding="utf-8"))[target]
    cached.write_text(json.dumps({"key": key, "result": result}) + "\n", encoding="utf-8")
    return result


def merge(parts):
    """A target's row from its parts: the base measurements, and the sets
    the searches found (unless the starting deck wins), once each; which
    search found each is kept as "start"."""
    row = dict(parts["base"])
    row["sets"] = []
    if not row["starter"]["won"]:
        seen = set()
        for part in ("typical", "open", "splitter"):
            m = parts[part].get("set") or {}
            if m and json.dumps(m["buys"]) not in seen:
                seen.add(json.dumps(m["buys"]))
                row["sets"].append(dict(m, start=part))
    return row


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
    fresh = "--fresh" in sys.argv
    CACHE.mkdir(parents=True, exist_ok=True)
    before = {rel: md5(rel) for rel in INPUTS}
    tasks = [(t, p, part_key(t, p, eras["finale"]), fresh) for t in targets for p in PARTS]
    with cf.ThreadPoolExecutor(max_workers=len(tasks)) as ex:
        results = list(ex.map(measure, tasks))
    by_target = {}
    for (t, p, _, _), r in zip(tasks, results):
        by_target.setdefault(t, {})[p] = r
    rows = {t: merge(by_target[t]) for t in targets}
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
        fourth = eras.get("fourth_cycle", {})
        if target in fourth.get("targets", []):
            routes = fourth["routes"]
            for s in row["sets"]:
                if not any(r in s["buys"] for r in routes):
                    failures.append(f"{target}: wins without a fourth cycle: "
                                    + ", ".join(s["buys"]))
            for route in routes:
                if not any(route in s["buys"] for s in row["sets"]):
                    failures.append(f"{target}: no winning set found with {route}")
            if row["previous"].get("won") and not any(
                    r in row.get("previous_buys", []) for r in routes):
                failures.append(f"{target}: the previous era's three-cycle purchases win it "
                                f"({cell(row['previous'])})")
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
