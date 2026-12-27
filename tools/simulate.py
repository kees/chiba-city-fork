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
- choices shown before the player has learned what they name (KNOWLEDGE);
- content no path reaches: dialog nodes, fights, items, locations.

Abstractions, chosen so they can hide nothing that blocks progress:
- A fight is won (the player can retry) only if what the player has
  bought covers one of the purchase sets `make difficulty` proved win it
  (game/tests/difficulty.json, written by tools/difficulty.py; the
  simulator refuses a stale one), or the starting deck wins it. Otherwise
  it is lost, both ways: traced, with the fine, or flatlined, waking in
  the clinic once it is on the map. Pulled programs and the copy's gifts
  never count. A win applies data/ice.json's rewards, chained runs
  included, and pulls the ICE's program.
- The repeatable job (a fight that pays and sets no flag) pays only while
  the player has less than the dearest thing the game sells or asks for,
  so the solver can grind for money without the state space growing
  forever.
- A shop visit buys one progress item, or one purchase that some fight's
  winning set uses (its bought_ID, program_ID, or upgrade_ID_LEVEL flag),
  or spends every yen on the rest (the most adversarial use of money).
- Flags that are never read positively anywhere only hide one-time
  options; they are dropped from the state, unless the option they hide
  pays out money or items, in which case they are kept so the payout
  stays one-time.

The search reuses what it has learned within a run: successors are
cached by state, and every state on a route to the ending found by one
search ends any later search that reaches it. The random playthroughs
run in parallel, one worker process per core unless --jobs says
otherwise; each has its own seed, so the results do not depend on the
number of workers.

    tools/simulate.py [--verbose] [--walks=N] [--jobs=N]

Exits 1 if the ending is unreachable or any deadlock is found.
"""

import collections
import hashlib
import json
import os
import pathlib
import re
import sys

# Worker processes for the playthroughs (--jobs=N); 1 runs them here.
JOBS = os.cpu_count() or 1
ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "game" / "data"
SCRIPTS = ROOT / "game" / "scripts"
EFFECT_CMDS = {"money", "give", "take", "program", "deck", "install"}
# The dialog commands and computed-flag prefixes this simulator models.
SIM_COMMANDS = {"set", "clear", "money", "give", "take", "program", "deck",
                "shop", "map", "goto", "jack_in", "ending", "note", "job", "install"}
SIM_PREFIXES = {"money_", "program_"}


def read_game_rules():
    """Take what the simulator must agree with from the game's own scripts,
    and fail loudly if the game has grown rules the simulator lacks."""
    game = (SCRIPTS / "game.gd").read_text(encoding="utf-8")
    box = (SCRIPTS / "dialog_box.gd").read_text(encoding="utf-8")
    street = (SCRIPTS / "street.gd").read_text(encoding="utf-8")
    start = re.search(r'^var location := "([a-z0-9_]+)"', game, re.M).group(1)
    global START_MONEY
    START_MONEY = int(re.search(r'^const STARTING_MONEY := (\d+)', game, re.M).group(1))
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
    if game.count('set_flag("won_" + cyber_target)') != 2:
        problems.append("wins are no longer flags named won_TARGET "
                        "(Game.jack_out and chain_to)")
    if "func win_spec" not in game:
        problems.append("a fight's win no longer picks its variant (Game.win_spec)")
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


def read_difficulty():
    """For each fight, the purchase sets proven to win it ([] if the
    starting deck does), from make difficulty's last run; refuse results
    measured on other rules or numbers."""
    path = ROOT / "game" / "tests" / "difficulty.json"
    if not path.exists():
        sys.exit("simulate: no game/tests/difficulty.json; run make difficulty")
    data = load(path)
    from difficulty import input_bytes      # what decides results (key items not)
    for rel, md5 in data["inputs"].items():
        now = hashlib.md5(input_bytes(rel, ROOT / "game")).hexdigest()
        if now != md5:
            sys.exit(f"simulate: game/tests/difficulty.json is older than game/{rel}; "
                     "run make difficulty")
    missing = sorted(set(ice) - set(data["fights"]))
    if missing:
        sys.exit(f"simulate: game/tests/difficulty.json does not measure {missing}; "
                 "add them to game/tests/eras.json")
    return {t: r["sets"] for t, r in data["fights"].items()}


WIN_SETS = read_difficulty()
# The trace fine for a lost run (Game.jack_out), at its worst.
TRACE_FINE = 500
programs = load(DATA / "programs.json")


def purchase_catalog():
    """Everything the shops sell that changes a deck, as tools/difficulty.py
    names it (PROGRAM, PROGRAM:LEVEL, or a deck part's id): {id: (shop,
    price, flag, needs)}. flag is the state flag owning it sets: the
    game's own bought_ID for deck parts and program_ID for programs, and
    upgrade_ID_LEVEL (the simulator's own) for upgrades. needs lists the
    flags buying it takes: its license and the level below."""
    out = {}
    for sid, spec in load(DATA / "shops.json").items():
        for pid in spec.get("programs", []):
            out[pid] = (sid, int(programs[pid]["levels"][0]["price"]), "program_" + pid, [])
        for part in spec.get("deck", []):
            needs = [part["requires"]] if part.get("requires") else []
            out[part["id"]] = (sid, int(part["price"]), "bought_" + part["id"], needs)
        if spec.get("upgrades"):
            for pid, p in programs.items():
                for n, lv in enumerate(p["levels"][1:], start=2):
                    if "price" not in lv:
                        continue
                    needs = [lv["requires"]] if lv.get("requires") else []
                    if n > 2:
                        needs.append(f"upgrade_{pid}_{n - 1}")
                    out[f"{pid}:{n}"] = (sid, int(lv["price"]), f"upgrade_{pid}_{n}", needs)
    return out


CATALOG = purchase_catalog()


def closure(ids):
    """The purchases with every upgrade level below them."""
    out = set()
    for i in ids:
        out.add(i)
        if ":" in i:
            pid, n = i.split(":")
            out |= {f"{pid}:{k}" for k in range(2, int(n))}
    return out


# Only purchases that some winning set uses are tracked one by one; the
# rest of a shop is modeled as money spent for nothing.
PURCHASES = {i: CATALOG[i] for i in sorted(closure(i for sets in WIN_SETS.values()
                                                   for s in sets for i in s))}
# The repeatable job (a fight that pays and sets nothing) pays only while
# the player has less than any one thing costs, so grinding stays finite.
REPEATABLE = {t for t, s in ice.items()
              if s.get("win", {}).get("money") and not s["win"].get("flag")}
items = load(DATA / "items.json")
notes = load(DATA / "notes.json") if (DATA / "notes.json").exists() else {}
# Steam achievements, each earned by holding any one of its flags.
achievements = load(DATA / "steam.json").get("achievements", [])
# The GOALS browser's goals, each shown and completed by conditions on flags.
goals = load(DATA / "goals.json")["goals"]
TAUGHT_BY = {}
for _id, _n in notes.items():
    if _n.get("when"):
        TAUGHT_BY.setdefault(_n["when"], []).append("note_" + _id)
shops = load(DATA / "shops.json")
mapdata = load(DATA / "map.json")
# Repeatable jobs: each run is assigned at random to a place the player can
# use (Game.assign_job), so every possible assignment is a successor state.
jobs = load(DATA / "jobs.json")
JOB_OF_ICE = {spec["ice"]: job for job, spec in jobs.items() if spec.get("ice")}
locations = {}
dialogs = {}
for f in sorted((DATA / "locations").glob("*.json")):
    # Locations only: not their hotspot regions or scene effects.
    if not f.name.endswith((".regions.json", ".fx.json")):
        locations[f.stem] = load(f)

# A hotspot the player cannot see cannot be clicked. street.gd builds each
# hotspot from its screen rect in the location's regions file (fractions of
# the frame) and skips one without a rect; the render clamps a hotspot
# outside the camera's view to a zero-size rect at the frame's edge. The
# simulator clicks only hotspots at least MIN_HOTSPOT of the frame wide and
# tall, and fails on the rest.
MIN_HOTSPOT = 0.012
# --regions=DIR reads DIR/LOCATION.json instead of the committed regions
# files: hotspot exports from scene scripts not rendered yet (a scene
# built with --no-render --hotspots DIR/LOCATION.json).
REGIONS = next((pathlib.Path(a.split("=", 1)[1]) for a in sys.argv
                if a.startswith("--regions=")), None)
hidden_hotspots = []
for _id, _loc in locations.items():
    _path = REGIONS / f"{_id}.json" if REGIONS else DATA / "locations" / f"{_id}.regions.json"
    _rects = load(_path)["hotspots"]
    for _h in _loc["hotspots"]:
        _r = _rects.get(_h["id"], [])
        _h["clickable"] = len(_r) == 4 and min(_r[2], _r[3]) >= MIN_HOTSPOT
        if not _h["clickable"]:
            hidden_hotspots.append(f"{_id}.{_h['id']} {[round(v, 3) for v in _r]}")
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
    for job, spec in jobs.items():
        for loc, place in spec["places"].items():
            rel.add(f"{job}_at_{loc}")
            rel.add(f"{job}_last_{loc}")
            rel.update(place["needs"])
        rel.add(f"{job}_active")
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


# ------------------------------------------------------------------ knowledge
#
# A player choice may only name what the player has already learned. Each
# rule is (concept, pattern, sources, exempt): a choice whose text matches
# the pattern (case-insensitive) is shown only when the state holds at
# least one of the source flags. A source "@LOCATION" means the place
# itself shows the thing (its scene art). Exempt lists choice IDs whose
# own node has just said the thing without setting any flag. Narration
# and NPC lines may mention anything; only "*" options are checked. The
# dialog panel labels every line with its speaker's name (cast.json), so
# meeting someone teaches their name.
#
# Jack-in options are a terminal's own menu: the booth or desk lists its
# destinations, so destination names (the housing registry, SUNNY's
# archive) are not concepts. Flags that rules on matching choices name
# are part of the state, so keep source lists to what the dialog sets.
KNOWLEDGE = [
    ("the copy",
     r"\b(the|my) copy\b|\bthe other (me|one|you)\b|\blooks like me\b|\btwo of me\b",
     # Set wherever the copy is revealed: SUNNY's greeting at the door
     # ("one more of you"), the street door, Kuroda's "the other one",
     # Tokiwa's shopper, and Gonda's diner with the player's face.
     ["knows_copy",
      "lease_recovered"], []),      # the registry's tenant of record is "{copy}"
    ("what SUNNY said about two of me", r"\bSUNNY says there are two\b",
     ["heard_two",                  # SUNNY's greeting at the hatch, or the street door
      "note_copy_lease", "note_duplicate_policy", "street_locked"], []),
    ("SUNNY", r"\bSUNNY\b",
     ["met_juno",                   # Juno: "Including SUNNY. Especially SUNNY."
      "rated_sunny", "street_locked", "knows_callcenter", "fire_drill"], []),
    ("SUNNY's internal tiers", r"\bescalations?\b|\bretention\b|\blegal\b",
     ["juno_paid",                  # Juno names Escalation, Retention, and Legal
      "aoki_trust",                 # Aoki names Retention and Legal
      "callcenter_access"], []),    # Aoki's desk lists the internal tiers
    ("SUNNY's four billion conversations", r"\bfour billion\b",
     ["note_sunny_cheerful"], []),
    ("Kanshin", r"\bKanshin\b",
     ["asked_sunny", "knows_callcenter", "knows_kcf"], []),
    ("Juno", r"\bJuno\b", ["met_juno"], []),
    ("Juno's past", r"\byou worked for\b",
     ["juno_past"], []),            # "Who are you?": escalations at Kanshin
    ("Kuroda", r"\bKuroda\b",
     ["met_kuroda", "met_ebara",    # Ebara: "Ask for Mr. Kuroda."
      "asked_claim"], []),          # met at the depot
    ("Gonda", r"\bGonda\b", ["knows_gonda", "met_gonda"], []),
    ("Tokiwa", r"\bTokiwa\b", ["knows_tokiwa", "met_tokiwa"], []),
    ("Ebara", r"\bEbara\b", ["met_ebara"], []),
    ("Fuse", r"\bFuse\b", ["met_fuse"], []),
    ("Mama Sakurai", r"\bMama\b|\bSakurai\b", ["met_sakurai", "asked_money"], []),
    ("Imai and his clinic", r"\bImai\b|\bclinic\b", ["knows_clinic"], []),
    ("Aoki", r"\bAoki\b", ["met_aoki"], []),
    ("Wada", r"\bWada\b", ["met_wada"], []),
    ("the man in the corner booth", r"\bcorner booth\b",
     ["juno_paid2"], []),           # Juno: "Corner booth. He'd like a word."
    ("Haru", r"\bHaru\b", ["read_letter_1"], []),
    ("Second Wind", r"\bSecond Wind\b|\bbackups?\b",
     ["met_kuroda",                 # his greeting names a Second Wind Continuity backup
      "lease_news",                 # the lease record's history names it
      "asked_face", "lot44_found", "manifest_found"], []),
    ("lot 44", r"\blot (44|forty-four)\b",
     ["lot44_explained",            # Gonda: "Lot forty-four."
      "lot44_found"], []),
    ("manifest 7713", r"\b7713\b",
     ["lot44_found"], []),          # the lot 44 file: delivered under manifest 7713
    ("Mizuchi and its auction house", r"\bMizuchi\b|\bauction\b",
     ["met_kuroda", "knows_auction", "met_ebara"], []),
    ("Brightside", r"\bBrightside\b", ["lot44_found", "manifest_found"], []),
    ("the claim on me", r"\bclaim\b", ["met_kuroda"], []),
    ("the extension fee", r"\bextension fee\b", ["asked_claim"], []),
    ("the claims ledger", r"\bclaims ledger\b", ["asked_claim"], []),
    ("Kawase Mutual", r"\bKawase\b", ["tokiwa_deal"], []),
    ("the operator license", r"\blicens", ["knows_license"], []),
    ("Harbor Customs", r"\bcustoms\b|\bwarehouse 6\b|\bmanifest",
     ["knows_harbor"], []),
    ("Fuse's stamps", r"\bstamps?\b",
     ["kiosk_hint"], []),           # Fuse: "I own most stamps."
    ("Encore", r"\bEncore\b|\bkaraoke\b", ["knows_encore"], []),
    ("Last Ferry", r"\bLast Ferry\b", ["@karaoke"], []),       # Encore's lyric screen
    ("the VIP room", r"\bVIP\b", ["@karaoke"], []),            # its door is signed VIP
    ("the back room", r"\bback room\b", ["encore_backroom"], []),
    ("Thursday's sale", r"\bThursday\b", ["@auction", "met_ebara"], []),
    ("Makuhari", r"\bMakuhari\b|\bdata center\b|\brack 0917\b",
     ["knows_datacenter"], []),
    ("the ticket archive", r"\bticket archive\b", ["sunny_proof"], []),
    ("Gonda's police ID", r"\bpolice ID\b", ["item_gonda_badge"], []),
    ("the bidder paddle", r"\bpaddle\b", ["item_bidder_paddle"], []),
    ("the Board warrant", r"\bwarrant\b", ["item_board_warrant"], []),
]


def all_choices():
    """Every option in the dialog, as (file, node, option)."""
    out = []

    def walk(steps, file, node):
        for s in steps:
            for o in s.get("options", []):
                out.append((file, node, o))
                walk(o["body"], file, node)
            walk(s.get("then", []), file, node)
            walk(s.get("else", []), file, node)
    for file, nodes in dialogs.items():
        for node, steps in nodes.items():
            walk(steps, file, node)
    return out


def knowledge_rules():
    """Compile KNOWLEDGE, refusing flags and IDs the game never has, and
    map each choice ID to the rules its text matches."""
    known = {"visited_" + loc for loc in locations} | {"@" + loc for loc in locations}
    known |= {"note_" + i for i in notes} | {"item_" + i for i in items}
    known |= {spec["win"]["flag"] for spec in ice.values() if spec.get("win", {}).get("flag")}

    def collect(steps):
        for s in steps:
            if s["type"] == "cmd" and s["cmd"] == "set":
                known.add(s["args"][0])
            for key in ("then", "else"):
                collect(s.get(key, []))
            for o in s.get("options", []):
                collect(o["body"])
    for nodes in dialogs.values():
        for steps in nodes.values():
            collect(steps)
    choices = all_choices()
    ids = {o["id"] for _, _, o in choices}
    bad = [f for _, _, flags, _ in KNOWLEDGE for f in flags if f not in known]
    bad += [i for _, _, _, exempt in KNOWLEDGE for i in exempt if i not in ids]
    if bad:
        sys.exit(f"simulate: knowledge rules name unknown flags or choices: {bad}")
    rules = [(c, re.compile(p, re.I), flags, set(ex)) for c, p, flags, ex in KNOWLEDGE]
    matches = {}
    for _, _, o in choices:
        hit = [r for r in rules if r[1].search(o["text"]) and o["id"] not in r[3]]
        if hit:
            matches[o["id"]] = hit
    return matches


RULES_FOR = knowledge_rules()
KNOWLEDGE_FLAGS = {f for hit in RULES_FOR.values() for _, _, flags, _ in hit
                   for f in flags if not f.startswith("@")}

RELEVANT = ((relevant_flags() - cosmetic_flags()) | KNOWLEDGE_FLAGS
            # The goals' flags, so every state can be checked for an active goal.
            | {t.lstrip("!") for g in goals for c in g["show"] + g["done"] for t in c.split()})
# What picks a fight's win variant (Game.win_spec).
RELEVANT |= {t.lstrip("!") for s in ice.values() for v in s.get("win", {}).get("variants", [])
             for t in v["when"].split()}
# What fights read: the tracked purchases and the licenses they need.
RELEVANT |= {p[2] for p in PURCHASES.values()} | {f for p in PURCHASES.values() for f in p[3]}
# Selling pulled programs (data/resale.json) is modeled only for those
# a condition reads (the finale's REDIRECT choice): selling one closes the
# choice, and buying it back at the markup reopens it. The money from
# selling the rest is left out, which never hides a shortage of money.
RESALE = load(DATA / "resale.json")
SELLABLE = {pid: int(price) for pid, price in RESALE["prices"].items()
            if f"program_{pid}" in RELEVANT}
RELEVANT |= {f"sold_{pid}" for pid in SELLABLE}


def money_thresholds():
    """Every [money_N] the dialog tests."""
    out = set()

    def walk(steps):
        for s in steps:
            for c in conds_of(s.get("cond")):
                if c["flag"].startswith("money_"):
                    out.add(int(c["flag"][6:]))
            for o in s.get("options", []):
                for c in conds_of(o.get("cond")):
                    if c["flag"].startswith("money_"):
                        out.add(int(c["flag"][6:]))
                walk(o["body"])
            walk(s.get("then", []))
            walk(s.get("else", []))
    for nodes in dialogs.values():
        for steps in nodes.values():
            walk(steps)
    return out


GRIND_CAP = max([p[1] for p in PURCHASES.values()]
                + [it["price"] for s in shops.values() for it in s.get("items", [])]
                + list(money_thresholds()))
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
lost_fights = set()     # fights the guaranteed deck cannot win, modeled as lost
stuck = []
goalless = {}       # flags -> a state, before the finale, with no active goal
unknown = {}        # (choice id, concept) -> (file, node, text, location)


def check_known(file, node, opt, st):
    """Record a visible choice that names something the player has not
    learned (KNOWLEDGE)."""
    for concept, _, flags, _ in RULES_FOR.get(opt["id"], ()):
        if (opt["id"], concept) in unknown:
            continue
        if not any(st.loc == f[1:] if f.startswith("@") else has(st, f) for f in flags):
            unknown[(opt["id"], concept)] = (file, node, opt["text"], st.loc)


# ------------------------------------------------------------------ dialog

def job_outcomes(st, job):
    """States after the giver assigns a job's next run (Game.assign_job):
    one per place the player can use now (its map place shown, its needs
    held), other than where the last run was unless nothing else is open;
    unchanged if no place is open."""
    spec = jobs[job]
    last = next((loc for loc in spec["places"] if has(st, f"{job}_last_{loc}")), "")
    shown = {p["location"]: not p.get("show_if") or has(st, p["show_if"])
             for p in mapdata["places"]}
    open_ = [loc for loc, place in spec["places"].items()
             if shown.get(loc, False) and all(has(st, f) for f in place["needs"])]
    options = [loc for loc in open_ if loc != last] or open_
    if not options:
        return [st]
    for loc in spec["places"]:
        st = setf(setf(st, f"{job}_at_{loc}", False), f"{job}_last_{loc}", False)
    st = setf(st, f"{job}_active")
    out = []
    for loc in options:
        seen_flags.add(f"{job}_at_{loc}")
        out.append(setf(st, f"{job}_at_{loc}"))
    return out


def finish_job(st, job):
    """A won run closes (Game.finish_job): its jack shuts, it becomes the
    last place, the giver has the next, and the item naming its place
    (Juno's coaster) goes back."""
    for loc in jobs[job]["places"]:
        if has(st, f"{job}_at_{loc}"):
            st = setf(setf(st, f"{job}_at_{loc}", False), f"{job}_last_{loc}")
    if jobs[job].get("item"):
        st = setf(st, "item_" + jobs[job]["item"], False)
    return setf(st, f"{job}_active", False)


def shop_outcomes(st, sid):
    """States after one visit to a shop: buy one progress item or one
    purchase some fight's winning set uses, spend everything on the rest,
    or buy nothing."""
    spec = shops.get(sid, {})
    out = [st]
    for it in spec.get("items", []):
        flag = "item_" + it["id"]
        if has(st, flag) or (it.get("show_if") and not has(st, it["show_if"])):
            continue
        if st.money >= it["price"]:
            seen_flags.add(flag)
            out.append(setf(st._replace(money=st.money - it["price"]), flag))
    for shop, price, flag, needs in PURCHASES.values():
        if shop != sid or has(st, flag) or st.money < price:
            continue
        if all(has(st, f) for f in needs):
            seen_flags.add(flag)
            out.append(setf(st._replace(money=st.money - price), flag))
    if sid == RESALE["shop"]:
        for pid, price in SELLABLE.items():
            if has(st, f"program_{pid}"):
                sold = st._replace(money=st.money + price)
                seen_flags.add(f"sold_{pid}")
                out.append(setf(setf(sold, f"program_{pid}", False), f"sold_{pid}"))
            elif has(st, f"sold_{pid}") and st.money >= price * RESALE["markup"]:
                back = st._replace(money=st.money - price * RESALE["markup"])
                out.append(setf(setf(back, f"sold_{pid}", False), f"program_{pid}"))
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
            shown = [j for j, opt in enumerate(s["options"]) if check(st, opt.get("cond"))]
            for j in shown:
                check_known(file, nd, s["options"][j], st)
                work.append((here + ((nd, path + (("opt", idx, j),), 0),), st, visited))
            if not shown:
                work.append((here, st, visited))    # the game skips an empty menu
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
            elif cmd == "install":
                # A deck part given for free: the flag a purchase of it sets.
                seen_flags.add("bought_" + args[0])
                nst = setf(st, "bought_" + args[0])
            if cmd in ("set", "clear", "money", "give", "take", "program", "deck", "install"):
                work.append((here, nst, visited))
            elif cmd == "note":
                # A learned fact is the flag note_ID, which conditions can test.
                seen_flags.add("note_" + args[0])
                work.append((here, setf(st, "note_" + args[0]), visited))
            elif cmd == "shop":
                for shop_st in shop_outcomes(st, args[0]):
                    work.append((here, shop_st, visited))
            elif cmd == "job":
                for job_st in job_outcomes(st, args[0]):
                    work.append((here, job_st, visited))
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


def flatline(st):
    """A flatlined run (Game.jack_out, street.gd): no fine. Once the clinic
    is on the map the player wakes there, carried in from wherever they
    jacked in, to its flatlined node; before that, runs.dlg's narration
    plays where they are, then the location's return node."""
    if has(st, "note_place_clinic") and has(st, "lease_recovered"):
        if st.loc != "clinic":
            st = setf(setf(st, "flatline_carried"), "visited_clinic")
            st = st._replace(loc="clinic")
            seen_locations.add("clinic")
        return run_node(st, "flatlined")
    list(resolve(converse("runs", "flatlined", st)))   # narration only
    return run_node(st, locations[st.loc].get("returned", ""))


def win_spec(st, target):
    """A fight's win as the state stands (Game.win_spec): the first of its
    "variants" whose "when" holds, laid over it."""
    w = dict(ice[target].get("win", {}))
    for v in w.pop("variants", []):
        if all(has(st, t.lstrip("!")) != t.startswith("!") for t in v["when"].split()):
            w.update(v)
            break
    return w


def win(st, target):
    """Apply a won run's rewards, through any chain, then the location's
    return node. A fight is won only if the purchases held cover one of
    its proven winning sets; otherwise it is lost, traced (with the fine)
    or flatlined."""
    if not any(all(has(st, CATALOG[p][2]) for p in s) for s in WIN_SETS[target]):
        lost_fights.add(target)
        seen_flags.update(("was_traced", "was_flatlined"))   # Game.jack_out, for Steam
        traced = st._replace(money=max(0, st.money - TRACE_FINE))
        return run_node(traced, locations[traced.loc].get("returned", "")) + flatline(st)
    if target in REPEATABLE and st.money >= GRIND_CAP:
        # Grinding past the dearest thing in the game changes nothing.
        return run_node(st, locations[st.loc].get("returned", ""))
    job = None
    while target:
        seen_fights.add(target)
        spec = ice[target]
        w = win_spec(st, target)
        # Every win is recorded apart from its flag (Game.jack_out, chain_to).
        seen_flags.add("won_" + target)
        st = setf(st, "won_" + target)
        if w.get("flag"):
            seen_flags.add(w["flag"])
            st = setf(st, w["flag"])
        if w.get("item"):
            seen_flags.add("item_" + w["item"])
            st = setf(st, "item_" + w["item"])
        st = st._replace(money=st.money + int(w.get("money", 0)))
        if spec.get("pull"):
            seen_flags.add("program_" + spec["pull"])
            st = setf(st, "program_" + spec["pull"])
        job = JOB_OF_ICE.get(target)
        target = spec.get("next")
    # A job's run, won, is closed until the giver assigns the next (Game.jack_out).
    if job:
        st = finish_job(st, job)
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


def _successors(st):
    loc = locations[st.loc]
    for h in loc["hotspots"]:
        if not h["clickable"] or not present(st, h):
            continue
        for kind, nst in run_node(st, h["node"]):
            if nst != st or kind == "goal":
                yield h["id"], kind, nst


# successors() depends only on the state, and the searches along the
# random playthroughs revisit the same states many times over, so its
# results are kept, and dropped all at once past the cap. Coverage is
# recorded the first time; recording it again would change nothing.
SUCC_CACHE_MAX = 500_000
_succ_cache = {}


def successors(st):
    """Every state one hotspot click away: (hotspot clicked, kind, state)."""
    out = _succ_cache.get(st)
    if out is None:
        if len(_succ_cache) >= SUCC_CACHE_MAX:
            _succ_cache.clear()
        out = _succ_cache[st] = tuple(_successors(st))
        # Before the finale is won, the GOALS browser should always name
        # something to do.
        if not has(st, "sunny_beaten") and not goal_active(st):
            goalless.setdefault(st.flags, st)
    return out


def goal_active(st):
    """Whether some goal is shown and not yet completed (Game.goal_state)."""
    def holds(cond):
        return all(not has(st, t[1:]) if t.startswith("!") else has(st, t)
                   for t in cond.split())
    return any(any(holds(c) for c in g["show"]) and not any(holds(c) for c in g["done"])
               for g in goals)


# States proven to reach the ending: every state on a route a search has
# found. A later search that reaches one of them has found a route too.
GOOD = set()


def mark_good(parent, st):
    """Mark st and the states a search went through to reach it."""
    while st is not None:
        GOOD.add(st)
        st = parent[st][0] if parent.get(st) else None


def explore(verbose=False):
    start = arrive(State(START, 0, START_MONEY), START)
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


def states_to(parent, st):
    """The states on the way to st, from the search's start, st included."""
    out = [st]
    while parent.get(st):
        st = parent[st][0]
        out.append(st)
    return list(reversed(out))


def solve(start, budget, trail=None):
    """Best-first search from start toward the ending, most progress
    first. Returns (path, exhausted): path is the clicks to the ending, or
    to a state already proven to reach it (GOOD), or None; exhausted is
    True when every reachable state was searched, so a None path is a
    proven deadlock rather than a budget limit. A list given as trail
    receives the states along the path."""
    import heapq
    if start in GOOD:
        return [], True
    parent = {start: None}
    heap = [(-progress(start), -start.money, 0, start)]
    tick = 0
    while heap:
        _, _, _, st = heapq.heappop(heap)
        for hid, kind, nst in successors(st):
            step = f"{st.loc}:{hid}"
            if kind == "goal":
                mark_good(parent, st)
                if trail is not None:
                    trail.extend(states_to(parent, st))
                return path_to(parent, st) + [step], True
            if nst not in parent:
                parent[nst] = (st, step)
                if nst in GOOD:
                    mark_good(parent, nst)
                    if trail is not None:
                        trail.extend(states_to(parent, nst))
                    return path_to(parent, nst), True
                if len(parent) > budget:
                    return None, False
                tick += 1
                heapq.heappush(heap, (-progress(nst), -nst.money, tick, nst))
    return None, True


def seek(start, want, budget):
    """Best-first search, as solve does, for the nearest state that
    satisfies want(state). Returns (state, path), or (None, None) when no
    state within the budget does."""
    import heapq
    if want(start):
        return start, []
    parent = {start: None}
    heap = [(-progress(start), -start.money, 0, start)]
    tick = 0
    while heap:
        _, _, _, st = heapq.heappop(heap)
        for hid, kind, nst in successors(st):
            if kind == "goal" or nst in parent:
                continue
            parent[nst] = (st, f"{st.loc}:{hid}")
            if want(nst):
                return nst, path_to(parent, nst)
            if len(parent) > budget:
                return None, None
            tick += 1
            heapq.heappush(heap, (-progress(nst), -nst.money, tick, nst))
    return None, None


def explore(start, want, budget):
    """Breadth-first search for the nearest state that satisfies
    want(state), within budget states: what seek cannot find from late in
    the story, where most progress first means circling the ending rather
    than stepping back to a choice made differently."""
    import collections
    if want(start):
        return start
    seen = {start}
    queue = collections.deque([start])
    while queue:
        st = queue.popleft()
        for _, kind, nst in successors(st):
            if kind == "goal" or nst in seen:
                continue
            seen.add(nst)
            if want(nst):
                return nst
            if len(seen) > budget:
                return None
            queue.append(nst)
    return None


def walk(st, path, length, budget, rng):
    """One random playthrough from st: arbitrary choices (wasting money,
    handing items over, settling things early), checking every eighth
    click that the ending is still reachable. Returns (deadlocks,
    undecided, states checked); deadlocks and undecided are lists of
    (state, path)."""
    deadlocks, undecided, checked = [], [], set()
    for i in range(length):
        moves = [(hid, kind, nst) for hid, kind, nst in successors(st) if kind != "goal"]
        if not moves:
            break
        hid, _, nst = rng.choice(moves)
        path.append(f"{st.loc}:{hid}")
        st = nst
        if i % 8 == 7 and st not in checked:
            checked.add(st)
            route, exhausted = solve(st, budget)
            if route is None:
                (deadlocks if exhausted else undecided).append((st, list(path)))
                break
    return deadlocks, undecided, checked


# ------------------------------------------------------------------ workers
#
# The playthroughs are independent, so they run in worker processes, one
# per core by default (--jobs=N). Workers are forked after the first
# solve, so each starts with its routes (GOOD) and cached successors, and
# each returns the coverage it recorded. Every playthrough has its own
# seed, so the playthroughs are the same however many workers run them.

def coverage():
    return (seen_nodes, seen_fights, seen_flags, seen_locations, lost_fights,
            {(f, n): st for f, n, st in stuck}, unknown, goalless)


def merge_coverage(cov):
    nodes, fights, flags, locs, lost, stk, unk, gl = cov
    for key, val in gl.items():
        goalless.setdefault(key, val)
    seen_nodes.update(nodes)
    seen_fights.update(fights)
    seen_flags.update(flags)
    seen_locations.update(locs)
    lost_fights.update(lost)
    have = {(f, n) for f, n, _ in stuck}
    stuck.extend((f, n, st) for (f, n), st in stk.items() if (f, n) not in have)
    for key, val in unk.items():
        unknown.setdefault(key, val)


def walk_task(task):
    import random
    st, path, length, budget, seed = task
    return walk(st, list(path), length, budget, random.Random(seed)), coverage()


def seek_task(task):
    start, flag, budget = task
    return seek(start, lambda s: has(s, flag), budget), coverage()


def reach_task(task):
    """Search for a state whose conversation records key in a coverage set
    (the searches record coverage as they compute successors): best first
    from the first start with the whole budget, then breadth first from
    each later one with a thirtieth of it (what lies off a route is a few
    choices back from the right state on it), until one does."""
    starts, kind, key, budget = task
    seen = {"node": seen_nodes, "fight": seen_fights, "flag": seen_flags,
            "location": seen_locations}[kind]
    for i, start in enumerate(starts):
        if key in seen:
            break
        if i == 0:
            seek(start, lambda s: key in seen, budget)
        else:
            explore(start, lambda s: key in seen, max(20_000, budget // 30))
    return key in seen, coverage()


def run_tasks(fn, tasks):
    """fn over tasks, in worker processes; results in task order, with the
    workers' coverage merged into this process's."""
    if JOBS <= 1 or len(tasks) <= 1:
        return [fn(t)[0] for t in tasks]
    import multiprocessing
    out = []
    with multiprocessing.get_context("fork").Pool(min(JOBS, len(tasks))) as pool:
        for result, cov in pool.imap(fn, tasks):
            merge_coverage(cov)
            out.append(result)
    return out


def walks(tasks):
    """Run walk tasks. Returns (deadlocks, undecided, states checked)."""
    deadlocks, undecided, checked = [], [], set()
    for d, u, c in run_tasks(walk_task, tasks):
        deadlocks += d
        undecided += u
        checked |= c
    return deadlocks, undecided, len(checked)


def adversarial(count, length, budget, seed=1):
    """Random playthroughs from the start. Returns (deadlocks, undecided,
    states checked)."""
    start = arrive(State(START, 0, START_MONEY), START)[0][1]
    return walks([(start, [], length, budget, seed * 1_000_003 + w)
                  for w in range(count)])


def directed(count, length, budget, seed=2):
    """Random playthroughs from where each repeatable job's run is first
    assigned to each of its places (a state reached by best-first search),
    so every place is walked from however rarely random play gets there.
    Returns (deadlocks, undecided, states checked, places never assigned)."""
    start = arrive(State(START, 0, START_MONEY), START)[0][1]
    flags = [f"{job}_at_{loc}" for job, spec in jobs.items() for loc in spec["places"]]
    found = run_tasks(seek_task, [(start, flag, 2_000_000) for flag in flags])
    missing = [flag for flag, (st, _) in zip(flags, found) if st is None]
    tasks = [(st, path, length, budget, seed * 1_000_003 + i * count + w)
             for i, (st, path) in enumerate(found) if st is not None
             for w in range(count)]
    return (*walks(tasks), missing)


def reach_unreached(budget, route_states=()):
    """Search directly for every dialog node, fight, location, and item
    nothing has reached yet. Coverage would otherwise depend on how far
    the searches happened to wander, and each stops as soon as it meets a
    state proven to reach the ending. Each search starts at the beginning
    and, failing that, from states along the solver's route to the ending,
    latest first: content off that route late in the story (the civil
    registry, when the route gives the copy the name) can lie beyond what
    a search from the beginning covers, the money a player can hold
    multiplying the states, yet a few clicks from a state on the route."""
    start = arrive(State(START, 0, START_MONEY), START)[0][1]
    # Each route state, then the same with the money the parking job could
    # earn there (enough to buy everything the shops sell), where the
    # player has the job: content behind a purchase the route never made
    # (a winning set for a fight) is then a shopping trip away instead of
    # dozens of parking runs, which the simulator already holds anyone can
    # make.
    rich = sum(price for _, price, _, _ in CATALOG.values())
    route = list(route_states)[::-1]
    starts = ([start] + route
              + [st._replace(money=max(st.money, rich)) for st in route
                 if has(st, "juno_tickets")])
    tasks = ([(starts, "node", (f, n), budget) for f, ns in dialogs.items() for n in ns
              if (f, n) not in seen_nodes]
             + [(starts, "fight", t, budget) for t in ice if t not in seen_fights]
             + [(starts, "location", loc, budget) for loc in locations
                if loc not in seen_locations]
             + [(starts, "flag", "item_" + i, budget) for i in items
                if "item_" + i not in seen_flags]
             # Facts a story flag teaches (notes.json "when"); those a
             # conversation teaches come with its node. A fight's win can
             # set the flag on one branch only (name_back: the civil
             # registry won without giving the copy the name).
             + [(starts, "flag", n["when"], budget) for i, n in notes.items()
                if n.get("when") and n["when"] not in seen_flags
                and "note_" + i not in seen_flags]
             # Not the collections, computed from what the player owns
             # (Game.check_collections) and judged in report_coverage.
             + [(starts, "flag", f, budget) for a in achievements
                if not any(f in seen_flags for f in a["flags"]) for f in a["flags"]
                if not f.startswith("collected_")])
    run_tasks(reach_task, tasks)


def report_state(st, path):
    names = flag_names(st)
    print(f"  at {st.loc}, money {st.money}, holding "
          f"{[f for f in names if f.startswith('item_')]}")
    print("    after: " + " > ".join(path))
    print(f"    flags: {[f for f in names if not f.startswith('item_')]}")


def main():
    global JOBS
    verbose = "--verbose" in sys.argv
    if "--exhaustive" in sys.argv:
        return main_exhaustive(verbose)
    count = int(next((a.split("=")[1] for a in sys.argv if a.startswith("--walks=")), 300))
    JOBS = int(next((a.split("=")[1] for a in sys.argv if a.startswith("--jobs=")), JOBS))
    failed = False

    start = arrive(State(START, 0, START_MONEY), START)[0][1]
    route_states = []
    route, _ = solve(start, 2_000_000, route_states)
    if route is None:
        print("FAIL: the ending is unreachable")
        failed = True
    else:
        print(f"ok   ending reachable; a route of {len(route)} clicks")
        if verbose:
            print("     " + " > ".join(route))

    deadlocks, undecided, checked = adversarial(count, 160, 300_000)
    if deadlocks:
        failed = True
        print(f"FAIL: {len(deadlocks)} deadlocks found ({checked} states checked "
              f"along {count} adversarial playthroughs)")
        for st, path in deadlocks[:5]:
            report_state(st, path)
    else:
        print(f"ok   no deadlocks in {count} adversarial playthroughs "
              f"({checked} states checked)")
    if undecided:
        print(f"note: {len(undecided)} states too large to decide within the budget")
        for st, path in undecided[:3]:
            report_state(st, path)
    places = sum(len(spec["places"]) for spec in jobs.values())
    deadlocks, undecided, checked, missing = directed(10, 80, 300_000)
    if deadlocks:
        failed = True
        print(f"FAIL: {len(deadlocks)} deadlocks found walking from the job places "
              f"({checked} states checked)")
        for st, path in deadlocks[:5]:
            report_state(st, path)
    else:
        print(f"ok   no deadlocks in 10 playthroughs from each of {places - len(missing)} "
              f"job places ({checked} states checked)")
    if missing:
        print(f"note: job places never assigned: {', '.join(missing)}")
    if undecided:
        print(f"note: {len(undecided)} states from the job places too large to decide")
        for st, path in undecided[:3]:
            report_state(st, path)
    reach_unreached(2_000_000, route_states)
    report_coverage(failed)


def report_coverage(failed):
    if hidden_hotspots:
        failed = True
        print(f"FAIL: {len(hidden_hotspots)} hotspots are off screen or too small to click "
              "(screen rects from the regions files)")
        for h in hidden_hotspots:
            print(f"  {h}")
    else:
        print("ok   every hotspot is on screen")
    if stuck:
        failed = True
        for file, node, st in stuck[:5]:
            print(f"FAIL: conversation {file}.{node} cannot end (at {st.loc})")
    else:
        print("ok   every conversation can end")
    if unknown:
        failed = True
        print(f"FAIL: {len(unknown)} choices name something the player has not learned")
        for (cid, concept), (file, node, text, loc) in sorted(unknown.items()):
            print(f"  {file}.{node} ({cid}, at {loc}): \"{text}\" before learning {concept}")
    else:
        print("ok   every choice is known to the player")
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
    never = lost_fights - seen_fights
    if never:
        print(f"note: fights lost every time, for want of a winning deck: "
              f"{', '.join(sorted(never))}")
    else:
        print(f"ok   every fight was won with some deck ({len(lost_fights)} lost first "
              "for want of upgrades)")
    for label, xs in (("dialog nodes", [f"{f}.{n}" for f, n in unreached]),
                      ("fights", fights), ("locations", locs), ("items", item_ids),
                      ("notebook facts", note_ids)):
        if xs:
            print(f"note: unreached {label}: {', '.join(xs)}")
        else:
            print(f"ok   all {label} reachable")
    # The collections (Game.check_collections) are bought, with money the
    # parking job can always earn, and pulled, so they can be had once every
    # gate on what they need is reachable: a shop's opening flag (eras.json
    # shop_requires), a program level's or a deck part's requires, and
    # each pulled program.
    shop_gates = load(ROOT / "game" / "tests" / "eras.json").get("shop_requires", {})
    programs = load(DATA / "programs.json")
    sold = [p for p in programs if not programs[p].get("pulled")]

    def gated(sid, req=None):
        return {g for g in (shop_gates.get(sid), req) if g}
    program_gates = {g for sid, s in shops.items() if s.get("upgrades")
                     for p in sold for lv in programs[p]["levels"] for g in gated(sid, lv.get("requires"))}
    program_gates |= {g for sid, s in shops.items() for p in s.get("programs", []) for g in gated(sid)}
    # And every pull: each must be won from its ICE in some playthrough.
    # (Together, a player who fights every route rather than talking or
    # paying past one, and keeps the name, can have all of them.)
    program_gates |= {"program_" + p for p in programs if programs[p].get("pulled")}
    implant_gates = {g for part in shops.get("imai", {}).get("deck", [])
                     for g in gated("imai", part.get("requires"))}
    raiju_gates = {g for sid, s in shops.items() for part in s.get("deck", [])
                   if part["id"] == "raiju" for g in gated(sid, part.get("requires"))}
    for flag, gates in (("collected_programs", program_gates),
                        ("collected_implants", implant_gates),
                        ("collected_everything", program_gates | implant_gates | raiju_gates)):
        if gates <= taught:
            taught.add(flag)
    # An achievement no playthrough can earn is a broken promise on Steam.
    lost = [a["id"] for a in achievements if not any(f in taught for f in a["flags"])]
    if lost:
        failed = True
        print(f"FAIL: achievements no playthrough earns: {', '.join(lost)}")
    else:
        print(f"ok   all {len(achievements)} achievements can be earned")

    # A goal that never shows, or never completes, misleads the player. A
    # condition can hold if a playthrough sets each flag it needs (its
    # absences, "!flag", hold at the start).
    def possible(conds):
        return any(all(t in taught for t in c.split() if not t.startswith("!"))
                   for c in conds)
    broken = [g["id"] for g in goals if not possible(g["show"]) or not possible(g["done"])]
    if broken:
        failed = True
        print(f"FAIL: goals that can never be shown or completed: {', '.join(broken)}")
    else:
        print(f"ok   all {len(goals)} goals can be shown and completed")
    if goalless:
        failed = True
        print(f"FAIL: {len(goalless)} states before the finale have no active goal, e.g.:")
        for st in list(goalless.values())[:3]:
            print(f"  at {st.loc}: {flag_names(st)}")
    else:
        print("ok   every state before the finale has an active goal")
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
