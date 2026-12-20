# Progression

How the player learns things and opens up the city. The goal is a
small open world: most places are reachable from the start, and every
lead the story depends on has at least two sources, so players can
uncover the plot in different orders. Keep this file in step with the
dialog; it is the checklist for "can a player get stuck or forced down
one path?"

## Shape (user direction, 2026-12-20)

1. **Teach first.** The opening introduces one mechanic at a time,
   inside the plot. Floor 9 and the Faraday only, because SUNNY's street
   door opens for residents: hotspots and narration (the corridor),
   conversation and choices (SUNNY at the door), a goal and a hint
   (Kuroda), a safe hub (the Faraday). The NetBooth run on the housing
   registry is the combat tutorial, with hints that follow the fight.
   Winning it returns the lease and opens the street.
2. **Then branch.** With the street open, the pachinko parlor, the noodle
   stand, and the Faraday can be visited in any order. Each introduces
   its own mechanic: money and the shop (Tokiwa), the deck loadout (the
   first purchase that does not fit), gathering information (Gonda),
   and a side job (Juno and SUNNY's ICE).
3. **Then combine.** Later paths open only when the player has gathered
   the right pieces: knowledge (flags), items (the ITEMS panel), money,
   and combat. The auction house is the first such gate; later ones
   follow the same pattern.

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
| The street map | `lease_recovered` | SUNNY's street door opens for residents |
| Hoshikuzu Pachinko | street | street map (across the street) |
| Gonda's noodle stand | street | street map ("noodle cart under the expressway") |
| Mizuchi Auction House | `knows_auction` | street map, once known |
| Harbor Customs | `knows_harbor` | not built yet (the lot 44 file points there) |

## Items

Held items are flags named `item_<id>` (`game/data/items.json`); the
dialog gives them with `$ give ID` and takes them with `$ take ID`, and
conditions test them like any flag. `[money_1500]` tests for at least
1500 yen. The pause menu's ITEMS panel lists what the player holds.

| Item | Sources |
|---|---|
| `kuroda_card` | Kuroda, once the player knows about the auction |
| `bidder_paddle` | Tokiwa's shop (800 yen), once the player knows about the auction |
| `lot44_file` | the auction records, by fee or by a run on Mizuchi's ledger |
| `sunny_archive` | winning the run on SUNNY's tier one |

## The auction house gate

The lot 44 file (which reveals the buyer, the delivery to Harbor
Customs, and that the copy asked for the file first) needs:

- **the lead:** `knows_auction` (Gonda, Kuroda, or the lease record), and
- **access:** Kuroda's card (talk) or bidder paddle 88 (money), and
- **the file itself:** the 1500 yen records fee (money) or a run on
  Mizuchi's APPRAISER from the catalog terminal (combat; the paddle
  doubles as the terminal's login, or Ebara points the player to it).

So a talker, a spender, and a fighter each have a way through, and most
players will mix them.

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
