# RelentlessRival

[Simplified Chinese](README_CN.md)

This repository contains two AIs for medieval Random Map games in *Age of Empires II: Definitive Edition* ([update 188329](https://www.ageofempires.com/news/age-of-empires-ii-definitive-edition-update-188329/)). You can install either one on its own.

- RelentlessRival (RR) was written from scratch. It uses normal visibility and standard resources.
- RelentlessImmortal (RI) is a modified version of Immortal. To build it locally, you need your own copy of the original script.

## Documentation

The match review guides are in English and Simplified Chinese. The other documents are in Simplified Chinese.

### [RelentlessRival (RR)](RelentlessRival/docs/)

| Document | Contents |
|---|---|
| [design.md](RelentlessRival/docs/design.md) | Opening plans, army composition, allied support, and criteria for testing compatibility and strength. |
| [research.md](RelentlessRival/docs/research.md) | Player feedback, reference scripts, patch changes, and matches on Arabia. |
| [match-review.md](RelentlessRival/docs/match-review.md#english) | Recording games, enabling logs, and exporting `RR:` entries to one CSV per match. |

### [RelentlessImmortal (RI)](RelentlessImmortal/docs/)

| Document | Contents |
|---|---|
| [design.md](RelentlessImmortal/docs/design.md) | Changes to Immortal's openings, economy, siege tactics, and allied support. Settings for in-game tests. |
| [RI-rulebook.md](RelentlessImmortal/docs/RI-rulebook.md) | Rules added, changed, or removed in each version, with links to the source lines. |
| [RI-rule-reference.md](RelentlessImmortal/docs/RI-rule-reference.md) | Reasons for changes by [rule number](RelentlessImmortal/docs/RI-rule-reference.md#history) and the rules behind each [log event](RelentlessImmortal/docs/RI-rule-reference.md#events). |
| [known-issues.md](RelentlessImmortal/docs/known-issues.md) | Known issues, priorities, and observations that still need checking. |
| [research.md](RelentlessImmortal/docs/research.md) | Immortal's rules and results for both Immortal and RI against the official Extreme AI. |
| [match-review.md](RelentlessImmortal/docs/match-review.md#english) | Matching `RI:` logs to recordings and saving files after a multiplayer desync. |
| [RI-0.0.2-map-review.md](RelentlessImmortal/docs/RI-0.0.2-map-review.md) | Six early 1v1 and team games on Arena, MegaRandom, and Nomad, and the changes made afterward. |
| [RI-0.0.2-arena-review.md](RelentlessImmortal/docs/RI-0.0.2-arena-review.md) | Early Britons mirror matches on Arena: wall removal, ram escorts, and counters to Longbowmen. |

## Release notes

### RelentlessImmortal 0.0.2

[Mod 1.6](https://www.ageofempires.com/mods/details/616134/) uses script version 0.0.2. The [three rematches on 1.6](RelentlessImmortal/docs/research.md#ri-16-duels) and the [earlier Arena games](RelentlessImmortal/docs/RI-0.0.2-arena-review.md) used different builds.

- RI now has openings for all 56 medieval civilizations. [The 11 new profiles](RelentlessImmortal/docs/design.md#ri-civs) account for starting walls, flank or pocket position, army composition, upgrades, likely enemy units, and raiders. Khitans use Pastures. Mapuche, Muisca, and Tupi use Settlements and Champi.
- On walled starts or blocked routes, RI builds additional Town Centers earlier if the base is safe and the attack has stalled. It no longer tears down its entire perimeter.
- Before [attacking a wall](RelentlessImmortal/docs/RI-rule-reference.md#siege), RI checks for a way around it. If there is none, it saves for a ram and waits for nearby escorts. Rams and melee troops attack walls and gates. Bombard Cannons and Trebuchets, including Mounted Trebuchets, target fortifications. Archers cover the attack instead of shooting walls.
- If the squad can't tell whether the wall is gone, it checks twice more. It crosses a safe gap and widens it only if the opening is too narrow or forces a detour.
- RI trains Skirmishers based on the [enemy archers](RelentlessImmortal/docs/RI-rule-reference.md#charge) it can see. Cavalry can intercept nearby targets but must be faster to pursue distant ones. Outnumbered riders look for another target.
- RI checks troop numbers, armor, Husbandry, and training costs before adding cavalry. It can borrow idle Knights but trains only the Scout Cavalry line specifically for this job. Regular army production is unchanged. The cavalry cap no longer overflows.
- Infantry, cavalry, ranged troops, or a friendly Castle can cover Trebuchets. RI orders standard Trebuchets one at a time once it has a target and a firing position. It reserves gold when supplies run low and pulls Trebuchets back if they lose cover.
- When a Castle or Town Center is under attack, Trebuchets can return fire in place and idle cavalry can intercept exposed rams. RI no longer overrides a Trebuchet's counter-fire order in the same turn.
- In late Feudal, RI starts [scouting outlying gold, stone, and relics](RelentlessImmortal/docs/RI-rule-reference.md#frontier). In Castle Age, 5–8 idle archers look for exposed villagers. They keep patrolling while another squad attacks a villager. If they can't leave, RI considers guarding a mine or scouting instead. The number of attackers depends on the villager's health and armor, distance, and available firepower.
- From Castle Age on, RI can send 3–4 raiders after visible, unguarded villagers if the front has stalled for about 50 game seconds. Mayans favor Plumed Archers, Turks Cavalry Archers, Italians Scout Cavalry, and Franks Knights. RI can substitute fast melee units or train a few reinforcements when safe. Raiders withdraw if the base comes under attack, the target escapes, or defenders arrive.
- Nearby idle troops respond to attacks on outlying sites without calling off a siege. If the base is safe, troops and Monks can reinforce an allied Town Center or Castle. RI allies on the same version can share siege targets and regroup if the attack stalls.
- Troops no longer march to the wrong location after an ally resigns or repeatedly regroup on Black Forest. Marching infantry and archers can fight back against predators.
- Both builds keep the [settings used in multiplayer tests](RelentlessImmortal/docs/research.md#ri-mp-recall). Archers still receive the same move order twice. Rule 9133 keeps the defense timer and logs potential reinforcements, but its recall attack-move is disabled.
- RI issues fewer duplicate orders for Town Centers, Mining Camps, and temporary palisades. It checks map boundaries when surveying walls, tries other sites for the first Town Center on Nomad, and checks all opponents before collecting relics. These changes, the new profiles, and the raids came after the [six games on three maps](RelentlessImmortal/docs/RI-0.0.2-map-review.md).
- RI trades less often and checks how much it has traded before researching Guilds. See [market transactions and tribute](#ri-market-transactions-and-tribute).
- RI accepts chat commands `1–105`. Use `104` to prevent voluntary resignation and `105` to let RI decide again.

### RelentlessImmortal 0.0.1

- The first numbered release was based on TheMaximalBeing's Immortal v0.10f. The builder verifies the original file and keeps its rule addresses. The in-game name, opening message, and package description show the RI version. The entry filenames stay the same.
- Incas can build Settlements and train and upgrade Champi. RI sets aside 125 wood per Settlement and favors sites near several resources with room for farms and defenses.
- Incas place the first six farms near the Town Center if possible, then try near Settlements. RI assigns two villagers to a wild chicken before gathering berries. Villagers chase chickens less often and are less likely to kill boars far from the Town Center.
- Monks collect relics earlier and return them to a Monastery. On Black Forest, RI checks passages and trade routes before placing gates and walls. Troops escort siege units to enemy walls.
- Single-player resource assistance is off by default. Chat commands turn it on or off. Multiplayer games do not load it.

### RelentlessRival (unreleased, not yet versioned)

- RR plays 1v1 and team games. It picks core units by civilization and counters based on the enemy army. It can run land and naval economies, ask allies for help, and coordinate attacks.
- On Arabia, RR raids in Feudal, recalls troops that stray too far, protects mines with towers, builds camps at secondary mines, and buys food or wood when needed. On Black Forest, it checks passages and trade routes.
- RR checks group size before sending troops out, escorts siege units, and limits pursuit time and distance. You can export economy and decision logs by match.

## Install RelentlessRival

RR doesn't require VS Code, Python, or another AI. You don't need to change the game installation directory.

1. Exit the game. Open `%USERPROFILE%\Games\Age of Empires 2 DE`, find the numbered folder for your profile, and open `mods\local`.
2. Create `mods\local\RelentlessRival`. Back up any existing mod with that name first.
3. Copy `info.json` and `resources` from the repository's [RelentlessRival folder](RelentlessRival/). Skip `docs`. If you have `RelentlessRival.zip`, you can extract it there instead. The mod folder should contain `info.json` and `resources` directly.
4. Launch the game, enable the local mod in the mod manager, and restart if necessary. Select `RelentlessRival` in the single-player skirmish AI list.

The `.ai` entry file is empty by design. Copying the `.per` file alone won't work.

## Build and install RelentlessImmortal

The repository includes the patching tools and new rules. It doesn't include Immortal or a prebuilt copy of RI. `VERSION` in [build.py](RelentlessImmortal/build.py) sets RI's version independently of Immortal's.

1. Place your original script at `resources\DE_VERSION Immortal v0.10f\Immortal v0d10f.per` under the repository root. Keep its filename, encoding, and line endings intact.
2. Back up and move any previous build or local installation aside. Run `python .\RelentlessImmortal\build.py` from the repository root. The build stops if the original file fails verification.
3. Exit the game. Copy the generated `resources\RelentlessImmortal` folder into `mods\local` under your game profile. Don't copy the source folder with the same name or overwrite Immortal, the subscription folder, or `RRLocal`.
4. Enable the local `RelentlessImmortal` mod, exit the game completely, and restart it. Select `RelentlessImmortal` in the skirmish AI list.

The in-game name is `RelentlessImmortal 0.0.2`. The opening message shows the RI version (`RelentlessImmortal v0.0.2`) and the original script version (`Base: Immortal v0.10f`). The [design notes](RelentlessImmortal/docs/design.md#ri-design) explain the log events.

Start a new skirmish after updating. Single-player saves (`.aoe2spgame`) keep the rules from the time of saving. Playing a recording (`.aoe2record`) won't run the new script either.

Use `python .\RelentlessImmortal\build.py --control-9133` only to reproduce the earlier multiplayer control build. It reads `RelentlessImmortal-0.0.2-civs.zip` without overwriting existing files.

### RI loading errors

- `ERR5001: File open failed`: Check that `resources\_common\ai` contains one matching set of `RelentlessImmortal.ai`, `RelentlessImmortal.per`, and the `RelentlessImmortal` module folder. Don't add a version to the filenames or rename `.per` to `.per2`. After updating, reselect the AI for each slot in the lobby so the game uses the current filenames.
- `ERR2005` on line 12 of `handicap.per2` in multiplayer, with `ERR2004: Missing identifier: rim-mode` in the log: The game loaded the old assistance script. In the current `handicap.per`, all four `defconst` declarations precede `#load-if-not-defined UP-MULTIPLAYER-GAME`. Disable the local copy before testing the subscription. Restart the game and create a new lobby after updating.

### RI chat commands

Select RI in chat and send the command number. You don't need cheats. To send `104` to an opponent, use the All channel. Each RI responds separately.

The table lists medieval skirmish commands, excluding campaign, debug, and internal AI signals. Except for public greetings, taunts, and resignation commands, the sender must be a human still in the game. Both players must have set each other as allies.

| Command | Effect |
| --- | --- |
| `1–2`, `7–30`, `39–41` | Respond to greetings and taunts without changing diplomacy. Human allies can request help with `12/16/23`, Monks with `18`, and siege units with `19`. |
| `3/4/5/6` | Request food, wood, gold, or stone, respectively. With a Market and at least 130 of that resource, RI orders a tribute of 100. |
| `38`, `58/59` | `38` shares resources once, keeping 300 of each. `58` shares every 30 game seconds without that reserve. `59` stops it. RI sends 75% of the available amount to leave room for fees. |
| `31`, `36`, `45`, `61–68` | Attack now, wait for a signal, retreat, or attack players 1–8. RI won't attack itself, allies, or players who have left. `31`, a valid target, or a unit-specific attack ends the wait. |
| `42/43/44/46` | Report the current age (0–3), strategy and target, or resource stocks. The last command marks the army's location. |
| `47/48/51` | Attack toward a flare, help the sender, or follow allied troops. RI checks available troops, visibility, and threats to its base. |
| `49/50/52/53/54/55` | Build forward Barracks, a tower, a Market, or a replacement Town Center at a flare. `54` connects two flares with a palisade; `55` plans town walls. |
| `32/33`, `34/35`, `37` | Pause new villager orders or resume and replenish villagers, develop or stop warship production, or build a Wonder. Existing queues are not canceled. |
| `56/57`, `60`, `72–75` | Enable or disable extra counter-unit production, prepare a large army, or prioritize infantry, cavalry, ranged units, or warships. |
| `76–82` | Attack with Militia, Archers, Skirmishers, mixed Archers and Skirmishers, Scout Cavalry, Men-at-Arms, or Eagle Scouts. |
| `83–90` | Use towers, Crossbowmen, Cavalry Archers, unique units, Knights, Battle Elephants, Scorpions, or Monks. |
| `91–96` | Attack with Monks and Mangonels, Eagle Warriors, Halberdiers and rams, Elite Eagle Warriors, Arbalesters, or Champions. |
| `97–102` | Attack with Galleys, Fire Galleys, Demolition Rafts, War Galleys, Fire Ships, or unique warships. |
| `69/70/71/103` | Delete one of RI's objects on a newly flared tile, remove one excess villager or warship at the population cap, or use an upgraded Mangonel to fire at a marked tree. |

For commands that need a location, send the number first. After `mark-location`, you have 45 game seconds to flare. `54` needs two different locations. RI ignores earlier flares and flares from other players.

In replies, N is the command number. `request-N` means RI received the request. `issued-N` means it gave the order. Check the game to see whether construction finished or troops arrived.

RI gives requested units priority for 5 game minutes. Normal resource, age, tech tree, visibility, and placement requirements apply. The unit depends on the civilization:

- `87`: Hei Guang Cavalry for Shu, Wei, and Wu. Steppe Lancers for Jurchens and Khitans.
- `85`: Bolas Riders for Mapuche, Xianbei Raiders for Wei, and Mounted Crossbowmen for Danes, Saxons, and Varangians.

Cutting trees with `103` requires an Onager or Siege Onager.

### RI resignation commands

RI normally decides when to resign. Human allies and opponents can both send these commands:

| Command | Effect | Example reply (player 5) |
| --- | --- | --- |
| `104` | Prevent voluntary resignation and cancel any active countdown. | `RI:P5:no-resign` |
| `105` | Let RI decide again. This doesn't force it to resign. | `RI:P5:resign-auto` |

`104` can't bring back a player who has left or change the victory conditions. `205` makes RI more likely to resign but can't override `104`. Both `104/105` reset this adjustment.

Allies can use `221` to return movement control to RI and `222` to signal an attack. If RI has several Markets, `147` removes one.

### RI single-player resource assistance

Resource assistance is off by default. Select Allow Cheats before starting a single-player skirmish. The human in slot 1 sends the command. Use the All channel for opponents. Every RI that receives the message responds.

- `241` or `241 cheat on` turns assistance on. RI replies `RI:cheat-on`.
- `242` or `242 cheat off` turns it off. RI replies `RI:cheat-off`.
- `RI:cheats-disabled` means the game doesn't allow cheats.

`cheat on` and `cheat off` alone don't work. The [chat interface](https://airef.github.io/commands/commands-details.html#up-store-player-chat) reliably returns only the last word. RI uses the [command number](https://airef.github.io/commands/commands-details.html#taunt-detected) so that an ordinary message ending in `on` won't enable assistance.

RI tops up food, wood, gold, and stone based on its stockpiles at most once every 30 game seconds. Turning assistance off doesn't take resources back. This option isn't available in multiplayer, AI-only matches, or RR. Record assisted games separately.

### RI market transactions and tribute

RI gathers resources first. It trades 100 units at a time and waits at least 30 game seconds between trades, even for different resources. It waits 90 seconds before switching from buying to selling or vice versa.

If RI loses all its Town Centers, it can buy wood and stone to rebuild without waiting 90 seconds. These purchases must be at least 8 seconds apart. Before advancing to the next age, RI reserves the gold for the upgrade and normally buys food only if it's short by 100 or less. After 25 minutes it can also buy food during a severe shortage.

In the Imperial Age, [Guilds](https://ageofempires.fandom.com/wiki/Guilds) costs 300 food and 200 gold before discounts and cuts the standard market fee from 30% to 15%. In both 1v1 and team games, RI considers Guilds after at least 6 market orders, including one in the last 90 seconds. It also needs at least 600 food and 400 gold. The final decision depends on the tech tree, threats to the base, and other research priorities.

Coinage and Banking reduce tribute fees. Caravan makes trade units faster. Tribute and trade routes don't count toward the market cooldown.

## Game settings

Tests use medieval Random Map, Conquest, a Dark Age start, standard resources, normal visibility, a population cap of 200, and 100% handicap. Select Extreme difficulty and enable Record Game. The scripts use the same rules at every difficulty, though the engine may slow the AI down on lower settings.

To watch an AI-only game, [set the first player slot to an AI](https://steamcommunity.com/app/813780/discussions/0/1639802081896421949/). When playing alongside RR, send `48` for help or `31` to attack.

For RI match tests, use only the [subscribed mod](https://www.ageofempires.com/mods/details/616134/). Put RI in slot 1 so the default view follows it. In 3v3, use slots 1, 3, and 5 for the RI team.

Move any local copy with the same name out of the game's mod folders before testing. Different builds can display the same version. After an update, compare the downloaded AI files with the intended ZIP before recording results.

If the AI doesn't train villagers at the start or you see an `AI Script Error`, note the error, filename, line number, and game build. Enable logging as described in the [RR guide](RelentlessRival/docs/match-review.md#english) or [RI guide](RelentlessImmortal/docs/match-review.md#english). Search the current session's `logs\<date-time>\MainLog.txt` for `AI file Error`.

If the dialog shows only `ERR2005: Invalid identifier`, the next `ERR2004: Missing identifier` entry in the log names the missing identifier. RR won't log `RR:PN:START` if it fails to load. N is the player number.

### Accelerated single-player testing (Steam)

Exit the game and add `DEBUGSPEEDS` to the Steam launch options. Keep the logging options. For a single launch, run `Steam.exe -applaunch 813780 DEBUGSPEEDS`.

Select Fast in the single-player skirmish lobby and leave speed unlocked. Once in the game, press Increase Game Speed (`=` on the test machine) to go from 2× to 4×, then again for 8×. Check the multiplier next to the game clock. Leave Turbo Mode off. [Instructions](https://home.gamer.com.tw/artwork.php?sn=4765091)

Higher speeds help spot stalls and loading errors. Compare versions at the same speed and revisit important decisions at normal speed.

## Offline tests

Both mods share the `.per` parser, rule runner, and unit control simulator in [tests](tests/). RR scenarios are in `test_ai.py` and `test_field.py`. RI scenarios are in `test_immortal.py`.

Run the scenario tests from the repository root. They use only the Python 3 standard library.

```powershell
python -m unittest discover -s tests -v
```

The tests supply coordinates, visible objects, reachability, and building permissions, then check the orders the script issues. If you have the original Immortal script, the suite also checks RI's rule addresses, openings, counter weights, production, upgrades, and Pasture decisions. Otherwise it skips those checks.

For the RI tech-tree checks and the RR test matrix, put the [AoE2TechTree data](https://raw.githubusercontent.com/SiegeEngineers/aoe2techtree/e56728e76b7d08301fba7b18d5f16bc8554c109a/data/data.json) and [AIRef command table](https://raw.githubusercontent.com/airef/airef.github.io/2ebcdc2cabd8a21a0abaee9f0c8960e3aa2492ac/js/commands.js) in the top-level `resources/` folder. Run the RR matrix with these read-only inputs:

```powershell
python .\tests\check_matrix.py .\resources\data.json .\resources\commands.js
```

The matrix checks argument counts, condition and action placement, and rule lengths against AIRef. It tests RR's opening economy, buildings for age upgrades, core units, and siege choices across 56 medieval civilizations, 127 candidate map IDs, and 4 roles (1v1, 2v2, team flank, and pocket). On Arabia and Black Forest it also checks how RR responds to mixed cavalry and archers in the Imperial Age.

Offline tests don't generate maps or simulate resource changes, pathfinding, or combat. New DLC requires updated data and in-game tests on the new maps.

For extra syntax checks, run `lint-package` from the [AOE2 AI Parser](https://github.com/joerollman/aoe2-ai-parser/tree/3dfa2583b7c2ec36b85ccb421ebd0abe9ff276ba) root. Keep the `docs/extracted/inventories` symbol tables from the same commit. Point the parser at the mod's `resources\_common\ai` folder, not the entire repository. This version resolves load directives using Windows paths.

## Repository layout

`master` holds the initial research and design. `develop` contains the scripts and offline tests.

The top-level `resources/` and legacy `references/` folders hold local references, test data, and build outputs. Keep them out of Git. Commit `RelentlessRival/resources/` because it contains the scripts RR needs to run.
