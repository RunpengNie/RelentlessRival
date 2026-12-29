"""Check real PER choices against an AoE2TechTree and an AIRef snapshot."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from test_ai import Snapshot, program


LINES = {"archer-line": 4, "knight-line": 38, "camel-line": 329, "spearman-line": 93,
         "militiaman-line": 74, "eagle-warrior-line": 751, "cavalry-archer-line": 39,
         "rr-lancer-line": 1370, "rr-elephant-line": 1132, "rr-hei-line": 1944,
         "rr-champi-line": 2550, "battering-ram-line": 1258, "armored-elephant-line": 1744}


def inputs(tree, reference):
    civs = json.loads(tree.read_text(encoding="utf-8"))["civs"]
    civs = {name: data for name, data in civs.items() if data["era"] == "base"}
    source = reference.read_text(encoding="utf-8")
    civ_table = source.split("pCiv.valueList = ", 1)[1].split("];", 1)[0]
    names = {name: (token, number) for token, number, name in re.findall(
        r'name: "([^"]+)",\s+id: (\d+),\s+description: "([A-Za-z]+)', civ_table)}
    if not civs or civs.keys() - names.keys():
        raise ValueError(f"Missing base civilizations or AIRef names: {civs.keys() - names.keys()}")
    map_table = source.split("pMapType.valueList = ", 1)[1].split("];", 1)[0]
    maps = {int(i): name for name, i in re.findall(r'name: "([^"]+)",\s+id: (-?\d+)', map_table)
            if int(i) > 0 and int(i) not in {30, 59, 142, 143, 144, 145, 146}
            and not name.startswith(("real-world-", "special-map-", "ctr-", "qp-"))}
    if not maps:
        raise ValueError("No random map IDs in AIRef")
    return {names[name]: data for name, data in civs.items()}, maps


def check(role, civ, data, map_id, name):
    ai = Snapshot(role)
    buildings, units = data["Building"], data["Unit"]
    ai.facts.update({f"map-type {name}": True, f"map-type {map_id}": True,
                     f"civ-selected {civ[0]}": True, f"civ-selected {civ[1]}": True,
                     "civilization": int(civ[1]), "unit-type-count villager": 16,
                     "wood-amount": 350, "food-amount": 300, "population-headroom": 160,
                     "can-train villager": 83 in units})
    # The engine treats Folwarks as mills. The other replacements have their own IDs.
    for building, ids in {"house": {70}, "lumber-camp": {562}, "mining-camp": {584},
                          "mill": {68, 1734}, "mule-cart": {1808}, "2556": {2556},
                          "farm": {50}, "1889": {1889}, "barracks": {12}, "dock": {45}}.items():
        if ids.intersection(buildings):
            ai.facts["can-build " + building] = True
            ai.facts["building-available " + building] = True

    dark = set(ai.step(360))
    if "train villager" not in dark or not {"build farm", "build rr-pasture"} & dark:
        raise AssertionError("no villagers or renewable food")
    if not {"build lumber-camp", "build mule-cart", "build rr-settlement"} & dark:
        raise AssertionError("no wood dropsite")
    if not {"build mining-camp", "build mule-cart", "build rr-settlement"} & dark:
        raise AssertionError("no mining dropsite")
    if ai.state["gl-water"] and "build dock" not in dark:
        raise AssertionError("no dock on water route")

    for building, number in (("blacksmith", 103), ("market", 84), ("stable", 101),
                             ("archery-range", 87)):
        ai.facts["building-available " + building] = number in buildings
        ai.facts["can-build " + building] = number in buildings
    ai.facts.update({"current-age": 1, "unit-type-count villager": 24,
                     "unit-available scout-cavalry-line": 448 in units})
    feudal = set(ai.step(720))
    if len(feudal & {"build blacksmith", "build market", "build stable", "build archery-range"}) < 2:
        raise AssertionError("no two distinct Feudal buildings")

    ai.facts.update({"current-age": 2, "unit-type-count villager": 46,
                     "players-building-type-count any-enemy stone-wall-line": 10,
                     "up-research-status c: ri-crossbow": int(24 in units)})
    for line, number in LINES.items():
        token = str(ai.value(line))
        ai.facts["unit-available " + token] = number in units
        ai.facts["can-train " + token] = number in units
    castle = set(ai.step(1250))
    main = ai.state["gl-main"]
    if not ai.state["gl-plan"]:
        raise AssertionError("known civilization fell back to the generic plan")
    if f"train {main}" not in castle or (main == "archer-line" and 24 not in units):
        raise AssertionError(f"no usable Castle primary: {main}")
    if not {"train battering-ram-line", "train armored-elephant-line"} & castle:
        raise AssertionError("no answer to walls")
    if map_id in (9, 12):
        if ai.state["gl-map"] != map_id:
            raise AssertionError("wrong map profile")
        check_combined_arms(ai, units, buildings)
    return next(line for line in LINES if ai.value(line) == main)


def check_combined_arms(ai, units, buildings):
    """A fresh sighting of mixed cavalry and archers, with every permitted line unlocked."""
    ai.facts.update({"current-age": 3, "unit-type-count villager": 75,
                     "players-unit-type-count any-enemy knight-line": 6,
                     "players-unit-type-count any-enemy archer-line": 8,
                     "unit-available hand-cannoneer": 5 in units})
    for line, number in (("hand-cannoneer", 5), ("skirmisher-line", 7), ("monk", 125),
                         ("rr-bombard-line", 36), ("mangonel-line", 280), ("rr-rocket-line", 1904)):
        ai.facts[f"can-train {ai.value(line)}"] = number in units
    orders = set(ai.step(2100))
    yard = {"archery-range": 87, "stable": 101, "barracks": 12}[ai.state["gl-yard"]]
    if yard not in buildings or f"train {ai.state['gl-main']}" not in orders:
        raise AssertionError("primary cannot be produced at the selected building")
    if not {"train spearman-line", "train camel-line", "train monk"} & orders:
        raise AssertionError("no cavalry counter")
    if "train skirmisher-line" not in orders:
        raise AssertionError("no ranged counter")
    if ai.state["gl-plan"] == ai.value("rr-pike-gun"):
        if not {"train hand-cannoneer", "train spearman-line", "train rr-bombard-line"} <= orders:
            raise AssertionError("missing Bohemian screen or gunpowder")


def check_commands(reference, extra_programs=()):
    """Catch incorrect arity and use of action-only commands in conditions before launch."""
    source = reference.read_text(encoding="utf-8")
    counts = {key: len(re.findall(r'\bname: ".*?"', block)) for key, block in re.findall(
        r'(?ms)^(\w+)\.commandParameters\s*=\s*\[(.*?)\];', source)}
    commands = {name: (kind, counts.get(key, 0)) for key, name, kind in re.findall(
        r'var (\w+) = new Command\("([^"]+)",\s*"([^"]+)"', source)}

    def size(form, side):
        op, *args = form
        if op == "up-get-upgrade-id":
            raise ValueError("DE 188329 rejects up-get-upgrade-id (ERR2004); use up-get-object-type-data field 82")
        if op in ("or", "and", "not", "nand", "nor"):
            if side != "Fact" or len(args) != (1 if op == "not" else 2):
                raise ValueError(form)
            return 1 + sum(size(arg, side) for arg in args)
        kind, count = commands[op]
        if side not in kind or len(args) != count:
            raise ValueError(f"Expected {kind} with {count} arguments: {form}")
        return 1

    for _, rules in (program("solo"), program("pocket"), *extra_programs):
        for facts, actions in rules:
            if sum(size(f, "Fact") for f in facts) + sum(size(a, "Action") for a in actions) > 32:
                raise ValueError(f"Rule exceeds the 32-element limit: {facts}")


def run(tree, reference):
    check_commands(reference)
    civs, maps = inputs(tree, reference)
    print(f"{len(civs)} base civilizations, {len(maps)} candidate map IDs")
    for role in ("solo", "duo", "flank", "pocket"):
        choices = Counter()
        for civ, data in civs.items():
            for map_id, name in maps.items():
                try:
                    choices[check(role, civ, data, map_id, name)] += 1
                except AssertionError as error:
                    raise AssertionError(f"{role}, {civ}, {name}: {error}") from error
        print(f"{role}: {sum(choices.values())} passed; {dict(choices)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="AoE2TechTree data/data.json")
    parser.add_argument("reference", type=Path, help="AIRef js/commands.js")
    run(**vars(parser.parse_args()))
