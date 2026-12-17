"""Check real PER choices against an AoE2TechTree and an AIRef snapshot."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from test_ai import Snapshot


def inputs(tree, reference):
    civs = json.loads(tree.read_text(encoding="utf-8"))["civs"]
    civs = {name: data for name, data in civs.items() if data["era"] == "base"}
    source = reference.read_text(encoding="utf-8")
    civ_table = source.split("pCiv.valueList = ", 1)[1].split("];", 1)[0]
    names = {name: token for token, name in re.findall(
        r'name: "([^"]+)",\s+id: \d+,\s+description: "([A-Za-z]+)', civ_table)}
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
                     f"civ-selected {civ}": True, "unit-type-count villager": 16,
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
                     "players-building-type-count any-enemy wall-class": 10,
                     "up-research-status c: ri-crossbow": int(24 in units)})
    for line, number in (("knight-line", 38), ("camel-line", 329), ("archer-line", 4),
                         ("battering-ram-line", 1258), ("armored-elephant-line", 1744)):
        ai.facts["unit-available " + line] = number in units
        ai.facts["can-train " + line] = number in units
    castle = set(ai.step(1250))
    main = ai.state["gl-main"]
    if "train " + main not in castle or (main == "archer-line" and 24 not in units):
        raise AssertionError(f"no usable Castle primary: {main}")
    if not {"train battering-ram-line", "train armored-elephant-line"} & castle:
        raise AssertionError("no answer to walls")
    return main


def run(tree, reference):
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
