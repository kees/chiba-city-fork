# Cyberspace combat

Status: the rules are implemented in `game/scripts/combat.gd` and read
their numbers from `game/data/programs.json` and `game/data/ice.json`.
The user approved "Proposed growth" as the plan; it is being built in
stages. Built so far: deck memory and loadouts (the deck panel), program
levels, four purchasable programs sold with upgrades at Tokiwa's prize
window (`game/data/shops.json`), the bank ledger target, and pulling
programs from ICE. Not yet built: SUNNY's ICE, copy fights, and street
consequences of being traced.

**Pulling (built):** each ICE names one program it yields (`pull` in
`ice.json`). Breaking its core while it is exposed copies that program
to the player, unless already owned. The rule is deterministic, so a
player who wants the prize plans to PROBE on the final turn. The Tenancy
Warden yields EVICT (12 damage, 1 charge); KNOW-YOUR-CUSTOMER yields
FREEZE (the ICE skips its next action, 1 charge). Pulled programs have
`"pulled": true` in `programs.json` and are never sold.

`make test` runs scripted fights headlessly (`game/tests/combat_test.gd`)
and checks their outcomes; extend it whenever a target is added or
retuned.

## Data

`programs.json` maps each id to `size` (memory), `cost` (cycles),
optional `charges`, and `levels`, a list of parameter sets. Level keys:
`expose` (turns), `damage` (shell first), `core` and `shell` (SPIKE),
`shell_only`, `ward`, `heal`, `trace` (reduction), `decoy`, `worm` with
`turns`, `charges` (overrides), `price` (fence), and `desc`.

`ice.json` maps a target id to `name`, `target`, `family`, `shell`,
`core`, optional `trace_per_round`, a `pattern` of intents (keys `kind`,
`desc`, `damage`, `shell`, `trace`, `heal`, `lock`), and `win`: `body`
text (`{copy}` and `{money}` are filled in), `button`, and rewards
`flag` and `money`; `show_copy` puts the copy's portrait on the win
panel.

The starting deck is the TANUKI MK2: 8 memory, 3 cycles, 20 integrity,
exactly enough for the six starting programs. Anything bought later
forces a choice.

## Targets

| Target | ICE | Shell / core | Character |
|---|---|---|---|
| `housing_registry` | TENANCY WARDEN | 8 / 24 | Armored, hits hard on Evict |
| `bank_ledger` | KNOW-YOUR-CUSTOMER | 6 / 26 | Light damage, fast trace (12 a round plus intents) |

## Prototype rules (built)

- Each turn the player has **3 cycles** to spend on programs, then the
  ICE carries out the action it telegraphed last turn.
- The ICE has a **shell** (absorbs damage first) and a **core** (reach 0
  to win). The player has **integrity** (reach 0 and you are dumped out)
  and a **ward** that absorbs damage until the next turn.
- **Trace** rises 10 per round; at 100 you are traced and the run ends.
  At 70 a warning sounds.
- The ICE's next two actions are hidden until **PROBE** reveals them.
  PROBE also leaves the ICE **exposed** (+50% damage) through the end of
  your next turn.

| Program | Cost | Effect |
|---|---|---|
| PROBE | 1 | Reveal intents; expose the ICE |
| DRILL | 2 | 5 damage, shell first, excess into the core |
| SPIKE | 1 | 3 to the core, or 1 to the shell while any shell remains |
| MIRROR | 1 | +5 ward |
| PATCH | 2 | +6 integrity (2 charges) |
| GHOST | 1 | -20 trace (1 charge) |

The housing registry's Tenancy Warden (shell 8, core 24) cycles Audit (4
damage), Reinforce (+5 shell), Lock (2 damage and disables a program for
a turn), and Evict (8 damage). A scripted run wins on round 6 with 2 of
20 integrity left, which is the intended tension for a first fight.

## Proposed growth

### The deck

- A deck has **memory** (built: the starting deck has 8). Programs are
  loaded before jacking in, so choosing a loadout is part of planning a
  run. Upgrading the deck adds memory and cycles.
- Programs are bought from the fence, earned from jobs, or **pulled from
  beaten ICE** (a chance to copy one of its abilities), which gives a
  reason to probe and to fight optional nodes.
- Programs have levels (DRILL II: 7 damage) rather than many near-copies.

### ICE families

Each corporation's ICE reflects how it thinks, so players learn to read
a target.

- **Registries (city bureaucracy):** slow, armored, predictable. Big
  shells, simple cycles, punishing if ignored (Evict).
- **Banks:** fast trace. They do little damage but raise trace each
  turn; GHOST and speed matter.
- **SUNNY's support tiers:**
  - *Chatbot*: weak, but "deflects" (redirects your next program).
  - *Escalation*: copies the last program you used and uses it on you.
  - *Retention*: does no damage; it raises trace and blocks JACK OUT
    ("Before you go, can I offer you..."). Beat it or be kept forever.
  - *Legal*: locks programs for several turns ("terms of service").
- **The copy (boss fights):** uses your own loadout from 14 months ago
  and predicts your habits: it counters the program you used most in
  earlier fights. Programs acquired during the game are the answer.

### Consequences on the street

- Being traced is not game over: it sends Kuroda (or worse) to your
  location, costs money, or closes a shop to you for a while.
- Flatlining costs integrity outside cyberspace too: a clinic visit, or
  a temporary skill penalty.

## Decisions (2026-12-20)

- **Length:** 3 cycles per turn and about 6 rounds per fight.
- **Structure:** one encounter per jack-in; no chained dungeons.
- **Randomness:** mostly deterministic and chess-like. ICE follow fixed
  patterns that PROBE reveals; only narrow choices (such as which
  program LOCK disables) are random.
- **Growth:** the "Proposed growth" plan above is the direction.
