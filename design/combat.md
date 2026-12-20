# Cyberspace combat

Status: the prototype rules are implemented (`game/scripts/combat.gd`).
Everything under "Proposed growth" is a draft for review, not built.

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

- A deck has **memory slots** (start: 4). Programs are loaded before
  jacking in, so choosing a loadout is part of planning a run. Upgrading
  the deck adds slots and cycles.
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

## Open questions for the user

- Is 3 cycles and about 6 rounds per fight the right length?
- Should runs chain several nodes (a dungeon of 3 to 5 encounters) or
  stay one encounter per jack-in?
- Randomness: currently only the LOCK target is random. More variety
  (random intents, card-draw-like loadouts) or keep it chess-like?
