#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Draw the game's puzzle dependency chart from its data.

Reads the compiled dialog (game/data/dialog/*.json), the street map, ICE,
shops, and items, and writes a Graphviz chart of how discoveries
(flags), items, money, places, and fights unlock each other.

    tools/depgraph.py OUT.dot

Then render it with `dot -Tsvg OUT.dot -o OUT.svg` (make graph does both).

What counts as a dependency: a flag, item, or money condition on the
dialog step (or its enclosing ifs and choices) that sets a flag, gives an
item, opens a shop, or starts a run. Negated conditions ("not yet done")
are not dependencies and are left out, and so are flags nothing ever
depends on (question bookkeeping like asked_*).

Limits: a guard clause counts only in the form "if !x: leave". Nested
negative guards that express "x or y" (the finale's "your name or no
name") are not drawn; check those in design/progression.md.
"""

import collections
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "game" / "data"

# Milestones that mark the act boundaries, for coloring.
ACT_MARKERS = [("lease_recovered", 1), ("knows_auction", 2), ("act2_done", 3)]
ACT_COLORS = {1: "#2f6f8f", 2: "#8f5a2f", 3: "#7a2f8f"}
KIND_STYLE = {
    "flag": 'shape=ellipse, style="filled", fillcolor="#eef3f7"',
    "item": 'shape=note, style="filled", fillcolor="#fff4d6"',
    "fact": 'shape=tab, style="filled", fillcolor="#dff3f7"',
    "fight": 'shape=hexagon, style="filled", fillcolor="#ffd9e2"',
    "place": 'shape=box, style="rounded,filled", fillcolor="#e3f5e1"',
    "shop": 'shape=box3d, style="filled", fillcolor="#f0e6ff"',
    "money": 'shape=doublecircle, style="filled", fillcolor="#fff0b3"',
    "and": 'shape=point, width=0.14, style="filled", fillcolor="black"',
    "or": 'shape=diamond, style="filled", fillcolor="#e8e8e8", fontsize=9',
    "end": 'shape=doubleoctagon, style="filled", fillcolor="#f2d6ff"',
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def cond_list(cond):
    """Positive conditions only, as flag names."""
    if cond is None:
        return []
    if isinstance(cond, list):
        out = []
        for c in cond:
            out += cond_list(c)
        return out
    return [] if cond["negate"] else [cond["flag"]]


class Graph:
    def __init__(self):
        self.nodes = {}                 # id -> (kind, label)
        self.edges = set()              # (src, dst, label)
        self.used = set()               # flags some condition depends on
        self.junctions = {}             # ((inputs), target) -> junction id

    def node(self, nid, kind, label=None):
        self.nodes.setdefault(nid, (kind, label or nid))

    def edge(self, src, dst, label=""):
        if src != dst:
            self.edges.add((src, dst, label))


def flag_node(g, flag):
    """Return the node id for a condition flag, creating it."""
    if flag.startswith("OR:"):
        # Any one of several flags: a diamond fed by each.
        g.node(flag, "or", "any of")
        for f in flag[3:].split("|"):
            src, label = flag_node(g, f)
            g.used.add(f)
            g.edge(src, flag, label)
        return (flag, "")
    if flag.startswith("money_"):
        g.node("money", "money", "money")
        return ("money", "\u00a5" + flag[6:])
    if flag.startswith("item_"):
        nid = flag
        g.node(nid, "item", items.get(flag[5:], {}).get("name", flag[5:]))
        return (nid, "")
    if flag.startswith("note_"):
        fact_node(g, flag[5:])
        return (flag, "")
    g.node(flag, "flag")
    return (flag, "")


def fact_node(g, fid):
    """A notebook fact, labeled with its title."""
    g.node("note_" + fid, "fact", notes.get(fid, {}).get("title", fid))
    return "note_" + fid


def ends(steps):
    """True if a block always leaves (ends with a jump)."""
    return bool(steps) and steps[-1]["type"] == "goto"


def walk(g, steps, conds, place, jumps):
    """Collect effects under the given positive conditions, treating guard
    clauses ("if !x: leave") as conditions on everything after them.
    Jumps to other nodes are queued in jumps as (node, conds)."""
    conds = list(conds)
    for s in steps:
        t = s["type"]
        if t == "if":
            walk(g, s["then"], conds + cond_list(s["cond"]), place, jumps)
            walk(g, s["else"], conds, place, jumps)
            c = s["cond"]
            if isinstance(c, dict) and c["negate"] and ends(s["then"]) and not s["else"]:
                conds.append(c["flag"])
            elif isinstance(c, dict) and c["negate"] and not s["else"] \
                    and len(s["then"]) == 1 and s["then"][0]["type"] == "if":
                # "if !a: if !b: leave" guards everything after on a or b.
                inner = s["then"][0]
                ic = inner["cond"]
                if isinstance(ic, dict) and ic["negate"] and ends(inner["then"]) \
                        and not inner["else"]:
                    conds.append("OR:" + "|".join(sorted([c["flag"], ic["flag"]])))
        elif t == "choice":
            for opt in s["options"]:
                walk(g, opt["body"], conds + cond_list(opt.get("cond")), place, jumps)
        elif t == "cmd":
            effect(g, s["cmd"], s["args"], conds, place)
        elif t == "goto":
            jumps.append((s["node"], frozenset(conds)))
            return


def walk_location(g, place, nodes, entries):
    """Walk a location's dialog from its entry nodes, following jumps.
    Each node is walked once per condition set, smallest sets first, and
    skipped when reached again under a superset of conditions it was
    already reached without (a menu returned to after a gated branch is
    not gated by it)."""
    import heapq
    reached = collections.defaultdict(list)
    queue = [(0, name, frozenset()) for name in entries if name in nodes]
    heapq.heapify(queue)
    while queue:
        _, name, conds = heapq.heappop(queue)
        if any(prev <= conds for prev in reached[name]):
            continue
        reached[name].append(conds)
        jumps = []
        walk(g, nodes[name], conds, place, jumps)
        for target, c in jumps:
            if target in nodes:
                heapq.heappush(queue, (len(c), target, c))


def effect(g, cmd, args, conds, place):
    target = None
    if cmd == "set":
        target = args[0]
        g.node(target, "flag")
    elif cmd == "give":
        target = "item_" + args[0]
        g.node(target, "item", items.get(args[0], {}).get("name", args[0]))
    elif cmd == "note":
        target = fact_node(g, args[0])
    elif cmd == "jack_in":
        target = "fight_" + args[0]
        # A chained run (the finale) continues into its "next" fights.
        fid, prev = args[0], None
        while fid:
            spec = ice.get(fid, {})
            nid = "fight_" + fid
            name = spec.get("name", fid).replace("{copy}", "THE COPY")
            g.node(nid, "fight", f"{name}\\n{spec.get('target', '')}")
            if prev:
                g.edge(prev, nid, "then")
            win = spec.get("win", {})
            # Every win sets won_TARGET (Game.jack_out); pruned unless read.
            g.node("won_" + fid, "flag")
            g.edge(nid, "won_" + fid)
            if win.get("flag"):
                g.node(win["flag"], "flag")
                g.edge(nid, win["flag"])
            if win.get("item"):
                iid = "item_" + win["item"]
                g.node(iid, "item", items.get(win["item"], {}).get("name", win["item"]))
                g.edge(nid, iid)
            if win.get("money"):
                g.node("money", "money", "money")
                g.edge(nid, "money", "\u00a5%d" % win["money"])
            prev, fid = nid, spec.get("next")
    elif cmd == "shop":
        target = "shop_" + args[0]
        g.node(target, "shop", shops.get(args[0], {}).get("name", args[0]))
    elif cmd == "money" and int(args[0]) > 0:
        g.node("money", "money", "money")
        g.edge("place_" + place, "money", "\u00a5" + args[0])
        return
    else:
        return
    # Everything one way of getting the target needs: the place, and the
    # conditions. Two or more needs meet at a junction dot (all of these);
    # separate junctions into the same target are alternatives.
    inputs = [("place_" + place, "")]
    for c in conds:
        inputs.append(flag_node(g, c))
        g.used.add(c)
    inputs = sorted(set(inputs))
    if len(inputs) == 1:
        g.edge(inputs[0][0], target, inputs[0][1])
        return
    key = (tuple(inputs), target)
    jid = g.junctions.setdefault(key, f"and_{len(g.junctions)}")
    g.node(jid, "and", "")
    for src, label in inputs:
        g.edge(src, jid, label)
    g.edge(jid, target)


def act_of(nid, preds, memo):
    """The highest act marker reachable backward from a node."""
    if nid in memo:
        return memo[nid]
    memo[nid] = 1
    best = 1
    for flag, act in ACT_MARKERS:
        if nid == flag:
            best = max(best, act)
    for p in preds.get(nid, ()):
        best = max(best, act_of(p, preds, memo))
    memo[nid] = best
    return best


def main():
    global items, ice, shops, notes
    items = load(DATA / "items.json")
    notes = load(DATA / "notes.json") if (DATA / "notes.json").exists() else {}
    ice = load(DATA / "ice.json")
    shops = load(DATA / "shops.json")
    mapdata = load(DATA / "map.json")
    g = Graph()
    # A fact taught by a story flag (notes.json "when") follows from it.
    # Facts nothing reads are pruned with the other dead ends.
    for fid, spec in notes.items():
        if spec.get("when"):
            src, label = flag_node(g, spec["when"])
            g.edge(src, fact_node(g, fid), label)

    # Places: every location with a dialog, and how the map reveals it.
    g.node("place_street", "place", "street map")
    g.node("lease_recovered", "flag")
    g.edge("lease_recovered", "place_street")
    g.used.add("lease_recovered")
    on_map = set()
    for p in mapdata["places"]:
        loc = p["location"]
        on_map.add(loc)
        g.node("place_" + loc, "place", p["label"])
        g.edge("place_street", "place_" + loc)
        if p.get("show_if"):
            src, _ = flag_node(g, p["show_if"])
            g.used.add(p["show_if"])
            g.edge(src, "place_" + loc)
    for f in sorted((DATA / "locations").glob("*.json")):
        if f.name.endswith((".regions.json", ".fx.json")):
            continue
        loc = f.stem
        spec = load(f)
        g.node("place_" + loc, "place", spec.get("name", loc).split(" \u00b7 ")[0])
        dialog = load(DATA / "dialog" / f"{spec['dialog']}.json")
        entries = [h["node"] for h in spec["hotspots"]]
        entries += [spec.get("intro", ""), spec.get("returned", "")]
        walk_location(g, loc, dialog["nodes"], entries)
    g.edge("place_hotel_corridor", "place_faraday")

    # Shops: what each sells that matters to progress.
    for sid, spec in shops.items():
        for it in spec.get("items", []):
            iid = "item_" + it["id"]
            g.node(iid, "item", items.get(it["id"], {}).get("name", it["id"]))
            g.edge("shop_" + sid, iid, "\u00a5%d" % it["price"])
            g.edge("money", "shop_" + sid)
            if it.get("show_if"):
                src, _ = flag_node(g, it["show_if"])
                g.used.add(it["show_if"])
                g.edge(src, iid)
        for part in spec.get("deck", []):
            if part.get("requires"):
                pid = "part_" + part["id"]
                g.node(pid, "item", part["label"].title())
                g.edge("shop_" + sid, pid, "\u00a5%d" % part["price"])
                src, _ = flag_node(g, part["requires"])
                g.used.add(part["requires"])
                g.edge(src, pid)

    # The epilogue reads outcome flags (game/scripts/ending.gd).
    ending_src = (ROOT / "game" / "scripts" / "ending.gd").read_text(encoding="utf-8")
    g.node("epilogue", "end", "EPILOGUE")
    for flag in sorted(set(re.findall(r'has_flag\("([a-z0-9_]+)"\)', ending_src))):
        g.node(flag, "flag")
        g.used.add(flag)
        g.edge(flag, "epilogue")

    # Keep what leads somewhere: drop flags (and junctions) with nothing
    # downstream, repeatedly, so a flag that only gates flavor (met_kuroda
    # gating a question that sets nothing useful) disappears too. Places,
    # fights, items, shops, money, and the epilogue always stay.
    keep = set(g.nodes)
    while True:
        out = collections.defaultdict(int)
        for a, b, _ in g.edges:
            if a in keep and b in keep:
                out[a] += 1
        drop = {n for n in keep if g.nodes[n][0] in ("flag", "and", "or") and out[n] == 0}
        if not drop:
            break
        keep -= drop
    edges = [(a, b, l) for a, b, l in g.edges if a in keep and b in keep]

    preds = collections.defaultdict(set)
    for a, b, _ in edges:
        preds[b].add(a)
    memo = {}

    out = ["digraph progression {",
           '  graph [rankdir=LR, splines=true, nodesep=0.25, ranksep=0.9, '
           'fontname="Helvetica", bgcolor="white", label="Chiba City Fork: puzzle dependency '
           'chart (generated by tools/depgraph.py)", labelloc=t, fontsize=22];',
           '  node [fontname="Helvetica", fontsize=11];',
           '  edge [fontname="Helvetica", fontsize=9, color="#555555", arrowsize=0.6];']
    for nid in sorted(keep):
        kind, label = g.nodes[nid]
        act = act_of(nid, preds, memo)
        out.append(f'  "{nid}" [label="{label}", {KIND_STYLE[kind]}, '
                   f'color="{ACT_COLORS[act]}", penwidth=2];')
    for a, b, l in sorted(edges):
        attrs = f' [label="{l}"]' if l else ""
        out.append(f'  "{a}" -> "{b}"{attrs};')
    legend = ['  subgraph cluster_legend { label="Legend"; fontsize=14; style=rounded;']
    for kind, style in KIND_STYLE.items():
        if kind == "and":
            legend.append('    "legend_and" [label="all of (junction);\\nseparate arrows '
                          'into a node: any of", shape=plaintext];')
            continue
        legend.append(f'    "legend_{kind}" [label="{kind}", {style}];')
    for act, color in ACT_COLORS.items():
        legend.append(f'    "legend_act{act}" [label="Act {act}", shape=box, color="{color}", '
                      f'penwidth=3];')
    legend.append("  }")
    out += legend
    out.append("}")
    pathlib.Path(sys.argv[1]).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(keep)} nodes, {len(edges)} edges -> {sys.argv[1]}")


if __name__ == "__main__":
    main()
