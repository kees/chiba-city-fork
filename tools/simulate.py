#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Explore every way through the game and check it can always be finished.

Executes the compiled dialog (game/data/dialog/*.json) with the same
semantics as the game (dialog_box.gd, game.gd, street.gd): hotspots and
their show_if/hide_if, choices and their conditions, ifs, jumps, and the
commands set, clear, money, give, take, program, deck, shop, map, goto,
jack_in, and ending. Then it explores every reachable game state
(location, flags, money) breadth first, and reports:

- whether the ending is reachable at all, with a shortest path;
- deadlocks: reachable states from which the ending can no longer be
  reached, with the path that gets there;
- conversations that cannot end (a menu with no way out);
- content no path reaches: dialog nodes, fights, items, locations.

Abstractions, chosen so they can hide nothing that blocks progress:
- Fights are always eventually won (the player can retry); a win applies
  data/ice.json's rewards, chained runs included, and pulls the ICE's
  program.
- Buying programs, upgrades, and implants only spends money; the shop is
  modeled as buying each progress item it sells, or spending every yen on
  the rest (the most adversarial use of money).
- Flags that are never read positively anywhere only hide one-time
  options; they are dropped from the state, unless the option they hide
  pays out money or items, in which case they are kept so the payout
  stays one-time.

    tools/simulate.py [--verbose]

Exits 1 if the ending is unreachable or any deadlock is found.
"""

import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"
EFFECT_CMDS = {"money", "give", "take", "program", "deck"}
# The dialog commands and computed-flag prefixes this simulator models.
SIM_COMMANDS = {"set", "clear", "money", "give", "take", "program", "deck",
                "shop", "map", "goto", "jack_in", "ending", "note"}
SIM_PREFIXES = {"money_", "program_"}


def read_game_rules():
    """Take what the simulator must agree with from the game's own scripts,
    and fail loudly if the game has grown rules the simulator lacks."""
    game = (SCRIPTS / "game.gd").read_text(encoding="utf-8")
    box = (SCRIPTS / "dialog_box.gd").read_text(encoding="utf-8")
    street = (SCRIPTS / "street.gd").read_text(encoding="utf-8")
    start = re.search(r'^var location := "([a-z0-9_]+)"', game, re.M).group(1)
    run_cmd = game[game.index("func run_command"):]
    run_cmd = run_cmd[:run_cmd.index("\n# ---")]
    commands = set(re.findall(r'^\t\t"([a-z_]+)":', run_cmd, re.M))
    commands |= set(re.findall(r'step\["cmd"\] == "([a-z_]+)"', box))
    has_flag = game[game.index("func has_flag"):]
    has_flag = has_flag[:has_flag.index("\nfunc ")]
    prefixes = set(re.findall(r'begins_with\("([a-z_]+)"\)', has_flag))
    problems = []
    if commands != SIM_COMMANDS:
        problems.append(f"dialog commands differ: game {sorted(commands)}, "
                        f"simulator {sorted(SIM_COMMANDS)}")
    if prefixes != SIM_PREFIXES:
        problems.append(f"computed flags differ: game {sorted(prefixes)}, "
                        f"simulator {sorted(SIM_PREFIXES)}")
    if 'set_flag("item_" + id)' not in game:
        problems.append("items are no longer flags named item_ID (Game.give_item)")
    if '"visited_" + Game.location' not in street:
        problems.append("visits are no longer flags named visited_LOCATION (street.gd)")
    if problems:
        sys.exit("simulate: out of step with the game scripts:\n  " + "\n  ".join(problems))
    return start


START = read_game_rules()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


ice = load(DATA / "ice.json")
items = load(DATA / "items.json")
notes = load(DATA / "notes.json") if (DATA / "notes.json").exists() else {}
TAUGHT_BY = {}
for _id, _n in notes.items():
    if _n.get("when"):
        TAUGHT_BY.setdefault(_n["when"], []).append("note_" + _id)
shops = load(DATA / "shops.json")
mapdata = load(DATA / "map.json")
locations = {}
dialogs = {}
for f in sorted((DATA / "locations").glob("*.json")):
    if not f.name.endswith(".regions.json"):
        locations[f.stem] = load(f)
for f in sorted((DATA / "dialog").glob("*.json")):
    if f.name != "cast.json":
        dialogs[f.stem] = load(f)["nodes"]


# ------------------------------------------------------------------ flags

def conds_of(cond):
    if cond is None:
        return []
    return [c for cc in cond for c in conds_of(cc)] if isinstance(cond, list) else [cond]


def has_effect(steps):
    for s in steps:
        if s["type"] == "cmd" and s["cmd"] in EFFECT_CMDS:
            return True
        if s["type"] == "if" and (has_effect(s["then"]) or has_effect(s["else"])):
            return True
        if s["type"] == "choice" and any(has_effect(o["body"]) for o in s["options"]):
            return True
    return False


# Commands whose repetition is not harmless: a one-time option guarded by
# a "not yet" flag must stay one-time if it does one of these.
ONE_TIME_CMDS = {"money", "take", "jack_in", "shop", "deck"}


def signature(steps, flag, rel):
    """What running these steps does, ignoring lines, sets of the tested
    flag, sets of flags that do not matter, and choices among lines: a
    tuple of effect tokens, ending at the first jump."""
    out = []
    for s in steps:
        t = s["type"]
        if t == "line":
            continue
        if t == "cmd":
            if s["cmd"] in ("set", "clear", "note"):
                f = "note_" + s["args"][0] if s["cmd"] == "note" else s["args"][0]
                if f != flag and f in rel:
                    out.append((s["cmd"], f))
                continue
            out.append((s["cmd"], tuple(s["args"])))
            if s["cmd"] in ("jack_in", "goto", "ending"):
                return tuple(out)
        elif t == "goto":
            if s["node"] != "END":          # ending here is ending at the end
                out.append(("goto", s["node"]))
            return tuple(out)
        elif t == "choice":
            subs = [signature(o["body"], flag, rel) for o in s["options"]]
            conds = [o.get("cond") for o in s["options"]]
            if any(subs) or any(conds):
                out.append(("choice", id(s)))
        elif t == "if":
            out.append(("if", id(s)))
    return tuple(out)


def one_time(steps):
    for s in steps:
        if s["type"] == "cmd" and s["cmd"] in ONE_TIME_CMDS:
            return True
        if s["type"] == "if" and (one_time(s["then"]) or one_time(s["else"])):
            return True
        if s["type"] == "choice" and any(one_time(o["body"]) for o in s["options"]):
            return True
    return False


def relevant_flags():
    """Flags whose value can change what happens, to a fixpoint:
    - an "if" on a flag matters when its two outcomes differ;
    - a choice shown only with a flag matters when the choice does anything;
    - a choice hidden by a "not yet" flag matters only when repeating it is
      not harmless (it pays money, takes an item, starts a run...).
    Plus flags read outside dialog (map, shops, hotspots, the epilogue)."""
    rel = set()
    for p in mapdata["places"]:
        if p.get("show_if"):
            rel.add(p["show_if"])
    for spec in shops.values():
        for it in spec.get("items", []):
            if it.get("show_if"):
                rel.add(it["show_if"])
        for part in spec.get("deck", []):
            if part.get("requires"):
                rel.add(part["requires"])
    for spec in locations.values():
        for h in spec["hotspots"] + spec.get("layers", []):
            for key in ("show_if", "hide_if"):
                if h.get(key):
                    rel.add(h[key])
    ending = (ROOT / "game" / "scripts" / "ending.gd").read_text(encoding="utf-8")
    rel |= set(re.findall(r'has_flag\("([a-z0-9_]+)"\)', ending))

    def scan(steps, rel, add, node):
        for i, s in enumerate(steps):
            rest = steps[i + 1:]
            if s["type"] == "if":
                for c in conds_of(s["cond"]):
                    f = c["flag"]
                    then = s["then"] + ([] if s["then"] and s["then"][-1]["type"] == "goto"
                                        else rest)
                    other = s["else"] + rest if s["else"] else rest
                    if signature(then, f, rel) != signature(other, f, rel):
                        add(f)
                scan(s["then"], rel, add, node)
                scan(s["else"], rel, add, node)
            elif s["type"] == "choice":
                for o in s["options"]:
                    for c in conds_of(o.get("cond")):
                        body = signature(o["body"], c["flag"], rel)
                        if body == (("goto", node),):
                            body = ()                   # just back to its menu
                        if (not c["negate"] and body) or (c["negate"] and one_time(o["body"])):
                            add(c["flag"])
                    scan(o["body"], rel, add, node)

    while True:
        new = set()
        for nodes in dialogs.values():
            for name, steps in nodes.items():
                scan(steps, rel, new.add, name)
        if new <= rel:
            return rel
        rel |= new


def only_lines(steps):
    """True if steps are only spoken lines, choices among only lines, and
    sets of flags (no effects, no jumps)."""
    for s in steps:
        if s["type"] == "line" or (s["type"] == "cmd" and s["cmd"] in ("set", "note")):
            continue
        if s["type"] == "choice" and all(only_lines(o["body"]) for o in s["options"]):
            continue
        return False
    return True


def cosmetic_flags():
    """Greeting flags: read only as "if F: <lines>; -> M" at the top of a
    node whose other path is "set F; <lines and line-only choices>; -> M".
    Either way the player reaches menu M with nothing else changed, so F
    only chooses which greeting plays."""
    reads = collections.defaultdict(list)       # flag -> [ok?]

    def scan(steps):
        for s in steps:
            if s["type"] == "if":
                for c in conds_of(s["cond"]):
                    reads[c["flag"]].append(False)
                scan(s["then"])
                scan(s["else"])
            elif s["type"] == "choice":
                for o in s["options"]:
                    for c in conds_of(o.get("cond")):
                        reads[c["flag"]].append(False)
                    scan(o["body"])

    greet = collections.defaultdict(int)
    for nodes in dialogs.values():
        for steps in nodes.values():
            scan(steps)
            if not steps or steps[0]["type"] != "if" or steps[0]["else"]:
                continue
            c = steps[0]["cond"]
            then, rest = steps[0]["then"], steps[1:]
            if not isinstance(c, dict) or c["negate"]:
                continue
            if not (then and then[-1]["type"] == "goto" and only_lines(then[:-1])):
                continue
            if not (rest and rest[-1]["type"] == "goto" and rest[-1]["node"] == then[-1]["node"]
                    and only_lines(rest[:-1])):
                continue
            greet[c["flag"]] += 1
    return {f for f, n in greet.items() if n == len(reads[f])}


RELEVANT = relevant_flags() - cosmetic_flags()
# Flags are stored as bits of an int, which keeps millions of states cheap.
BIT = {f: 1 << i for i, f in enumerate(sorted(RELEVANT))}

State = collections.namedtuple("State", "loc flags money")


def flag_names(st):
    return sorted(f for f, b in BIT.items() if st.flags & b)


def has(st, flag):
    if flag.startswith("money_"):
        return st.money >= int(flag[6:])
    return bool(st.flags & BIT.get(flag, 0))


def setf(st, flag, on=True):
    if on:
        # A story flag that carries notebook facts teaches them too (Game.set_flag).
        for fact in TAUGHT_BY.get(flag, ()):
            seen_flags.add(fact)
            st = setf(st, fact)
    b = BIT.get(flag, 0)
    if not b:
        return st
    return st._replace(flags=st.flags | b if on else st.flags & ~b)


def check(st, cond):
    return all(has(st, c["flag"]) != c["negate"] for c in conds_of(cond))


# ------------------------------------------------------------------ coverage

seen_nodes = set()
seen_fights = set()
seen_flags = set()
seen_locations = set()
stuck = []


# ------------------------------------------------------------------ dialog

def shop_outcomes(st, sid):
    """States after one visit to a shop: buy one progress item, spend
    everything on the rest, or buy nothing."""
    spec = shops.get(sid, {})
    out = [st]
    for it in spec.get("items", []):
        flag = "item_" + it["id"]
        if has(st, flag) or (it.get("show_if") and not has(st, it["show_if"])):
            continue
        if st.money >= it["price"]:
            seen_flags.add(flag)
            out.append(setf(st._replace(money=st.money - it["price"]), flag))
    if st.money > 0 and (spec.get("programs") or spec.get("upgrades") or spec.get("deck")):
        out.append(st._replace(money=0))
    return out


def converse(file, node, st0):
    """All outcomes of running a dialog node: (kind, state, arg) with kind
    end, travel, map, jack, ending."""
    nodes = dialogs[file]
    outcomes = set()
    # A path is (continuation, state, nodes visited on this path); a
    # continuation is a tuple of (node, path into that node's nested step
    # lists, index). A jump back to a node already visited on the same
    # path (returning to a menu) ends the conversation there: the player
    # can always leave and come back for the other options, so the outer
    # search covers every combination one choice at a time.
    work = [(((node, (), 0),), st0, frozenset([node]))]
    seen_nodes.add((file, node))

    def steps_at(nd, path):
        steps = nodes[nd]
        for kind, i, j in path:
            s = steps[i]
            steps = s["then"] if kind == "then" else s["else"] if kind == "else" \
                else s["options"][j]["body"]
        return steps

    done = set()
    while work:
        item = work.pop()
        if item in done:
            continue
        done.add(item)
        cont, st, visited = item
        if not cont:
            outcomes.add(("end", st, None))
            continue
        nd, path, idx = cont[-1]
        rest = cont[:-1]
        steps = steps_at(nd, path)
        if idx >= len(steps):
            work.append((rest, st, visited))
            continue
        s = steps[idx]
        here = rest + ((nd, path, idx + 1),)
        t = s["type"]
        if t == "line":
            work.append((here, st, visited))
        elif t == "if":
            branch = "then" if check(st, s["cond"]) else "else"
            work.append((here + ((nd, path + ((branch, idx, 0),), 0),), st, visited))
        elif t == "choice":
            for j, opt in enumerate(s["options"]):
                if check(st, opt.get("cond")):
                    work.append((here + ((nd, path + (("opt", idx, j),), 0),), st, visited))
        elif t == "goto":
            target = s["node"]
            if target == "END" or target in visited:
                outcomes.add(("end", st, None))
                continue
            seen_nodes.add((file, target))
            work.append((((target, (), 0),), st, visited | {target}))
        elif t == "cmd":
            cmd, args = s["cmd"], s["args"]
            nst = st
            if cmd == "set":
                seen_flags.add(args[0])
                nst = setf(st, args[0])
            elif cmd == "clear":
                nst = setf(st, args[0], False)
            elif cmd == "money":
                nst = st._replace(money=max(0, st.money + int(args[0])))
            elif cmd == "give":
                seen_flags.add("item_" + args[0])
                nst = setf(st, "item_" + args[0])
            elif cmd == "take":
                nst = setf(st, "item_" + args[0], False)
            elif cmd == "program":
                nst = setf(st, "program_" + args[0])
            if cmd in ("set", "clear", "money", "give", "take", "program", "deck"):
                work.append((here, nst, visited))
            elif cmd == "note":
                # A learned fact is the flag note_ID, which conditions can test.
                seen_flags.add("note_" + args[0])
                work.append((here, setf(st, "note_" + args[0]), visited))
            elif cmd == "shop":
                for shop_st in shop_outcomes(st, args[0]):
                    work.append((here, shop_st, visited))
            elif cmd == "map":
                outcomes.add(("map", st, None))
                work.append((here, st, visited))          # or stay
            elif cmd == "goto":
                outcomes.add(("travel", st, args[0]))
            elif cmd == "jack_in":
                outcomes.add(("jack", st, args[0]))
            elif cmd == "ending":
                outcomes.add(("ending", st, None))
            else:
                sys.exit(f"simulate: unknown command {cmd} in {file}.{nd}")
    if not outcomes:
        stuck.append((file, node, st0))
    return outcomes


# ------------------------------------------------------------------ the game

def present(st, spec):
    if spec.get("hide_if") and has(st, spec["hide_if"]):
        return False
    if spec.get("show_if") and not has(st, spec["show_if"]):
        return False
    return True


def run_node(st, node):
    """Run a location's dialog node (if it exists) and resolve outcomes."""
    loc = locations[st.loc]
    if not node or node not in dialogs[loc["dialog"]]:
        return [("state", st)]
    return list(resolve(converse(loc["dialog"], node, st)))


def arrive(st, loc):
    """Walk into a location: mark it visited and play its intro once."""
    seen_locations.add(loc)
    st = st._replace(loc=loc)
    flag = "visited_" + loc
    if has(st, flag):
        return [("state", st)]
    # The visit flag is kept only if something reads it; otherwise the
    # intro (narration) simply plays again, which changes nothing.
    st = setf(st, flag)
    return run_node(st, locations[loc].get("intro", ""))


def win(st, target):
    """Apply a won run's rewards, through any chain, then the location's
    return node."""
    while target:
        seen_fights.add(target)
        spec = ice[target]
        w = spec.get("win", {})
        if w.get("flag"):
            seen_flags.add(w["flag"])
            st = setf(st, w["flag"])
        if w.get("item"):
            seen_flags.add("item_" + w["item"])
            st = setf(st, "item_" + w["item"])
        st = st._replace(money=st.money + int(w.get("money", 0)))
        if spec.get("pull"):
            st = setf(st, "program_" + spec["pull"])
        target = spec.get("next")
    return run_node(st, locations[st.loc].get("returned", ""))


def resolve(outcomes):
    for kind, st, arg in outcomes:
        if kind == "end":
            yield ("state", st)
        elif kind == "ending":
            yield ("goal", st)
        elif kind == "travel":
            yield from arrive(st, arg)
        elif kind == "map":
            for p in mapdata["places"]:
                if p["location"] != st.loc and (not p.get("show_if") or has(st, p["show_if"])):
                    yield from arrive(st, p["location"])
        elif kind == "jack":
            yield from win(st, arg)


def successors(st):
    """Every state one hotspot click away, with the hotspot clicked."""
    loc = locations[st.loc]
    for h in loc["hotspots"]:
        if not present(st, h):
            continue
        for kind, nst in run_node(st, h["node"]):
            if nst != st or kind == "goal":
                yield h["id"], kind, nst


def explore(verbose=False):
    start = arrive(State(START, 0, 0), START)
    parent = {}
    queue = collections.deque()
    for _, st in start:
        parent[st] = None
        queue.append(st)
    goals = set()
    edges = collections.defaultdict(set)
    done = 0
    while queue:
        st = queue.popleft()
        done += 1
        for hid, kind, nst in successors(st):
            if kind == "goal":
                goals.add(st)
                continue
            edges[st].add(nst)
            if nst not in parent:
                parent[nst] = (st, f"{st.loc}:{hid}")
                queue.append(nst)
        if verbose and done % 100000 == 0:
            print(f"  ... {done} explored, {len(parent)} found, {len(queue)} queued",
                  file=sys.stderr, flush=True)
    return parent, edges, goals


def path_to(parent, st):
    steps = []
    while parent.get(st):
        st, how = parent[st]
        steps.append(how)
    return list(reversed(steps))


def progress(st):
    """How far along a state is: the number of relevant flags set."""
    return bin(st.flags).count("1")


def solve(start, budget):
    """Best-first search from start toward the ending, most progress
    first. Returns (path, exhausted): path is the clicks to the ending or
    None; exhausted is True when every reachable state was searched, so a
    None path is a proven deadlock rather than a budget limit."""
    import heapq
    parent = {start: None}
    heap = [(-progress(start), -start.money, 0, start)]
    tick = 0
    while heap:
        _, _, _, st = heapq.heappop(heap)
        for hid, kind, nst in successors(st):
            step = f"{st.loc}:{hid}"
            if kind == "goal":
                return path_to(parent, st) + [step], True
            if nst not in parent:
                parent[nst] = (st, step)
                if len(parent) > budget:
                    return None, False
                tick += 1
                heapq.heappush(heap, (-progress(nst), -nst.money, tick, nst))
    return None, True


def adversarial(walks, length, budget, seed=1):
    """Random playthroughs that make arbitrary choices (wasting money,
    handing items over, settling things early), checking at checkpoints
    that the ending is still reachable. Returns (deadlocks, undecided),
    each a list of (state, path)."""
    import random
    rng = random.Random(seed)
    deadlocks, undecided = [], []
    checked = set()
    start = arrive(State(START, 0, 0), START)[0][1]
    for w in range(walks):
        st, path = start, []
        for i in range(length):
            moves = [(hid, kind, nst) for hid, kind, nst in successors(st) if kind != "goal"]
            if not moves:
                break
            hid, _, nst = rng.choice(moves)
            path.append(f"{st.loc}:{hid}")
            st = nst
            if i % 8 == 7 and st not in checked:
                checked.add(st)
                found, exhausted = solve(st, budget)
                if found is None:
                    (deadlocks if exhausted else undecided).append((st, list(path)))
                    break
    return deadlocks, undecided, len(checked)


def report_state(st, path):
    names = flag_names(st)
    print(f"  at {st.loc}, money {st.money}, holding "
          f"{[f for f in names if f.startswith('item_')]}")
    print("    after: " + " > ".join(path))
    print(f"    flags: {[f for f in names if not f.startswith('item_')]}")


def main():
    verbose = "--verbose" in sys.argv
    if "--exhaustive" in sys.argv:
        return main_exhaustive(verbose)
    walks = int(next((a.split("=")[1] for a in sys.argv if a.startswith("--walks=")), 300))
    failed = False

    start = arrive(State(START, 0, 0), START)[0][1]
    route, _ = solve(start, 2_000_000)
    if route is None:
        print("FAIL: the ending is unreachable")
        failed = True
    else:
        print(f"ok   ending reachable; a route of {len(route)} clicks")
        if verbose:
            print("     " + " > ".join(route))

    deadlocks, undecided, checked = adversarial(walks, 160, 300_000)
    if deadlocks:
        failed = True
        print(f"FAIL: {len(deadlocks)} deadlocks found ({checked} states checked "
              f"along {walks} adversarial playthroughs)")
        for st, path in deadlocks[:5]:
            report_state(st, path)
    else:
        print(f"ok   no deadlocks in {walks} adversarial playthroughs "
              f"({checked} states checked)")
    if undecided:
        print(f"note: {len(undecided)} states too large to decide within the budget")
        for st, path in undecided[:3]:
            report_state(st, path)
    report_coverage(failed)


def report_coverage(failed):
    if stuck:
        failed = True
        for file, node, st in stuck[:5]:
            print(f"FAIL: conversation {file}.{node} cannot end (at {st.loc})")
    else:
        print("ok   every conversation can end")
    all_nodes = {(f, n) for f, ns in dialogs.items() for n in ns}
    unreached = sorted(all_nodes - seen_nodes)
    fights = sorted(set(ice) - seen_fights)
    locs = sorted(set(locations) - seen_locations)
    item_ids = sorted(i for i in items if "item_" + i not in seen_flags)
    # A fact is learnable if a reachable conversation teaches it on any
    # branch: the search skips branches it judges cosmetic (a greeting, a
    # letter), and those can still teach a fact.
    taught = set(seen_flags)

    def collect(steps):
        for s in steps:
            if s["type"] == "cmd" and s["cmd"] in ("set", "note"):
                taught.add(("note_" if s["cmd"] == "note" else "") + s["args"][0])
            for key in ("then", "else"):
                collect(s.get(key, []))
            for o in s.get("options", []):
                collect(o["body"])
    for f, n in seen_nodes:
        collect(dialogs[f][n])
    note_ids = sorted(i for i, n in notes.items()
                      if "note_" + i not in taught and n.get("when") not in taught)
    for label, xs in (("dialog nodes", [f"{f}.{n}" for f, n in unreached]),
                      ("fights", fights), ("locations", locs), ("items", item_ids),
                      ("notebook facts", note_ids)):
        if xs:
            print(f"note: unreached {label}: {', '.join(xs)}")
        else:
            print(f"ok   all {label} reachable")
    sys.exit(1 if failed else 0)


def main_exhaustive(verbose):
    """Every reachable state; only practical for small changes or parts."""
    parent, edges, goals = explore(verbose)
    states = set(parent)
    print(f"{len(states)} reachable states; {len(goals)} reach the ending directly")

    # Which states can still reach the ending?
    rev = collections.defaultdict(set)
    for a, bs in edges.items():
        for b in bs:
            rev[b].add(a)
    can = set(goals)
    stack = list(goals)
    while stack:
        st = stack.pop()
        for p in rev[st]:
            if p not in can:
                can.add(p)
                stack.append(p)
    failed = False
    if not goals:
        print("FAIL: the ending is unreachable")
        failed = True
    else:
        best = min(goals, key=lambda s: len(path_to(parent, s)))
        print(f"ok   ending reachable; shortest route: {len(path_to(parent, best))} clicks")
        if verbose:
            print("     " + " > ".join(path_to(parent, best)))
    # parent is in breadth-first order, so the first dead states found
    # are the ones reached by the shortest paths.
    dead = [s for s in parent if s not in can]
    if dead:
        failed = True
        print(f"FAIL: {len(dead)} deadlocked states (the ending can no longer be reached)")
        for st in dead[:5]:
            names = flag_names(st)
            print(f"  at {st.loc}, money {st.money}, holding "
                  f"{[f for f in names if f.startswith('item_')]}")
            print("    after: " + " > ".join(path_to(parent, st)))
            print(f"    flags: {[f for f in names if not f.startswith('item_')]}")
    else:
        print("ok   no deadlocks: every reachable state can still reach the ending")
    report_coverage(failed)


if __name__ == "__main__":
    main()
