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
| `ELECTROLYTES` | Electrolytes | Buy a Hydra-Lyte (`item_hydra_lyte`). |
| `PRIZE_WINDOW_REGULAR` | Prize Window Regular | Sell a pulled program to Tokiwa (`sold_*`). |
| `COLLECTIONS` | Collections | Take the Director's job (`mizuchi_job`). |
| `NOISY_NEIGHBOR` | Noisy Neighbor | Own the RAIJU PROTO-1 (`bought_raiju`). |
| `PULLED` | Pulled | Copy a program out of broken ICE (any pulled `program_*`). |
| `COPY_DELETED` | Thief | Delete the copy (`copy_delete`). |
| `COPY_MERGED` | One Person Again | Merge with the copy (`copy_merge`). |
| `COPY_PARTNER` | Two of Us, One Name | Make the copy your partner (`copy_partner`). |
| `COPY_NAME` | Somebody New | Let the copy keep the name (`copy_name`). |
| `SUNNY_SHUTDOWN` | Lights Out | Shut SUNNY down (`sunny_shutdown`). |
| `SUNNY_RETRAINED` | Wellbeing | Retrain SUNNY (`sunny_retrained`). |
| `SUNNY_RATED` | One Star | Make SUNNY rate itself (`sunny_rated`). |
| `LAST_FERRY` | Last Ferry | Sing "Last Ferry" right at Encore (`sang_passed`). |
| `PLANTS` | Plants | Read every letter in the mail slot (`read_letters`). |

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
