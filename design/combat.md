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
`"pulled": true` in `programs.json` and are never sold to the player,
only bought from it and sold back (`resale.json`). ECHO replays the
previous program of the turn for free and without spending that
program's charges (user, 2026-12-22), so EVICT then ECHO hits twice.

**Lasting effects** (`Combat.active`): while a program's effect is still
in play (PROBE's exposure, MIRROR's ward, DECOY, WORM, a reflection, a
freeze), its button in cyberspace wears a cyan border and reads ACTIVE.
The prize window lists each program's memory and cycles per run.

`make test` checks each ICE's rule headlessly (`game/tests/combat_test.gd`),
has every era's typical purchases win its fights with competent play,
and has the starting deck lose every fight after the opening; extend it
whenever a target is added or retuned. `make difficulty` measures every
fight in depth (see "Difficulty by progression").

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
`flag`, `money`, and `item`; `show_copy` puts the copy's portrait on the
win panel. `variants` lists overrides of those keys, each with a `when`
(flags as a scene effect's `when` has them): the first that holds when the
run is won applies (`Game.win_spec`). They fit a run whose goal another
route already met: its text says so, and a `flag` of `""` sets nothing
where the usual flag would undo a choice (the civil registry, once the
copy keeps the name). Every win also sets `won_TARGET`, which closes a
run apart from its reward flag (the dialog gates on it), and the
cyberspace test action `win` breaks the ICE at once to show the win
panel. `make difficulty` ignores `win`, which no fight reads.

The starting deck is the TANUKI MK2: 8 memory, 3 cycles, 20 integrity,
exactly enough for the six starting programs. Anything bought later
forces a choice.

The RAIJU PROTO-1 (user, 2026-12-22) replaces it: +2 memory and +1
cycle over the TANUKI, but it leaks: the trace climbs 3 more every
round, on top of the ICE's own rate (the deck's `leak`, added to
`trace_per_round` by `Combat.new`; user, 2026-12-22, chosen over a 10%
head start as more on the nose; 5 until 2026-12-25, halved, rounded up,
for some room in the fights that need its cycle). Accepting the Director's job installs
it (`$ install raiju`, Kuroda's lanyard); anyone else can buy it at
Tokiwa's prize window for 4,000 yen once the Director has called
(`director_called`). It is a deck part with a `name` in `shops.json`,
so parts already installed move over. `make test` checks that each
era's purchases plus the RAIJU still win from act2_mid on (the leak
never costs a win) and that the RAIJU alone loses.

Cyberspace shows how fast the trace climbs on its own beside it, leak
included: "TRACE 30% (+13 / round)".

## Targets

| Target | ICE | Shell / core | Character |
|---|---|---|---|
| `housing_registry` | TENANCY WARDEN | 8 / 22 | Armored, hits hardest on Evict |
| `bank_ledger` | KNOW-YOUR-CUSTOMER | 10 / 53 | Light damage, fast trace (12 a round plus 7 a round from intents) |
| `parking_authority` | CITATION | 6 / 18 | Juno's repeatable job: weak enough for the starting deck, ¥250 a run |

Every target's numbers, in story order, are in "Difficulty by
progression" below.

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

The housing registry's Tenancy Warden (shell 8, core 22) cycles Audit (3
damage), Lock (2 damage and disables a program for a turn, so the
tutorial's lock hint shows on round 3), Reinforce (+5 shell), and Evict
(6 damage). Competent play wins on round 4 or 5 with about half the
integrity left; autopilot still wins, on round 5 with 9 left.

## Difficulty by progression

Direction (user, 2026-12-21): no dynamic scaling. Difficulty is literal
progression, fixed numbers in `ice.json`: later ICE is harder than
earlier ICE for the same deck. Upgrades are required (user, same day:
"i want fights to be a challenge, and should be impossible without
upgrades"): from the bank on, the starting deck loses every fight, and
the player has to buy their way forward. Juno's parking tickets
(`parking_authority`, ¥250 a run, free to start; `design/progression.md`)
make sure money for an upgrade can always be earned, so no purchase or
fine can strand a player.

Every ICE is measured with three decks, all of them the starting deck
plus purchases (pulled programs and the copy's parting gifts never
count, so they only make fights easier than measured):

- **Starting deck:** 3 cycles, 20 integrity, 8 memory, the six starting
  programs at level 1. It must win the opening (the housing registry and
  SUNNY's tier one, before the player has money) and the parking job,
  and lose everything else.
- **Typical purchases** of the era (`game/tests/eras.json`): what a
  player who does the paying jobs and spends the money on the basics has
  bought by then. Competent play should win in about six to eight rounds
  with the outcome in doubt (little integrity or trace to spare), and
  autopilot should lose.
- **The previous era's purchases**, for comparison: from the bank to mid
  Act 2 they lose too, so each era asks for new purchases; later, a
  perfect player can sometimes win with them (see below).

`make difficulty` (`tools/difficulty.py`, one Godot per target running
`game/tests/difficulty_test.gd`; policies in `game/tests/difficulty.gd`)
plays each with three policies: autopilot (DRILL and SPIKE, PATCH when
low, never PROBE or MIRROR), competent (the best position one turn
ahead), and best (a beam search over the whole fight; a win it finds
proves the deck can win). Every policy but autopilot picks the best
loadout for the fight. Then it searches down from the typical purchases,
and from everything sold without a license or a clinic record, dropping
purchases while the beam search still wins, for the cheapest winning
sets. It writes `game/tests/difficulty.json`, which `tools/simulate.py`
reads: the simulator tracks what the player buys and wins a fight only
with a proven winning set, so a required fight nobody can afford fails
the simulation. It fails itself if the starting deck wins a fight after
the opening, loses one it must win, or if no set within the era's budget
wins a required fight; it refuses results older than `ice.json`,
`programs.json`, `shops.json`, `combat.gd`, or `eras.json`.

### Eras

Money is what a player who does every paying job has earned before the
era's fights, not counting the parking job, before booth fees (200 yen a
run) and what the story itself charges. Each era's purchases include the
last era's.

| Era | Targets, in story order | Money by then | Typical purchases (total) |
|---|---|---|---|
| Opening (floor 9 and the Faraday) | `parking_authority` (Juno's tickets, the usual first run and so the tutorial; it pays the booth's 200), `housing_registry`, `sunny_support` (Juno's job) | none (the parking job earns the booth's 200) | none |
| Act 1 (street open) | `bank_ledger` | ¥2,500 (Juno's 2,000 for tier 1, Tokiwa's 500) | DRILL II, SPIKE II (¥1,600) |
| Early Act 2 | `sunny_escalation`, `licensing_bureau`, `mizuchi_ledger` | ¥4,800 (the bank's 3,000 less Tokiwa's 900) | + MIRROR II, PATCH II, DECOY (¥3,900) |
| Mid Act 2 | `customs_ledger`, `claims_ledger`, `laundry_node`, `clinic_network` | ¥7,800 (Juno's 3,000 for tier 2) | + DRILL III, SPIKE III, licensed (¥6,800) |
| Late Act 2 | `sunny_retention`, `copy_duel` | ¥9,300 (the laundry's 1,500) | + memory expansion, GHOST II (¥9,300) |
| Legal (after Retention) | `sunny_legal` | ¥13,300 (Juno's 4,000 for tier 3) | + the RAIJU (¥13,300) |
| Act 3 | `civil_registry`, the finale chain (`kcf_sandbox`, `kcf_core`, `sunny_core`) | ¥18,600 (Juno's 5,000 for tier 4, Gonda's 300) | + SCRUB (¥14,400) |

Legal and the finale need a fourth cycle (user, 2026-12-24; eras.json
`fourth_cycle`), from either route: the RAIJU (cheap once the Director
has called, but leaky) or Dr. Imai's cycle splitter (clean, behind the
clinic record and the license). Their deflects ("your next program does
nothing": Legal's terms and arbitration; SUNNY's greeting, "Did you
mean...?", and hold) cost a three-cycle deck a third of its turn, while
a four-cycle deck feeds them a one-cycle program and still does three
cycles' work. `make difficulty` searches each fight a fourth time, down
from the typical purchases with the cycle splitter in the RAIJU's place,
and fails if a winning set has neither route, if either never wins, or
if three-cycle purchases from the previous era win; `make test` checks
competent play wins with the cycle splitter and loses with three
cycles. With its leak at 3, the typical RAIJU decks win both with some
room for best play (the finale at full integrity and trace 74), though
the one-turn competent policy still ends them near the edge.

Required fights (no other way past them): the housing registry, the copy,
the civil registry (unless the copy keeps the name, a choice that cannot
be undone), and the finale. The laundry is no longer required: a player
without the copy's invitation can grind the maintenance badge's ¥4,000.
The neural buffer and the cycle splitter are in no typical deck; the
cheapest-set search may still pick them.

### Shops

No purchase can lock a player out of another: nothing is exclusive,
nothing runs out but one-time deck parts, a program that does not fit
the memory is still owned and can be loaded from the deck panel, and
upgrades go level by level. The gates are story ones: level III needs
the operator license (the licensing bureau), and Dr. Imai's implants
need the clinic record (the clinic network). With the parking job, a
player who spends everything (the extension fee, the VIP room, booth
fees, trace fines) can always earn it back.

### Measured (2026-12-21; SUNNY's tiers, the civil registry, and the finale 2026-12-24)

Rounds to win (r), integrity left (i), trace at the end (t), from `make
difficulty`. The typical purchases' competent result is the experience
to tune for; autopilot shows how hard a fight punishes not reading the
ICE; the cheapest winning set is the floor for a perfect player who
knows the pattern.

| Target | Shell / core / trace | Starting deck | Previous era | Typical: autopilot | Typical: competent | Cheapest winning purchases |
|---|---|---|---|---|---|---|
| `housing_registry` | 8 / 22 / 10 | r5 i20 | - | r5 i9 | r5 i12 | none |
| `sunny_support` | 8 / 26 / 8 | r6 i20 | - | r5 i10 | r5 i15 | none |
| `parking_authority` | 6 / 18 / 8 | r3 i20 | - | r3 i17 | r4 i18 | none |
| `bank_ledger` | 10 / 53 / 12 | traced | - | traced | r6 i13 t82 | ¥700: SPIKE II |
| `sunny_escalation` | 19 / 60 / 12 (REFER 32) | flatlined | flatlined | flatlined | r8 i12 t84 | ¥3,000: DRILL II, SPIKE II, MIRROR II, PATCH II |
| `licensing_bureau` | 21 / 83 / 16 | flatlined | flatlined | flatlined | r7 i20 t96 | ¥2,200: DRILL II, SPIKE II, MIRROR II |
| `mizuchi_ledger` | 19 / 58 / 10 | flatlined | flatlined | flatlined | r8 i13 t90 | ¥2,200: DRILL II, SPIKE II, MIRROR II |
| `customs_ledger` | 24 / 60 / 14 | flatlined | traced | flatlined | r7 i14 t94 | ¥3,800: DRILL II, SPIKE III, DECOY |
| `claims_ledger` | 23 / 74 / 8 | flatlined | r10 i16 | flatlined | r8 i12 t76 | ¥1,600: DRILL II, SPIKE II |
| `laundry_node` | 19 / 60 / 14 | flatlined | traced | traced | r7 i6 t90 | ¥2,600: DRILL II, SPIKE II, GHOST II |
| `clinic_network` | 19 / 60 / 14 | flatlined | r8 i10 | flatlined | r7 i20 t90 | ¥2,200: DRILL II, SPIKE II, MIRROR II |
| `sunny_retention` | 18 / 72 / 14 | traced | r6 t86 | traced | r7 t80 | ¥3,900: DRILL II, SPIKE III, GHOST II |
| `sunny_legal` | 20 / 74 / 12 (two deflects) | flatlined | flatlined | flatlined | r6 i2 t91 (RAIJU; best play r7 i11 t94); r6 t76 (cycle splitter) | ¥8,400: the RAIJU, SPIKE III, MIRROR II, DECOY; ¥10,000 with the cycle splitter |
| `copy_duel` | 17 / 74 / 16 | flatlined | r8 i14 | flatlined | r8 i8 t92 | ¥3,800: DRILL III, SPIKE II, MIRROR II |
| `civil_registry` | 23 / 72 / 12 | traced | r6 i20 | r7 i2 (with the RAIJU) | r7 i11 t54 | ¥4,000: DRILL II, SPIKE II, DECOY, memory (three cycles) |
| finale chain | 17 / 60 / 10, 17 / 65 / 10 (RESOLVE 16), 22 / 96 / 11 (three deflects) | traced | r17 i20 (with the RAIJU) | flatlined | r15 i2 t94 (RAIJU; best play r15 i20 t74); r15 t76 (cycle splitter) | ¥5,900: the cycle splitter, DRILL II (25 rounds); ¥7,500 with the RAIJU |

What the numbers mean:

- The starting deck wins the opening and the parking job and loses
  everything from the bank on, beam search included.
- Competent play with the typical purchases takes six to nine rounds
  from the bank on and ends with little to spare: trace in the 80s and
  90s, or a third of the integrity left. The finale chain ends a
  competent player with the RAIJU on 2 of 20 and trace at 94; best play
  with the same deck keeps all 20 and ends at 74.
- SUNNY's tiers rise in turn: the cheapest winning purchases go ¥3,000,
  ¥3,900, then ¥9,000 for Legal, which, like the finale, needs a fourth
  cycle (see "Eras"), and Juno pays ¥2,000, ¥3,000, ¥4,000, and ¥5,000.
- Autopilot loses every fight from the bank on, but the civil registry
  with Act 3's RAIJU (round 7, 2 integrity left): a fourth cycle makes a
  three-cycle fight easier, as an upgrade should. Raising its core
  until autopilot lost (to 77) made its cheapest winning set need GHOST
  II too, which only the more deliberate players have, so it stays.
- From the bank to mid Act 2, the previous era's purchases lose too (but
  the REPOSSESSOR and TRIAGE, which a perfect player can win with early
  Act 2's). After the licensed tiers the shops sell nothing that
  changes a deck much, so a perfect player can win the late fights with
  mid Act 2's purchases; they are still harder than the early fights
  for the same deck.
- The cheapest winning sets are what perfect play with full knowledge
  of the pattern needs, and take long, close fights (the finale's ¥5,900
  set needs 25 rounds). Every required fight's set is well inside its
  era's budget.
- The big hits (SUNNY tier two's REFER 32, the examiner's failing grade
  22, SUNNY's RESOLVE 23) are what make MIRROR II, PATCH II, and DECOY
  necessary.
- Seizing ICE take the costliest program. For the starting deck that is
  DRILL, which strands a player facing shell, so the seizing ICE do not
  regrow shell (the REPOSSESSOR's and REGISTRAR's appraisals and records
  heal the core instead), and CUSTOMER FUTURES seizes last in its
  pattern.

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
- Flatlining (built, user, 2026-12-23): once Imai's clinic is on the map
  (`note_place_clinic`), a flatlined player wakes in its teal chair,
  carried there from wherever they jacked in, and has to walk back
  (`clinic.dlg`, `flatlined`); before that, they come to on the floor
  where they jacked in, beside their deck in pieces (`runs.dlg`). No
  money changes hands, and jacking out stays free, so retreating before
  integrity or trace runs out is the safe move.
- Losing any part of the finale's chain, either way, restarts it from
  the sandbox at full integrity: no checkpoint between its three parts,
  because the challenge matters (user, 2026-12-23).

## Decisions (2026-12-20)

- **Length:** 3 cycles per turn and about 6 rounds per fight.
- **Structure:** one encounter per jack-in; no chained dungeons.
- **Randomness:** mostly deterministic and chess-like. ICE follow fixed
  patterns that PROBE reveals; only narrow choices (such as which
  program LOCK disables) are random.
- **Growth:** the "Proposed growth" plan above is the direction.
