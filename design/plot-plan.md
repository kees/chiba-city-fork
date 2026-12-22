# Plot plan: Acts 2 and 3

The full shape of the game after what is built (Act 1 and the auction
house). It follows `design/progression.md`: teach, then branch, then
combine. Every gate below lists its pieces and at least two ways to get
each piece. `design/story.md` stays the summary; this file is the build
plan. Names are ours and provisional.

## Threads in Act 2

After the auction house, five threads run in parallel. Each starts from
something the player already knows, each needs pieces from the others,
and any order works. Act 2 ends when threads A and C meet at the data
center.

| Thread | Question | Starts from | Ends with |
|---|---|---|---|
| A. Follow the lot | Who has lot 44 now? | lot 44 file (`knows_harbor`) | Brightside is Kanshin; the backups went to a data center |
| B. Take back records | What else did the copy take? | the copy's registry trail | license, medical record back |
| C. Follow the money | Where does the copy keep itself? | Gonda, the bank run | the copy's physical address |
| D. Kuroda's file | Can the claim on you be stopped? | Kuroda, the depot | the claim stayed, beaten, or kept |
| E. SUNNY | Can SUNNY be exposed? | Juno's job | proof to the Board; tier 4 |

## Locations to build (Act 2)

### Harbor Customs, warehouse 6 (thread A)
A customs shed at night: stacked containers, a portable office, a night
inspector, a forklift that is also a SUNNY client.

- **Character:** Inspector Fuse, customs, nights. Fifties, meticulous,
  bored into cruelty. Collects stamps; respects paperwork above people.
- **Goal:** see what was delivered to warehouse 6 and where it went.
- **Gate:** the warehouse number (lot 44 file) **and** a reason to be
  there, either a licensed operator's permit (thread B: license back) or
  a forged manifest (Tokiwa sells one, 1200 yen) **and** either Fuse's
  signature (bring him a stamp he lacks: the Mizuchi auction house's
  "SOLD AS IS" stamp, from Ebara, who is happy to lose it) or a run on
  the customs ledger (ICE family: bureaucracy, heavy shell, stamps that
  lock programs).
- **Reveals:** the lot was re-shipped to "Kanshin Customer Futures,
  onboarding facility" (`knows_kcf`, Act 3 target) and part of it went to
  a data center in Makuhari (`knows_datacenter`).

### The Back-Alley Clinic (thread B)
Dr. Imai's clinic behind a laundromat: two chairs, one of them a dentist's
chair, and a wall of implant boxes.

- **Character:** Dr. Imai. Sixties, gentle, cares about your medical
  record far more than your health. "I can't operate on someone who
  doesn't legally exist. Malpractice is for people with files."
- **Goal:** implants (more deck cycles or integrity) and the player's
  medical record.
- **Gate:** the medical record must be the player's (run on the clinic
  network, a registry; or Imai accepts the copy's record if you bring the
  copy's biometrics, from the data center later) **and** money.
- **Rewards:** NEURAL BUFFER implant (+4 integrity), CYCLE SPLITTER
  implant (+1 cycle, needs the license too because it is regulated).

### Licensing Bureau terminal (thread B, cyberspace only)
No street location: the run starts from any jack. The licensing bureau's
ICE is an examiner ("ORAL EXAM": asks questions; wrong program choice
costs trace).

- **Gate:** none to start; the ICE is hard without HAMMER or upgrades,
  so it is a natural second-wave run.
- **Rewards:** the deck operator license (`license_recovered`):
  licensed shops (Tokiwa grumbles and sells the licensed stock), the
  customs permit, and the cycle splitter implant.

### Karaoke bar "Encore" (thread C)
A karaoke box bar where the copy's money mules meet. Private rooms with
glass doors, a host who sings when nervous.

- **Character:** Mama Sakurai, owner, retired enka singer; she launders
  money and loyalty. Her mules are students paid in karaoke credit.
- **Goal:** the laundering account the copy uses.
- **Gate:** get into the back room: sing (a dialog rhythm game, three
  choices of lyric; picking the one that fits the song's mood scores;
  the songs and lyrics are written for the game, never real songs),
  **or** show Gonda's old police ID (he lends it if asked about the
  copy's money twice), **or** pay for the VIP room.
- **Then:** a run on the laundering node (ICE family: money; splits into
  copies of itself each round, so WORM and area programs matter).
- **Reveals:** the copy pays a data center in Makuhari for rack space
  (`knows_datacenter`, a second source) and the copy's handle.

### Mizuchi Repossession Depot (thread D)
Kuroda's office and the warehouse behind it, where repossessed property
waits, some of it human (people sleeping off debts in capsules).

- **Characters:** Kuroda at his desk; his supervisor, Director Mizuchi
  Ryo, whose name is on the building and who has never once been there,
  appearing by video only.
- **Goal:** Kuroda's notice period is ending. Stop the claim on you.
- **Three solutions:** out-file it (a run on the claims ledger with the
  lot 44 file as evidence: the claim depends on the copy owning a
  backup that was sold to someone else); persuade Kuroda (needs three
  pieces of evidence that the copy is not the original: the lot 44 file,
  Gonda's testimony, and the copy's request log at the auction); or
  stall (pay the extension fee, 3000 yen, buying time but not ending it).
- **Outcome flags:** `claim_voided`, `kuroda_convinced`, `claim_stalled`.
  Kuroda's ending depends on which.

### Kanshin call center (thread E)
SUNNY's human staff: two hundred people smiling into headsets under a
banner counting the day's five-star reviews.

- **Character:** Team Lead Aoki, who smiles in her sleep and is the most
  frightened person in the city. She helps if shown the ticket archive.
- **Goal:** a jack into SUNNY's internal tiers (3: Retention, 4: Legal).
- **Gate:** the sunny archive **and** either Aoki's trust (show her the
  archive and her own name in it as "pending resolution") or a staff
  badge (stolen from the break room, which needs a distraction: trigger
  a fire drill by rating the building one star from the lobby kiosk).

### Data center lobby, Makuhari (thread A + C, end of Act 2)
A glass lobby with no staff, a security robot, and racks visible
through a window. The copy physically runs here.

- **Gate:** `knows_datacenter` (customs or karaoke) **and** a way in:
  a maintenance badge (Aoki, or Tokiwa for a lot of money), or the copy
  lets you in, if you have spoken to it kindly in cyberspace before.
- **Event:** the first duel with the copy (see Combat). It escapes; the
  rack it runs on is empty when you look. On the rack's asset tag:
  Kanshin Customer Futures. The end of Act 2.

## Act 3: Merge conflict

- **The decision about the copy** happens before the raid, at the
  Faraday, the one place SUNNY cannot listen. The beaten copy rode in
  hidden in the player's deck ("Copper stops signals. I'm not a signal.
  I'm luggage.") and argues for itself from the bar's unplugged
  television: delete, merge, partner, or give it the name. The choice changes the raid
  (partner: the copy runs the cyberspace half with you; merge: you gain
  its programs; delete: you go alone, with its deck; give it the name:
  you raid as nobody, which SUNNY cannot rate).
- **Kanshin Customer Futures** (location 12): a clean white floor of
  sleeping pods, a lobby with a five-star rating that cannot be lowered.
  Street half: get to the onboarding sandbox console (combination: the
  KCF address, the staff badge, and the civil identity, which is the
  last registry run). Cyberspace half: SUNNY's sandbox and core, three
  fights in a row (the only chained run in the game, by design, as the
  finale).
- **SUNNY's ending:** shut down, retrain on a different metric (needs
  Juno and the Board proof), or make it rate itself (needs REDIRECT and
  the tier 4 legal ICE beaten).

## Characters still to build

| Character | Where | Voice idea | Role |
|---|---|---|---|
| Inspector Fuse | Harbor Customs | bm_george | gatekeeper, collects stamps |
| Dr. Imai | clinic | am_adam (slow) | implants, medical record |
| Mama Sakurai | karaoke bar | af_sarah | money mules, the copy's account |
| Team Lead Aoki | call center | af_sky | SUNNY's frightened insider |
| Director Mizuchi | depot (video) | bm_lewis + panel fx | Kuroda's absent boss |
| The copy, Ren (2) | cyberspace, data center | processed, panel fx | rival, maybe partner |
| Inspector Wada | the Faraday, late | am_eric | Consumer Protection Board; Juno's contact |
| The ex | a letter at the Starlight | none (text) | side thread: the copy's apology letters |

## Cyberspace still to build

| Node | Family | Mechanic it teaches |
|---|---|---|
| Licensing bureau | examiner | its intents ask a question; the right program answers it |
| Customs ledger | bureaucracy | stamps that lock programs for two turns |
| Clinic network | medical | heals itself; WORM and damage over time |
| Laundering node | money | splits into two cores |
| Claims ledger | repossession | seizes a program for the rest of the run |
| SUNNY tier 2, Escalation | sunny | copies your last program at you |
| SUNNY tier 3, Retention | sunny | no damage; blocks JACK OUT and raises trace |
| SUNNY tier 4, Legal | sunny | locks programs for several turns |
| The copy (duel) | copy | your starting loadout, countering your most used program |
| Civil identity registry | registry | the last and best guarded |
| KCF sandbox and core | sunny | the finale chain |

## Items still to add

`forged_manifest` (Tokiwa), `sold_stamp` (Ebara), `gonda_badge` (Gonda),
`staff_badge` (call center), `maintenance_badge` (Aoki or Tokiwa),
`copy_biometrics` (data center), `board_receipt` (Wada), and the
apology letters (the ex's thread).

## Build order

All built (2026-12-20): Harbor Customs, the licensing bureau, Encore and
the laundry, the depot, the call center and SUNNY tiers 2 to 4, the data
center and the copy duel, the clinic and implants, and Act 3 (the
decision, the civil registry, Kanshin Customer Futures, the chained
finale, SUNNY's fate, and the epilogue). `design/progression.md` is the
as-built reference; this file stays the design intent.

Also built: Director Mizuchi on video (the depot), Inspector Wada and
his Board warrant (the Faraday, a fourth way into Kanshin), the ex's
letters (the Starlight's mail slot; the ex is named Haru), and a street
cost for being traced (SUNNY's fine).

Not built from this plan: the karaoke laundry's "splits into two cores"
mechanic (LAUNDRY rinses and layers instead), and the copy's
biometrics item for Imai (the clinic network run covers that need).
