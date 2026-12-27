# RelentlessRival

[Simplified Chinese](README_CN.md)

Two AIs for medieval Random Map games in *Age of Empires II: Definitive Edition*, targeting [update 188329](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-188329/). **RelentlessRival (RR)** is an original opponent that plays with normal visibility and resources. **RelentlessImmortal (RI)** is a standalone local adaptation built from your own copy of Immortal. You can install either AI independently.

- [Research: player feedback, two reference scripts, and patch changes](docs/research.md)
- [Design: decision priorities, extensions, and match acceptance criteria](docs/design.md)
- [RI rulebook (Chinese)](docs/RI-rulebook.md): Record each version's rule additions, changes, and retirements and why they were made.
- [Match review: recordings, logs, and per-game exports](docs/match-review.md#english)

`master` preserves the original research and design. `develop` contains the scripts and offline tests. The repository's top-level `resources/` and legacy `references/` directories hold local references, offline data, and build outputs that are not distributed. In contrast, `RelentlessRival/resources/` inside the mod contains required source files and must be committed.

## Release notes

### RelentlessImmortal 0.0.2

- **11 more civilizations:** RI now has opening plans for all 56 medieval civilizations in update 188329. [The new profiles](docs/design.md#ri-civs) cover open and walled starts, flank and pocket positions, army composition, upgrades, enemy estimates, and raid preferences. Khitans use Pastures; Mapuche, Muisca, and Tupi use Settlements and Champi. These changes are in the source, not in the earlier six-match results.
- **Raids during stalemates:** From the Castle Age onward, after about 50 game seconds of fighting with little movement at the front, RI sends 3–4 mobile units after visible, unprotected villagers. Mayans prefer Plumed Archers, Turks prefer Cavalry Archers, Italians prefer the Scout Cavalry line (Light Cavalry and Hussars), and Franks prefer the Knight line. If the preferred squad cannot form, RI can use fast melee units and request limited reinforcements when safe and trainable. It withdraws if home comes under attack, the target escapes, or defenders appear.
- **Market supplies:** RI limits unnecessary transactions and prevents rapid switches between buying and selling. It considers Guilds only when warranted. See [market transactions and tribute](#ri-market-transactions-and-tribute).
- **Post-match fixes:** Reduced repeated orders for additional Town Centers, Mining Camps, and temporary palisades. Adjusted the first Town Center on Nomad, map boundaries in wall surveys, and checks for multiple enemies near relics. The [six-match report and follow-up changes](docs/RI-0.0.2-map-review.md) describe results from the earlier multiplayer loading fix, not the current strategy.
- **Breaking through walls:** When units cannot go around an obstacle but can reach its base, available land forces divide the work. Melee troops and rams attack walls and gates, Bombard Cannons and Trebuchets (including Mounted Trebuchets) prioritize fortifications, and archers target visible defenders.
- **Movement and support:** RI avoids invalid destinations after allies resign and repeated regrouping on Black Forest. When home is safe, troops and Monks can reinforce an allied Town Center or Castle under attack. RI allies running the same version can share siege targets and regroup after a stalled assault.
- **Home defense and self-defense:** RI chooses an enemy when none is designated. Marching infantry and archers can fight back against predators. To investigate multiplayer desyncs, the published mod suspends rule 9133's recall attack-move and keeps paired archer moves. Single archer moves are a local experiment only.
- **Counters to long-range units:** Fast units with high pierce armor pursue isolated long-range targets. They disengage rather than charge into dense defenses, fog, or fortifications.
- **Chat commands:** Supports panel commands `1–105`, including allied resource, attack, defense, flare, and production requests, plus public taunts. `104` prevents voluntary resignation; `105` restores normal decision-making.

### RelentlessImmortal 0.0.1

- **First versioned release:** Based on TheMaximalBeing's Immortal v0.10f. The builder checks the original file's fingerprint and preserves rule jump addresses. The in-game name, opening message, and local package description show the RI version; entry filenames stay the same.
- **Incas:** Supports Settlements, the Champi line, and its upgrades. RI budgets 125 wood per Settlement, favors sites covering multiple resources, avoids crowding existing Settlements and ordinary buildings, and leaves space for defenses and farms.
- **Early food:** Incas try to place the first six farms near the Town Center, falling back to Settlements. RI prefers assigning two villagers to the same wild chicken before gathering berries, avoids chasing chickens, and reduces boar kills far from the Town Center.
- **Maps and economy:** Collects relics earlier and brings them back to a Monastery. Black Forest adds passage checks, protection for trade routes, gates and walls, and escorted breaches.
- **Single-player option:** Adds resource assistance controlled by chat and disabled by default. Multiplayer games do not load this feature.

### RelentlessRival (unreleased, not yet versioned)

- Supports 1v1 and team games, civilization-specific core units and counters, land and naval economies, allied support requests, and coordinated attacks.
- On Arabia, adds Feudal Age raids, recalls when units overextend, towers to protect mines, camps at secondary mines, and market support for food and wood shortages. On Black Forest, checks passages and trade routes.
- Adds siege escorts, limited pursuit, group verification, and tools to export economic and decision logs by match.

## Install RelentlessRival

You do not need VS Code, Python, another AI, or changes to the game installation directory.

1. Exit the game. In File Explorer, open `%USERPROFILE%\Games\Age of Empires 2 DE`, enter the numbered directory for your player profile, then open `mods\local`.
2. Copy the repository's [RelentlessRival folder](RelentlessRival/) there, or extract the local `RelentlessRival.zip` from the repository root into `mods\local\RelentlessRival`. This directory must contain `info.json` and `resources` directly, without another wrapper folder. Back up any existing mod with the same name first.
3. Launch the game, enable the local mod in the mod manager, and restart if necessary. `RelentlessRival` should appear in the AI dropdown for a single-player skirmish. An empty `.ai` entry file is normal. Do not copy just the `.per` file.

## Build and install RelentlessImmortal

Use your own copy of the original script. The repository contains only the patching tools and added rules, not the original or a prebuilt adaptation. `VERSION` in [build.py](RelentlessImmortal/build.py) controls the RI version independently of the upstream version.

1. Place the original `.per` at `resources\DE_VERSION Immortal v0.10f\Immortal v0d10f.per` under the repository root. Keep its filename, encoding, and line endings intact. Run `python .\RelentlessImmortal\build.py` from the repository root. If the fingerprint differs, the builder stops rather than guessing rule addresses for another version.
2. Exit the game. Copy the entire **generated** `resources\RelentlessImmortal` directory into `mods\local` under your game profile, not the source directory with the same name. Before rebuilding or replacing a package, back up and move the old one aside to avoid duplicate entries. Do not overwrite the original, the subscription directory, or `RRLocal`.
3. Enable the local `RelentlessImmortal` mod, fully exit and restart the client, then select **`RelentlessImmortal`** in the skirmish AI list. The in-game name is `RelentlessImmortal 0.0.2`. The opening message `RelentlessImmortal v0.0.2` identifies the current version; `Base: Immortal v0.10f` identifies the upstream source. See the [adaptation notes](docs/design.md#ri-design) for event definitions.

**Start a new skirmish after updating.** Single-player saves (`.aoe2spgame`) contain the AI rules from the time of saving. Resuming an old save or playing a recording (`.aoe2record`) does not run the new decision logic.

**Recall control.** From the repository root, run `python .\RelentlessImmortal\build.py --control-9133` with the original `RelentlessImmortal-0.0.2-civs.zip` present. It creates `RelentlessImmortal-0.0.2-9133-control.zip` without overwriting existing files. See the [comparison protocol](docs/research.md#ri-mp-recall).

For `ERR5001: File open failed`, check that `resources\_common\ai` contains just one matching set of `RelentlessImmortal.ai`, `RelentlessImmortal.per`, and the `RelentlessImmortal` module directory. Do not append a version to entry filenames or rename `.per` to `.per2`. Reselect the AI for each computer slot in the lobby after updating, rather than replaying a setup that still references old filenames.

If multiplayer reports `ERR2005` on line 12 of `handicap.per2` and the log says `ERR2004: Missing identifier: rim-mode`, the game loaded the old assistance script. In the fixed `handicap.per`, all four `defconst` declarations come **before** `#load-if-not-defined UP-MULTIPLAYER-GAME`. When testing a subscription, disable the local copy with the same name first. Restart the game and create a new lobby after updating so old files do not override the fix.

### RI chat commands

Select the intended RI recipients in chat and send the number. Cheats are not required. **Use the All channel if an opposing RI should also receive `104`.** Each RI responds independently. The table covers the medieval skirmish panel, not hidden campaign, debug, or internal AI signals.

| Command | Effect |
| --- | --- |
| `1–2`, `7–30`, `39–41` | Respond to greetings and taunts without changing diplomacy. Human allies can request help with `12/16/23`, Monks with `18`, and siege units with `19`. |
| `3/4/5/6` | Request food, wood, gold, or stone, respectively. With a Market and at least 130 of that resource, RI orders a tribute of 100. |
| `38`, `58/59` | `38` shares the surplus above 300 of each resource once. `58` sends resources every 30 game seconds without that reserve; `59` stops it. RI sends 75% of the available amount to leave room for fees. |
| `31`, `36`, `45`, `61–68` | Attack now, wait for a signal, retreat, or attack players 1–8. RI will not attack itself, allies, or players who have left. `31`, a valid designated target, or a unit-specific attack ends the wait. |
| `42/43/44/46` | Report age (0–3), strategy and target, or resources, or flare the army's location. |
| `47/48/51` | Attack toward a flare, support the requester, or follow allied troops. Available troops, visibility, and home alerts affect dispatch. |
| `49/50/52/53/54/55` | Build forward Barracks, a tower, a Market, or a replacement Town Center at a flare. `54` connects two flares with a palisade; `55` plans town walls. |
| `32/33`, `34/35`, `37` | Pause new villager orders or resume and replenish villagers, develop or stop warship production, or build a Wonder. Existing queues are not canceled. |
| `56/57`, `60`, `72–75` | Enable or disable extra counter-unit production, prepare a large army, or prioritize infantry, cavalry, ranged units, or warships. |
| `76–82` | Attack with Militia, Archers, Skirmishers, mixed Archers and Skirmishers, Scout Cavalry, Men-at-Arms, or Eagle Scouts. |
| `83–90` | Use towers, Crossbowmen, Cavalry Archers, unique units, Knights, Battle Elephants, Scorpions, or Monks. |
| `91–96` | Attack with Monks and Mangonels, Eagle Warriors, Halberdiers and rams, Elite Eagle Warriors, Arbalesters, or Champions. |
| `97–102` | Attack with Galleys, Fire Galleys, Demolition Rafts, War Galleys, Fire Ships, or unique warships. |
| `69/70/71/103` | Delete one of RI's objects on a newly flared tile, remove one excess villager or warship at the population cap, or use an upgraded Mangonel to fire at a marked tree. |

Except for public taunts and resignation controls, RI accepts commands only from active human players allied with it in both directions. **Send the number before the flare.** After `mark-location`, the same player has 45 game seconds to flare; `54` also requires a second, distinct location. Older flares and flares from other players do not count. `request-N` confirms receipt; `issued-N` confirms an order, not construction or arrival. Resources, tech trees, age, visibility, and placement restrictions still apply. Requested units receive production priority for 5 game minutes. No free units or technologies are granted.

Production requests use local equivalents. For example, `87` requests Hei Guang Cavalry for Shu, Wei, and Wu, or Steppe Lancers for Jurchens and Khitans. `85` requests Bolas Riders for Mapuche, Xianbei Raiders for Wei, or Mounted Crossbowmen for Danes, Saxons, and Varangians. `103` still requires a tree-cutting Onager.

### RI resignation commands

RI decides whether to resign by default. Human allies and opponents can both send these commands:

| Command | Effect | Example reply (player 5) |
| --- | --- | --- |
| `104` | Prevent voluntary resignation and cancel a countdown that has started but has not expired. | `RI:P5:no-resign` |
| `105` | Restore automatic decisions, not immediate resignation. | `RI:P5:resign-auto` |

`104` cannot bring back a player who has left or override the game's victory conditions. Extended command `205` makes RI more inclined to resign but cannot override `104`. Both `104/105` reset this adjustment. Allies can use `221` to return movement control to RI, `222` to signal an attack, and `147` to remove one Market if several exist.

### RI single-player resource assistance

**Off by default in every game.** Enable **Allow Cheats** in a single-player skirmish. The human in player slot 1 must send the message to RI. Use the All channel against RI; every RI that receives the command will respond. Use `241` to enable and `242` to disable, or send `241 cheat on` and `242 cheat off`. Look for `RI:cheat-on` or `RI:cheat-off`. `RI:cheats-disabled` means cheats were not allowed for this game.

The leading number is what matters. **`cheat on` and `cheat off` alone do not work.** [Chat parsing](https://airef.github.io/commands/commands-details.html#up-store-player-chat) reliably returns only the last word, so ordinary messages ending in `on` must not enable assistance. [Numeric commands](https://airef.github.io/commands/commands-details.html#taunt-detected) identify the sender and support acknowledgment. When enabled, assistance replenishes food, wood, gold, and stone according to stockpiles at most once every 30 game seconds. Disabling it does not reclaim resources. Multiplayer games, AI-only matches, and RR do not offer this switch. Do not compare assisted games with normal ones.

### RI market transactions and tribute

RI prefers gathering to trading. Normal transactions are 100 units each, with a 30-game-second cooldown across all commodities. RI waits 90 seconds before switching from buying to selling or vice versa. If all Town Centers are lost, RI can buy the wood and stone needed to rebuild without waiting for the direction lock. Rebuild orders are at least 8 seconds apart. When advancing, RI normally buys only the last lot and reserves the gold needed for the upgrade. Stricter emergency food purchases are possible after 25 minutes.

In the Imperial Age, [Guilds](https://ageofempires.fandom.com/wiki/Guilds) reduces the standard commodity fee from 30% to 15% and costs 300 food and 200 gold before discounts. In both 1v1 and team games, RI considers it only after at least 6 market orders this game, including one in the last 90 seconds, with at least 600 food and 400 gold. The civilization's tech tree, available resources, home defense, and research priorities still matter. Coinage and Banking affect only tribute fees; Caravan increases trade unit speed. These activities do not use the commodity cooldown.

## Game settings

Use medieval Random Map, Conquest, a Dark Age start, standard resources, normal visibility, a population cap of 200, 100% handicap, **Extreme** difficulty, and Record Game enabled. The scripts do not lower their difficulty, though the engine may throttle them on lower settings.

For AI-only observation, you can [set the first player slot to an AI](https://steamcommunity.com/app/813780/discussions/0/1639802081896421949/). Human teammates can send RR `48` for support or `31` to attack. Neither command is part of RI's resource assistance.

For RI match tests, **use only the [subscribed RI mod](https://www.ageofempires.com/mods/details/616134/) and put RI in player slot 1** so its actions are visible from the default perspective. Keep any same-name local deployment outside the game's mod directories. After an update, compare the downloaded AI files against the intended ZIP before counting results for that build; the in-game version alone is not unique. In 3v3, assign slots 1, 3, and 5 to the RI team.

If villagers are not trained at the start or an `AI Script Error` appears, record the original error, filename, line number, and game build. Enable logging using the [match review guide](docs/match-review.md#english), then search `logs\<date-time>\MainLog.txt` for `AI file Error` in the current session. The dialog may show only `ERR2005: Invalid identifier`; the following `ERR2004: Missing identifier` in the log names the missing identifier. An RR instance that fails to load will not emit `RR:PN:START`, where N is its player number.

### Accelerated single-player testing (Steam)

Exit the game and append `DEBUGSPEEDS` to Steam launch options without removing the logging options. For a single launch, use `Steam.exe -applaunch 813780 DEBUGSPEEDS`. In the single-player skirmish lobby, select **Fast** and leave speed unlocked. Once in the game, press **Increase Game Speed** (`=` on the test machine) to go from 2× to 4×, then again for 8×. Check the multiplier next to the game clock, not the lobby's Turbo Mode. [Instructions](https://home.gamer.com.tw/artwork.php?sn=4765091).

Higher speeds help spot stalls and loading errors. Compare versions at the same speed and revisit important decisions at normal speed.

## What offline tests cover

Offline tests run the actual `.per` rules with supplied coordinates, visible objects, reachability, and building permissions. They check the resulting orders, not whether the game engine executes them.

Run these commands from the repository root using the Python 3 standard library. Only the first command is needed for scenario tests. With the original Immortal script available, the suite also checks RI's rule addresses, openings, counter weights, production, upgrades, and Pasture decisions. Those checks are skipped without the original. The RI tech-tree check and the RR matrix additionally require [AoE2TechTree data](https://raw.githubusercontent.com/SiegeEngineers/aoe2techtree/e56728e76b7d08301fba7b18d5f16bc8554c109a/data/data.json) and the [AIRef command table](https://raw.githubusercontent.com/airef/airef.github.io/2ebcdc2cabd8a21a0abaee9f0c8960e3aa2492ac/js/commands.js) as read-only inputs:

```powershell
python -m unittest discover -s tests -v
python .\tests\check_matrix.py .\resources\data.json .\resources\commands.js
```

The matrix checks command argument counts, condition and action placement, and rule size against AIRef. It then checks RR's opening economy, age-up buildings, core units, and siege decisions for 56 medieval civilizations × 127 candidate map IDs × 4 roles (1v1, 2v2, team flank, and pocket). Arabia and Black Forest also cover Imperial Age responses to mixed cavalry and archers. **The matrix does not generate maps or simulate resources, pathfinding, or combat.** New DLC still requires updated data and live matches on new maps.

For additional syntax checks, use `lint-package` from [AOE2 AI Parser](https://github.com/joerollman/aoe2-ai-parser/tree/3dfa2583b7c2ec36b85ccb421ebd0abe9ff276ba). Run it from the parser root with the `docs/extracted/inventories` symbol tables from the same commit. Target the mod's `resources\_common\ai` directory, not the entire repository containing third-party references. This snapshot resolves load directives using Windows paths.
