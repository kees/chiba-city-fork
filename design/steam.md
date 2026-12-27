# Steam

Steam gets its own Windows and Linux builds (user, 2026-12-22). Every
other build (the website's downloads, Android, anyone building from
source) stays free of Steam and of Valve's code.

## How the Steam builds work

`make export-steam` exports the "Windows (Steam)" and "Linux (Steam)"
presets with GodotSteam's export templates (`tools/fetch_godotsteam.sh`,
GodotSteam 4.19, MIT, built for Godot 4.6.3 with Steamworks 1.64
compiled in), tagged with the custom feature `steam`. Each lands in
`build/export/steam-windows/` or `steam-linux/` beside Valve's
Steamworks runtime (`steam_api64.dll`, `libsteam_api.so`) and the
`LICENSES/` folder, the whole content of its SteamPipe depot.

- **Nothing downloaded runs here.** The templates are only copied by the
  export, never executed, and Godot loads no extension (Steam is
  compiled into the template). The fetch checks the digest GitHub
  publishes for the release file.
- **Valve's runtime stays out of the repo.** It lives in `cache/`
  (git-ignored) and is copied into the Steam builds only. The Steamworks
  terms allow shipping it with the game on Steam, not redistributing it
  elsewhere.
- **One game.** `game/scripts/steam.gd` (autoload `Steamworks`) does
  nothing unless the build has the `steam` feature and the engine has
  the `Steam` singleton, and it never names the Steam class, so every
  build compiles it.
- **Engine version.** GodotSteam's templates match one engine release
  exactly. Bump `fetch_godotsteam.sh` (release, file, digest) with the
  engine.
- **No DRM.** Never enable Steam's DRM wrapper (SteamStub): CC BY-SA 4.0,
  the license of our art, voices, and music, forbids measures that
  restrict what recipients may do with them.

## Achievements

`game/data/steam.json` lists them. Each id is the achievement's API name
on the Steamworks site, where its display name, description, and icons
are set; it unlocks when the player holds any one of its flags (anything
`Game.has_flag` answers: story flags, `item_ID`, `note_ID`,
`program_ID`, `bought_ID`, `sold_ID`). `steam.gd` checks as each flag is
set and again on every save and load, which catches programs (computed
flags) and grants what an older save already earned. `make sim` fails if
any achievement's flags are all unreachable.

| API name | Name | How |
|---|---|---|
| `FIVE_STARS` | Five Stars | Rate SUNNY five stars (`rated_sunny_high`). |
| `ELECTROLYTES` | Electrolytes | Buy a Hydra-Lyte (`item_hydra_lyte`). Hidden until earned. |
| `PRIZE_WINDOW_REGULAR` | Prize Window Regular | Sell a pulled program to Tokiwa (`sold_*`). |
| `NOISY_NEIGHBOR` | Noisy Neighbor | Own the RAIJU PROTO-1 (`bought_raiju`). |
| `PULLED` | Pulled | Copy a program out of broken ICE (any pulled `program_*`). |
| `COPY_DELETED` | Thief | Delete the copy (`copy_delete`). |
| `COPY_MERGED` | One Person Again | Merge with the copy (`copy_merge`). |
| `COPY_PARTNER` | Two of Us, One Name | Make the copy your partner (`copy_partner`). |
| `COPY_NAME` | Somebody New | Let the copy keep the name (`copy_name`). |
| `SUNNY_SHUTDOWN` | Lights Out | Shut SUNNY down (`sunny_shutdown`). |
| `SUNNY_RETRAINED` | Wellbeing | Retrain SUNNY (`sunny_retrained`). |
| `SUNNY_RATED` | One Star | Make SUNNY rate itself (`sunny_rated`). |
| `LAST_FERRY` | Last Ferry | Sing "Last Ferry" correctly (`sang_passed`). |
| `PLANTS` | Plants | Read every letter in the mail slot (`read_letters`). |
| `ALL_PROGRAMS` | Full Stack | Own every program in the game, pulled ones included, each at its top level (`collected_programs`). |
| `ALL_IMPLANTS` | Avoid Magnets | Have every implant Dr. Imai installs (`collected_implants`). |
| `NEUROMANCER` | Neuromancer | All the programs, all the implants, and the RAIJU PROTO-1 (`collected_everything`). Hidden until earned. |
| `FLATLINED` | Nine Seconds | Flatline in cyberspace (`was_flatlined`). |
| `TRACED` | Unauthorized Connection | Get traced in cyberspace (`was_traced`). |

The three collections are flags `Game.check_collections()` sets, at every
save and load, once their conditions hold. Programs pulled from ICE count
(user, 2026-12-24), so Full Stack and Neuromancer can be missed in a
playthrough, which is fine: the endings already take several playthroughs
to collect. No fight closes before it is won (user, 2026-12-27): a goal
met another way (the stamp instead of the customs run, the records fee
instead of the auction run, Kuroda withdrawing the claim instead of the
claims run, the copy keeping the name instead of the civil registry)
leaves its run open, with a win that says so and changes nothing more
(ice.json "variants"). A won fight never loses its program either: one
its ICE broke without yielding (not exposed) turns up at Tokiwa's window
at the buy-back price, as a sold one does. Only finishing the game before
fighting every run misses one. `make sim` proves each gate
reachable (the license, Imai's shop, the Director's call, and every
pull), since money can always be earned. A hidden achievement ("hidden" in `steam.json`) is
marked so on the Steamworks site. The icons, an achieved one and a
`_locked` one for each, 256x256, are in `game/art/achievements/`, cut
from the game's art by `tools/achievement_icons.py`; upload those files.

Builds without Steam keep the same achievements themselves
(`game/scripts/achievements.gd`, user, 2026-12-24): unlocked the same way,
kept in `user://achievements.json` across saves, announced by a notice at
the top right, and listed on an Achievements screen from the pause menu, a
hidden one as "Hidden achievement" until earned. Steam builds leave all
of that to Steam.

Every outcome of the copy and of SUNNY has one (user, 2026-12-23).
SUNNY's are set after the finale's win, when nothing saves any more
(`Game.save_game`), so they rely on the unlock as each flag is set.
More can be added the same way; Kuroda's endings (`claim_voided`,
`kuroda_convinced`) are natural candidates.

## Cloud saves

Steam Auto-Cloud, set on the Steamworks site (App Admin, Steam Cloud),
syncs the save folder with no code. Byte quota: 1 MB is plenty; files:
about 10. Root paths:

| OS | Root | Subdirectory | Pattern |
|---|---|---|---|
| Windows | `WinAppDataRoaming` | `godot/app_userdata/Chiba City` | `*.json`, `settings.cfg` |
| Linux | `LinuxXdgDataHome` | `godot/app_userdata/Chiba City` | `*.json`, `settings.cfg` |

`project.godot` pins `user://` to that folder (`custom_user_dir_name`),
so the rename to Chiba City Fork never moved it, and it must not move
again once Steam syncs it.

## Shipping a build

1. On the Steamworks site: create the app, note its App ID and the
   Windows and Linux depot ids, define the achievements above with
   their API names, and set up Auto-Cloud.
2. Fill in `app_id` and `depots` in `game/data/steam.json`.
3. `make export-steam`: both builds, and `build/steam/app_build.vdf`
   (`tools/steam_build.py`).
4. Upload as the account that owns the app:
   `steamcmd +login ACCOUNT +run_app_build "$PWD/build/steam/app_build.vdf" +quit`
5. Set the build live on a branch from the Steamworks site.

Test through Steam itself (installed from the uploaded build on a beta
branch): run outside Steam, Steamworks does not start, and the game runs
as any other build.

The Steam Deck runs the Linux build natively. Its trackpads drive the
pointer and its touchscreen acts as a mouse (Godot emulates the mouse
from touch); the phone controls (tap on release, long press for labels)
turn on only on Android or with `--mobile`, so a Deck check is worth a
playtest.
