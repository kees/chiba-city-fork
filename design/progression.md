# Progression

How the player learns things and opens up the city. The goal is a
small open world: most places are reachable from the start, and every
lead the story depends on has at least two sources, so players can
uncover the plot in different orders. Keep this file in step with the
dialog; it is the checklist for "can a player get stuck or forced down
one path?"

## Rules of thumb

- **Places are not locked; knowledge is.** The street map shows anything
  the player could see or walk to. A place appears only when it is
  genuinely unknown (the auction house is across town; nobody stumbles
  into it).
- **Every story lead has two or more sources.** A referral from one
  character is flavor and a shortcut, never the only way in.
- **Goals have more than one solution.** Money, combat, or a favor.
- **No flag name is shared by two different questions.** Prefix
  per-character question flags (`asked_tokiwa_copy`).

## Places

| Place | Reachable | How |
|---|---|---|
| Starlight 9F corridor | start | start location |
| The Faraday (B1) | start | hotel stairwell; its scratched arrow points there |
| Hoshikuzu Pachinko | start | street map (across the street) |
| Gonda's noodle stand | start | street map ("noodle cart under the expressway") |
| Mizuchi Auction House | `knows_auction` | street map, once known |

## Leads

| Flag | Meaning | Sources |
|---|---|---|
| `knows_second_wind` | the backup company and its bankruptcy | Kuroda ("the other one"); Gonda (the copy asked him about it); the housing registry's transfer record |
| `knows_auction` | lot 44 was sold at the Mizuchi auction house | Gonda; Kuroda (he lets the lot number slip); the housing registry's transfer record (after `lease_recovered`) |
| `knows_tokiwa` | Juno's referral to Tokiwa | Juno; optional (Tokiwa deals with anyone) |
| `knows_gonda` | Juno's referral to Gonda | Juno; optional (unlocks "Juno sent me") |
| `juno_job` | Juno wants proof about SUNNY | Juno, after asking about SUNNY |

## Goals and their solutions

| Goal | Solutions |
|---|---|
| Capsule lease (`lease_recovered`) | NetBooth run on the housing registry, any time |
| Money (`bank_recovered`, ¥3000 less Tokiwa's 30%) | Tokiwa's booth run on the Kawase ledger, any time after her offer |
| Programs | Tokiwa's shop (money); pulling from ICE broken while exposed |

The two Act 1 runs (housing, bank) can be done in either order, before
or after meeting Juno or Gonda.

## Act 2 entry

Act 2 begins in practice when the player reaches the auction house,
which needs `knows_auction` from any of its three sources. A player who
only fights (housing registry first) gets the lead from the lease
record; one who only talks gets it from Kuroda or Gonda.
