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
   (Kuroda, who waits in the hallway once the hatch has turned the
   player away, `kuroda_here`: once SUNNY has said the lease went to the
   other one at 3:12 this morning, `note_copy_lease`, and not merely
   after a talk with SUNNY; or he arrives with the lease if the player
   wins it back without trying the hatch), a safe hub (the Faraday,
   where Juno explains SUNNY to a player who has not met it, and talks
   about working for it to one who has, `met_sunny`). The NetBooth run on the housing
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
- **A choice names only what the player has learned.** The player cannot
  ask about the copy, Kuroda, lot 44, or the extension fee before
  someone mentions them; gate the choice on the flag or fact that
  teaches it. `tools/simulate.py` checks every visible choice against
  its `KNOWLEDGE` table (concept, text pattern, teaching flags).

## Places

| Place | Reachable | How |
|---|---|---|
| Starlight 9F corridor | start | start location |
| The Faraday (B1) | start | hotel stairwell; its scratched arrow points there |
| The street map | `lease_recovered` | SUNNY's street door opens for residents |
| Hoshikuzu Pachinko | street | street map (across the street) |
| Gonda's noodle stand | street | street map ("noodle cart under the expressway") |
| Mizuchi Auction House | `knows_auction` | street map, once known |
| Harbor Customs | `knows_harbor` | street map, from the lot 44 file |
| Encore karaoke | `knows_encore` | street map, from Gonda or Tokiwa |
| Repossession depot | `kuroda_left` | street map, once Kuroda leaves the corridor for it (after the lease, with his card or the lot 44 file), so he is never in two places |
| Kanshin call center | `knows_callcenter` | street map, from Juno or the hotel's vending machine |
| Dr. Imai's clinic | `knows_clinic` | street map, from Tokiwa or Juno |
| Makuhari data center | `knows_datacenter` | street map, from the harbor manifest or the Encore laundry |

## Items

Held items are flags named `item_<id>` (`game/data/items.json`); the
dialog gives them with `$ give ID` and takes them with `$ take ID`, and
conditions test them like any flag. `[money_1500]` tests for at least
1500 yen. The pause menu's ITEMS panel lists what the player holds.

| Item | Sources |
|---|---|
| `kuroda_card` | Kuroda, once the player knows the lot's number (`lot44_explained`, from Gonda) |
| `bidder_paddle` | Tokiwa's shop (1300 yen, close to the records fee it stands in for), once the player knows about the auction |
| `lot44_file` | the auction records, by fee or by a run on Mizuchi's ledger |
| `sunny_archive` | winning the run on SUNNY's tier one |

## The auction house gate

The lot 44 file (which reveals the buyer, the delivery to Harbor
Customs, and that the copy asked for the file first) needs:

- **the lead:** `knows_auction` (Gonda, Kuroda, or the lease record, which
  say only that the backups were sold at auction), and the lot's number
  (`lot44_explained`; user, 2026-12-23: only Gonda names it; Ebara files
  people by lot number and says so, and the auction's plaque boasts of
  the record sale without one), and
- **access:** Kuroda's card (talk) or bidder paddle 88 (money), and
- **the file itself:** the 1500 yen records fee (money) or a run on
  Mizuchi's APPRAISER from the catalog terminal (combat; the paddle
  doubles as the terminal's login, or Ebara points the player to it, and
  the fee's receipt is a login too). The run stays open after the fee
  until it is won (`won_mizuchi_ledger`), and then the win says the file
  matches the printout. So does every run whose goal another route met:
  the customs run after Fuse reads the manifest, the claims run after
  Kuroda withdraws the claim (it opens nothing), and the civil registry
  after the copy keeps the name (it changes nothing; user, 2026-12-27).

So a talker, a spender, and a fighter each have a way through, and most
players will mix them.

## The harbor gate (thread A)

Manifest 7713 at Harbor Customs, warehouse 6 (`knows_harbor`, from the
lot 44 file, which names the manifest; a shipping number has nothing to
do with the auction lot's) needs:

- **a reason to be there:** the operator license (`license_recovered`,
  the licensing bureau run) or Tokiwa's forged inspection order (1200
  yen, once the harbor is known), and
- **the manifest:** asked for, Fuse refuses and mentions stamps, which
  opens the yard's SUNNY kiosk to the customs ledger (`kiosk_hint`;
  nothing points at the kiosk, which stands in the yard to be found,
  user, 2026-12-24). Then Mizuchi's SOLD AS IS stamp for his collection
  (Ebara gives it away only once the player has asked Fuse about his
  stamps, `asked_fuse_stamps`, and heard that the best ones say SOLD) or
  a run on the customs INSPECTOR through the kiosk.
  Because every player is refused first, both routes are always on
  offer, and the kiosk can take Juno's parking runs. A player who took
  the kiosk's route can still give Fuse the stamp, as a gift: he repays
  it with the copy's visit three weeks ago, asking whether the shipment
  could be recalled (`fuse_gift`, the note `copy_recall`).

It reveals Kanshin Customer Futures (`knows_kcf`, Act 3) and the data
center (`knows_datacenter`).

## The Encore gate (thread C)

Encore (`knows_encore`, from Gonda's question about the copy's money or
Tokiwa's about what it bought) hides the laundering node behind its back
room, opened by singing "Last Ferry" right (all three lines; after a
miss Mama says which lines were right and nudges toward the others;
retries allowed), Gonda's old police ID (Gonda lends it with the
lead), or the VIP room (2000 yen). The run on LAUNDRY reveals the data
center a second way, the copy's contact handle, and pays 1500 yen.

## The depot (thread D)

The Mizuchi Repossession Depot is where the claim on the player is
settled. It opens on the map once Kuroda leaves the Starlight's
corridor for it (`kuroda_left`): at the end of a talk with him after
the lease is back, once the player holds his card or the lot 44 file
and has asked him where to find him (`asked_kuroda_where`); until then
he stays, so his card is never out of reach, the player always knows
where he went, and he is never in two places. Three ways to settle it:

- **Void it:** a run on the REPOSSESSOR (claims ledger, from Kuroda's
  terminal while he makes tea) opens the claim (`claim_opened`); it holds
  only with the lot 44 file as evidence (`claim_voided`).
- **Persuade Kuroda:** the lot 44 file, the auction's request log
  (`copy_was_here`, read in the file), and Gonda's word (`gonda_vouch`,
  asked once Kuroda has explained the claim) make him withdraw it
  (`kuroda_convinced`).
- **Stall:** 3000 yen buys "pending further review" (`claim_stalled`),
  which does not end it.

Kuroda's ending in Act 3 depends on which (`design/plot-plan.md`).

## The clinic (thread B)

Dr. Imai's clinic (`knows_clinic`, from Tokiwa or Juno) will not install
anything in a patient whose medical record names someone else. A run on
the clinic network's TRIAGE (from Imai's terminal; it heals itself, so
damage over time such as WORM pays off) takes the record back
(`medical_recovered`) and opens his implant shop: NEURAL BUFFER (+4
integrity) and, with the operator license as well, CYCLE SPLITTER (+1
cycle every turn). The splitter is the reason to do the licensing bureau
before the hardest fights.

Once the claim is settled and the Director has called
(`director_called`, after Kuroda's message through Gonda), the RAIJU
PROTO-1 deck (+2 memory, +1 cycle, +3 trace every round;
`design/combat.md`) comes with the Collections job, or from Tokiwa's
prize window for 4,000 yen for a player who declined.

## Act 2 end: the data center

The data center (`knows_datacenter`) is reachable from either the harbor
manifest or the Encore laundry, so threads A and C each lead there.
Past its turnstile takes an invitation (`copy_invite`: message the
copy's handle from Encore's back room) or a maintenance badge (Tokiwa,
4000 yen, once the data center is known). The invitation takes three
steps after the laundry run (user, 2026-12-23): Gonda says Mama Sakurai
called the stand (`sakurai_calling`), Mama says the back room's machine
keeps chiming for the player (`copy_waiting`), and only then does the
machine offer the copy's line.
The duel with the copy starts at the maintenance console. The copy
fights with your old habits: READ makes its next hit stronger, and
COUNTER locks the program you have run most across the whole game
(`Game.program_use`), so players who leaned on one trick must adapt.
Winning ends Act 2 (`act2_done`) and reveals Kanshin Customer Futures
(`knows_kcf`, also from the harbor manifest). The beaten copy hides in
the player's deck and asks, in the player's voice, to talk "somewhere it
can't hear us" (the notebook's "A passenger" says where).

## Act 3

1. **The decision** (`copy_decided`), with the copy itself on the
   Faraday's NO SIGNAL television once Act 2 is over (its face shows
   there until the decision; Juno's "I found my copy" points at it):
   delete the copy (`copy_delete`: +2 memory, +4 integrity), merge
   (`copy_merge`: +1 memory, +1 cycle), partner (`copy_partner`: +1
   cycle, +4 integrity, and the copy opens Kanshin's doors), or give it
   the name (`copy_name`: ¥5,000 from the name's account, and you raid
   as nobody, skipping the civil registry). The deck changes are
   permanent, and a line of narration states each reward. Priced as
   the shops price parts (+2 memory ¥1,500, +4 integrity ¥2,500, +1
   cycle ¥5,000), each choice is worth ¥4,000 to ¥7,500, so none is the
   obvious pick (user, 2026-12-22). Unless it gets the name, the copy then admits it
   filed the player's name under itself and says where to take it back
   (`note_name_filed`).
2. **The last registry:** the civil REGISTRAR, from either jack, the
   NetBooth or Tokiwa's (`identity_recovered`), unless the copy has the
   name.
3. **Kanshin Customer Futures** (on the map after the decision). Its
   onboarding console needs a way in (a Kanshin staff badge, Aoki's
   trust, the copy as partner, or Inspector Wada's Board warrant, given
   at the Faraday once Juno's case has the escalations queue) and a name
   to walk in with (your recovered identity) or none (the copy has it).
4. **The finale** is the game's only chained run: ONBOARDING, then
   CUSTOMER FUTURES, then SUNNY, integrity carried between them.
5. **SUNNY's fate:** shut it down; retrain it (needs Juno's case,
   `juno_paid2`); or make it rate itself (needs REDIRECT, pulled from
   tier one). Then the epilogue, one card each for the copy, SUNNY,
   Kuroda's claim, Juno, and the sleepers.

## Side threads and consequences

- **Haru's letters:** the mail slot on 0917 (after the lease) holds the
  copy's apology letters to the player's ex, Haru, and Haru's reply,
  appearing as the story advances (`knows_auction`, `act2_done`).
  Reading all three (`read_letters`) adds an epilogue card.
- **Director Mizuchi** calls Kuroda's office once the claim is settled
  and offers the player a job in collections (flavor; `director_called`).
  Kuroda sends for the player first: their next visit to Gonda brings
  his message (`kuroda_wants_you`; user, 2026-12-23), and the call comes
  when they see him at the depot after that.
- **Being traced** costs money: the jack the run came through (the
  NetBooth, Tokiwa's booth, a terminal; `Game.JACK_SITES`) bills up to
  500 yen per traced run (`times_traced` counts them).

## Fact combinations

Optional choices that appear when the notebook holds two facts heard
from different people. Each is one-time, pays a little, and gates
nothing.

| Place | Facts | Reward |
|---|---|---|
| The Faraday (Juno) | `sunny_cheerful` (SUNNY) + `juno_fired` (Juno) | backstory: SUNNY learned its cheer from Juno's calls (fact `sunny_juno`) |
| Hoshikuzu (Tokiwa) | `copy_shopping_list` (Tokiwa) + `copy_claim` (Kuroda) | 500 yen: Tokiwa buys the warning that the copy's "big identity" is you |
| Auction house (Ebara) | `records_fee` (Ebara) + `kuroda_honest` (Gonda) | 500 yen refunded from the records fee |
| Encore (Mama Sakurai) | `copy_flowers` (Sakurai) + `copy_tips` (Gonda) | backstory: the copy's birthday card to Mama (fact `copy_card`) |
| Noodle stand (Gonda) | `copy_why` (the copy) + `copy_tips` (Gonda) | 300 yen: the copy's tip, kept in a jar |

The chart (`make graph`, `design/progression.svg`) shows all of this
except the finale's "your name or no name" check, which is an either-or
the extractor cannot draw.

## SUNNY, in parallel (thread E)

Tier one (DEFLECT) and tier two (ESCALATION's MIMIC, which turns your
last program of the turn back on you) are offered from either jack once
Juno asks; each pays and moves Juno's case forward. Tiers three
(RETENTION: no damage, but HOLD disables jacking out) and four (LEGAL:
terms that lock programs for three turns) are reached only from the
Kanshin call center (`knows_callcenter`, from Juno after tier one or
from the hotel's SUNNY vending machine), at Team Lead Aoki's desk. The
desk needs Aoki's trust (show her the ticket archive, where she is
pending resolution) or a staff badge (the break room empties during a
fire drill, which SUNNY calls when someone rates the building one star
at the lobby kiosk).

Juno pays more for each tier's proof: ¥2,000, ¥3,000, ¥4,000, and
¥5,000 for the legal policy (user, 2026-12-24; they were 2,000, 3,000,
2,000, and nothing), and each tier is a little harder than the last;
Legal, like the finale, needs a fourth cycle (`design/combat.md`). The
"Investigate SUNNY" goal stays open until she has all four
(`juno_paid4`), or the finale is won; it used to close as soon as "Stop
SUNNY" began, with two tiers still to go.

## Leads

| Flag | Meaning | Sources |
|---|---|---|
| `knows_second_wind` | the backup company and its bankruptcy | Kuroda ("the other one"); Gonda (the copy asked him about it); the housing registry's transfer record |
| `knows_auction` | the backups were sold at the Mizuchi auction house | Gonda; Kuroda; the housing registry's transfer record (after `lease_recovered`) |
| `lot44_explained` | the lot's number, 44 | Gonda ("What happened to Second Wind?"), only |
| `knows_tokiwa` | Juno's referral to Tokiwa | Juno; optional (Tokiwa deals with anyone) |
| `knows_gonda` | Juno's referral to Gonda | Juno; optional (unlocks "Juno sent me") |
| `juno_job` | Juno wants proof about SUNNY | Juno, after asking about SUNNY |

## Goals and their solutions

| Goal | Solutions |
|---|---|
| Capsule lease (`lease_recovered`) | NetBooth run on the housing registry, any time |
| Money (`bank_recovered`, ¥3000 less Tokiwa's 30%) | Tokiwa's booth run on the Kawase ledger, after her offer and an upgrade |
| Money, any amount (`juno_tickets`) | Juno's parking tickets: a repeatable run, ¥250 each, from a different terminal each time (see below) |
| Programs and upgrades | Tokiwa's shop and Dr. Imai's implants (money); pulling from ICE broken while exposed, or, missed, buying it at Tokiwa's window afterward |

Upgrades are required (user, 2026-12-21): from the bank on, the
starting deck loses every fight, and each era's fights need that era's
purchases (`design/combat.md`, "Difficulty by progression"). The
housing registry and SUNNY's tier one are won with the starting deck;
tier one's ¥2000 from Juno, with Tokiwa's ¥500, pays for the first
upgrades, so the bank comes after the lease and a visit to Tokiwa's
window.

## Repeatable work: Juno's parking tickets

So that no one can spend their way into a dead end (the extension fee,
the VIP room, the records fee, booth fees, trace fines), Juno offers
steady, badly paid work as soon as the player knows the booth costs
money (`knows_license`, from the NetBooth; `juno_tickets`, "Know any
work that pays?"; notebook `parking_job`). It replaced her ¥200 loan
(user, 2026-12-22): the player starts with nothing, and the first
batch, which can only be cleared from the NetBooth before the street
opens,
pays for the housing registry run; it is usually the player's first
fight, and so the tutorial. On Juno's tab (it costs
nothing to start), the player erases her regulars' parking tickets: the
Municipal Parking Authority's CITATION ICE, which the starting deck
beats in three or four rounds. It pays ¥250 a run and never runs out.
Grinding it is a fallback: the cheapest upgrade takes three runs, and
the story's paying jobs pay ten times as much for one.

The authority watches whatever terminal hit it last, so each run is
assigned to a different jack-in point, and only Juno assigns one (user,
2026-12-21 and 22; `game/data/jobs.json`, `$ job parking`). Her
assignment sets `parking_at_LOCATION`, which alone opens that point's
jack, and `parking_active`; winning the run closes it
(`parking_last_LOCATION`, `parking_active` cleared), and the player
goes back to her ("Got another batch of tickets?") for the next. The
pick is random among the points the player can use now: the
place is on the map and its terminal is open to them (the NetBooth
always; Tokiwa's booth after her deal, the auction's catalog terminal
with the paddle login, Kuroda's claims terminal once the claim is
asked about, Encore's back room, Imai's terminal, the harbor kiosk
with a reason to be there, and the data center's console once inside).
None of those flags is ever cleared, so an assigned point stays usable.
The next point is never the last one unless it is the only one open,
and Juno repeats an open assignment ("Where do I clear this batch
from?"). Each point's node opens with the option, before its own
story, so a point stays usable after its story is done.

## Act 2 entry

Act 2 begins in practice when the player reaches the auction house,
which needs `knows_auction` from any of its three sources. A player who
only fights (housing registry first) gets the lead from the lease
record; one who only talks gets it from Kuroda or Gonda.
