#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compile .dlg dialog scripts into JSON for the game.

Format (see design/dialog-format.md for the full description):

    # comment
    === node_name
    kuroda: Good evening. #id:hotel.3f9a1c
    : Narration has an empty speaker.
    * Choice text #id:hotel.77b0e2
        kuroda: Indented lines belong to the choice.
    * [flag] Choice shown only when flag is set
    * [!flag] Choice shown only when flag is clear
    if flag
        sunny: Conditional block.
    else
        sunny: Otherwise this.
    $ set flag
    $ clear flag
    $ money 200
    $ jack_in housing_registry
    -> other_node
    -> END

Every spoken line and choice needs a stable "#id:". Run "tag" to add
missing IDs to the source files in place; "build" refuses untagged lines
so IDs never change silently.
"""

import argparse
import json
import pathlib
import re
import secrets
import sys

ID_RE = re.compile(r"\s+#id:([A-Za-z0-9_.-]+)\s*$")
TOKEN_RE = re.compile(r"\{([A-Za-z_]+)\}")
PRONOUN_TOKENS = {
    "they", "them", "their", "theirs", "themself",
    "They", "Them", "Their", "Theirs", "Themself",
    "is", "was", "has", "s", "es",
}
# Tokens that contain the player's chosen name; voiced lines may not use
# them. {copy} is the copy's name, e.g. "Ren (2)".
PLAYER_TOKENS = {"name", "copy"}
INDENT = 4


class DialogError(Exception):
    pass


def needs_id(body):
    """True if a stripped line is something that carries a line ID."""
    if body.startswith("* "):
        return True
    if body.startswith(("===", "#", "$", "->", "if ", "else")) or body == "else":
        return False
    return ":" in body


def tag_file(path):
    """Add missing #id: tags to spoken lines and choices. Returns count."""
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")
    used = set(ID_RE.findall(text))
    prefix = path.stem
    added = 0
    for i, raw in enumerate(lines):
        body = raw.strip()
        if not body or not needs_id(body) or ID_RE.search(raw):
            continue
        while True:
            new_id = f"{prefix}.{secrets.token_hex(3)}"
            if new_id not in used:
                break
        used.add(new_id)
        lines[i] = raw.rstrip() + f" #id:{new_id}"
        added += 1
    if added:
        path.write_text("\n".join(lines), encoding="utf-8")
    return added


def tokens_of(text):
    toks = set(TOKEN_RE.findall(text))
    unknown = toks - PRONOUN_TOKENS - PLAYER_TOKENS - JOB_TOKENS
    return toks, unknown


def parse_condition(cond):
    cond = cond.strip()
    negate = cond.startswith("!")
    flag = cond[1:].strip() if negate else cond
    if flag.startswith("note_") and NOTES and flag[5:] not in NOTES:
        raise DialogError(f"condition [{cond}]: no such fact in game/data/notes.json")
    return {"flag": flag, "negate": negate}


def note_ids():
    path = pathlib.Path(__file__).resolve().parent.parent / "game" / "data" / "notes.json"
    return set(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else set()


NOTES = note_ids()


def job_tokens():
    """{job_ID} names where a repeatable job's run is assigned
    (game/data/jobs.json); it changes from run to run, so it is never
    voiced."""
    path = pathlib.Path(__file__).resolve().parent.parent / "game" / "data" / "jobs.json"
    return {"job_" + j for j in json.loads(path.read_text(encoding="utf-8"))} \
        if path.exists() else set()


JOB_TOKENS = job_tokens()


class Parser:
    def __init__(self, path, cast):
        self.path = path
        self.cast = cast
        self.lines = []
        for n, raw in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
            if not raw.strip() or raw.strip().startswith("#"):
                continue
            if "\t" in raw[: len(raw) - len(raw.lstrip())]:
                self.fail(n, "indent with spaces, not tabs")
            indent = len(raw) - len(raw.lstrip(" "))
            if indent % INDENT:
                self.fail(n, f"indent must be a multiple of {INDENT}")
            self.lines.append((n, indent // INDENT, raw.strip()))
        self.pos = 0
        self.ids = set()

    def fail(self, n, msg):
        raise DialogError(f"{self.path}:{n}: {msg}")

    def take_id(self, n, body):
        m = ID_RE.search(" " + body)
        if not m:
            self.fail(n, "missing #id: tag (run 'tools/dialog.py tag')")
        line_id = m.group(1)
        if line_id in self.ids:
            self.fail(n, f"duplicate id {line_id}")
        self.ids.add(line_id)
        return ID_RE.sub("", " " + body).strip(), line_id

    def check_text(self, n, text, speaker):
        toks, unknown = tokens_of(text)
        if unknown:
            self.fail(n, f"unknown tokens: {sorted(unknown)}")
        voiced = speaker and self.cast.get(speaker, {}).get("voice_description")
        if voiced and toks & PLAYER_TOKENS:
            self.fail(n, "voiced lines cannot contain {name}; "
                         "rephrase so the voice never says it")
        if voiced and toks & JOB_TOKENS:
            self.fail(n, "voiced lines cannot name a job's place ({job_ID}); "
                         "put it in narration")

    def parse(self):
        nodes = {}
        while self.pos < len(self.lines):
            n, depth, body = self.lines[self.pos]
            if depth != 0 or not body.startswith("=== "):
                self.fail(n, "expected '=== node_name' at top level")
            name = body[4:].strip()
            if name in nodes:
                self.fail(n, f"duplicate node {name}")
            self.pos += 1
            nodes[name] = self.block(0)
        for name, steps in nodes.items():
            self.check_gotos(steps, nodes)
        return nodes

    def check_gotos(self, steps, nodes):
        for s in steps:
            if s["type"] == "goto" and s["node"] != "END" and s["node"] not in nodes:
                raise DialogError(f"{self.path}: goto to unknown node {s['node']}")
            for key in ("body", "then", "else"):
                if key in s:
                    self.check_gotos(s[key], nodes)
            for opt in s.get("options", []):
                self.check_gotos(opt["body"], nodes)

    def block(self, depth):
        steps = []
        while self.pos < len(self.lines):
            n, d, body = self.lines[self.pos]
            if d < depth:
                break
            if d > depth:
                self.fail(n, "unexpected indent")
            if body.startswith("=== "):
                break
            self.pos += 1
            if body.startswith("* "):
                opt_text, line_id = self.take_id(n, body[2:])
                # Any number of leading [flag] / [!flag] conditions, all required.
                conds = []
                while m := re.match(r"\[(!?[A-Za-z0-9_]+)\]\s*(.*)", opt_text):
                    conds.append(parse_condition(m.group(1)))
                    opt_text = m.group(2)
                cond = conds or None
                self.check_text(n, opt_text, None)
                option = {"text": opt_text, "id": line_id, "cond": cond,
                          "body": self.block(depth + 1)}
                if steps and steps[-1]["type"] == "choice":
                    steps[-1]["options"].append(option)
                else:
                    steps.append({"type": "choice", "options": [option]})
            elif body.startswith("if "):
                step = {"type": "if", "cond": parse_condition(body[3:]),
                        "then": self.block(depth + 1), "else": []}
                if self.pos < len(self.lines):
                    n2, d2, b2 = self.lines[self.pos]
                    if d2 == depth and b2 == "else":
                        self.pos += 1
                        step["else"] = self.block(depth + 1)
                steps.append(step)
            elif body == "else":
                self.fail(n, "'else' without 'if'")
            elif body.startswith("$ "):
                parts = body[2:].split()
                if parts[0] == "note" and (len(parts) != 2 or parts[1] not in NOTES):
                    self.fail(n, f"'$ note' needs one id from game/data/notes.json: {body}")
                steps.append({"type": "cmd", "cmd": parts[0], "args": parts[1:]})
            elif body.startswith("->"):
                steps.append({"type": "goto", "node": body[2:].strip()})
            elif ":" in body:
                text, line_id = self.take_id(n, body)
                speaker, _, said = text.partition(":")
                speaker = speaker.strip()
                if speaker and speaker not in self.cast:
                    self.fail(n, f"unknown speaker '{speaker}' (add it to cast.json)")
                said = said.strip()
                self.check_text(n, said, speaker)
                steps.append({"type": "line", "speaker": speaker,
                              "text": said, "id": line_id})
            else:
                self.fail(n, f"cannot parse: {body}")
        return steps


def load_cast(path):
    return json.loads(path.read_text(encoding="utf-8"))["characters"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["tag", "build"])
    ap.add_argument("--src", default="assets/dialog")
    ap.add_argument("--out", default="game/data/dialog")
    args = ap.parse_args()
    src = pathlib.Path(args.src)
    files = sorted(src.glob("*.dlg"))
    cast = load_cast(src / "cast.json")
    try:
        if args.command == "tag":
            for f in files:
                added = tag_file(f)
                if added:
                    print(f"{f}: tagged {added} lines")
            return
        out = pathlib.Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        all_ids = {}
        for f in files:
            p = Parser(f, cast)
            nodes = p.parse()
            for i in p.ids:
                if i in all_ids:
                    raise DialogError(f"{f}: id {i} also used in {all_ids[i]}")
                all_ids[i] = f
            dest = out / (f.stem + ".json")
            dest.write_text(json.dumps({"nodes": nodes}, indent=1) + "\n",
                            encoding="utf-8")
            print(f"{f} -> {dest} ({len(nodes)} nodes, {len(p.ids)} lines)")
        (out / "cast.json").write_text(
            json.dumps({"characters": cast}, indent=1) + "\n", encoding="utf-8")
    except DialogError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
