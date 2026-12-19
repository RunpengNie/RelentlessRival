"""Build a local, standalone AI from the user's unmodified Immortal v0.10f."""

import hashlib
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
RESOURCES = HERE.parent / "resources"
ORIGINAL = RESOURCES / "DE_VERSION Immortal v0.10f" / "Immortal v0d10f.per"
SHA256 = "3880d7ab3ab1d1e5718cfc43a7f55754d760273d863ac46696262b1d65316db7"
FOREST = HERE.parent / "RelentlessRival" / "resources" / "_common" / "ai" / "RelentlessRival" / "forest.per"
NAME = "RelentlessImmortal"
VERSION = "0.0.1"
DISPLAY_NAME = f"{NAME} {VERSION}"
OUTPUT = RESOURCES / NAME
RULE = re.compile(r"(?m)^\t; Rule #(\d+)\n")
JUMPS = re.compile(r"\((?:up-jump-(?:direct|rule)|up-modify-goal ___ra\d+___) [^)]+\)")

# Alias only our own capabilities, never the opponent's units, the shared
# object table, or the original single-purpose camp demolition routines.
INCA = {
    "mill": 2556, "lumber-camp": 2556, "mining-camp": 2556,
    "militia": 2550, "eagle-scout": 2550, "militia-line": -301, "eagle-scout-line": -301,
    "ri-man-at-arms": 1402, "ri-long-swordsman": 1351, "ri-two-handed-swordsman": 1352,
    "ri-eagle-warrior": 1351, "ri-elite-eagle-warrior": 1352,
}
LOCAL = re.compile(
    r"\((?:up-(?:find-(?:status-)?local|pending-objects|pending-placement|reset-placement|"
    r"can-build|build|add-object-cost|train|can-train|research-status|get-fact|"
    r"modify-goal \w+ c:=|modify-sn (?:170|171) c:=)|building-type-count(?:-total)?) [^()\"\n]*\)"
)
TOKEN = re.compile(r"(?<![\w-])(?:" + "|".join(INCA) + r")(?![\w-])")
DRIVE_PREY = {3605, 8485, 8503, 8910, 9032}
QUICK_WALL = {5656, 5657, 5673, 5674, 5675, 5676, 6095}
CIV_VALUES = {"rim-farm-base": (-3, 4), "rim-tc-extra": (9, 2), "rim-density": (1, 0),
              "rim-drop-price": (125, 100)}
MODULES = ("economy", "forest", "relics", "breach", "handicap")
# Each search state occupies four consecutive goals, including the two last-count fields.
HOOKS = {"rim-neighbors": 730, "rim-kinds": 732, "rim-hunt-local": 734,
         "rim-carcasses": 736, "rim-courier": 738, "rim-prey-x": 739, "rim-prey-y": 740,
         "rim-prey-hp": 741, "rim-lure-seat": 742, "rim-lure-timer": 89,
         "rim-kill-radius": 240, "rim-budgeted": 743, "rim-issued": 744,
         "rim-hubs": 745, "rim-adjacent": 763, "rim-done": 704, "rim-site-timer": 84,
         "rim-bird-a": 767, "rim-bird-b": 768}


def aliases(constants):
    lines = [f"(defconst {key} {value})" for key, value in HOOKS.items()]
    for index, (condition, values) in enumerate((("defined", INCA), ("not-defined", constants))):
        lines.append(f"#load-if-{condition} INCAN-CIV")
        lines.extend(f"(defconst rim-{key} {values[key]})" for key in INCA)
        lines.extend(f"(defconst {key} {pair[index]})" for key, pair in CIV_VALUES.items())
        lines.append("#end-if")
    return "\n".join(lines) + "\n"


def before(text, anchor, *lines):
    if text.count(anchor) != 1:
        raise ValueError(f"Expected one anchor: {anchor}")
    return text.replace(anchor, "\n\t\t".join((*lines, anchor)))


def dropsite_budget(number, text):
    # All three requests share one settlement until Immortal commits vec412.
    if number in (495, 496, 6172):
        return before(text, "(up-reset-cost-data vec412)", "(set-goal rim-budgeted 0)")
    if number == 532:
        return before(text, "=>",
                      "(or (up-compare-goal var789 != 2556) (up-compare-goal rim-budgeted == 0))",
                      "(or (up-compare-goal var789 != 2556) (up-modify-goal rim-budgeted c:= 1))")
    if number in (695, 753, 6401, 6765):
        text = before(text, "=>", "(or (not (civ-selected incan)) (up-compare-goal rim-budgeted == 0))")
        return before(text, "(up-setup-cost-data _false vec412)", "(set-goal rim-budgeted 1)")
    if number == 6426:
        text = before(text, "(up-modify-goal vec412_W c:+ 100)",
                      "(or (not (civ-selected incan)) (and (up-compare-goal rim-budgeted == 0)",
                      "    (building-type-count-total 2556 == 0)))")
        text = text.replace("vec412_W c:+ 100)", "vec412_W c:+ rim-drop-price)")
        text = before(text, "(up-compare-flag boolvar615 c:!= 8388608)", "(up-modify-goal rim-budgeted c:= 1)")
    # Unpositioned fallback orders would bypass the site checks, even for
    # the first settlement. Keep the regular placement code for other civs.
    if number in (6414, 6426, 6428, 6429, 6784):
        return before(text, "=>", "(not (civ-selected incan))")
    return text


def placement(number, text, corners):
    if number == 473:
        return text.replace("(not (up-can-build 0 g: var672))", """(or (not (up-can-build 0 g: var672))
\t\t\t(and (up-compare-goal var672 == 2556)
\t\t\t\t(or (up-compare-goal rim-issued == 1)
\t\t\t\t(or (and (current-age == dark-age) (and (wood-amount < 300)
\t\t\t\t    (and (building-type-count-total 2556 >= 2)
\t\t\t\t    (and (building-type-count-total barracks == 0) (building-type-count-total dock == 0)))))
\t\t\t\t(or (up-timer-status rim-site-timer == timer-running)
\t\t\t\t(or (up-pending-objects c: 2556 > 0)
\t\t\t\t    (and (up-get-fact 28 2556 rim-done) (building-type-count-total 2556 g:> rim-done))))))))""")
    # The original loop minimizes distance in hundredths of a tile. Set up
    # the four footprint probes after 481 consumes its scratch point pairs;
    # 483 also checks the reverse order: a house queued after a settlement.
    if number == 481:
        return text.rstrip()[:-1] + "\n\t\t(set-goal rim-adjacent 0)\n" + corners + ")\n"
    if number == 482:
        return text.replace("(up-compare-goal varTmp1870 g:< var676)",
                            "(or (and (up-compare-goal var672 c:!= 2556) (up-compare-goal varTmp1870 g:< var676))\n"
                            "\t\t\t(and (up-compare-goal var672 c:== 2556)\n"
                            "\t\t\t\t(and (up-compare-goal varTmp1870 c:<= 450) (up-point-explored vec2156 != 0))))")
    if number == 483:
        return """\t(defrule
\t\t(up-modify-goal var671 c:= -4)
\t\t(or (up-compare-goal var672 == 2556)
\t\t\t(and (civ-selected incan) (building-type-count-total 2556 > 0)))
\t\t=>
\t\t(up-full-reset-search)
\t\t(up-set-target-point vec2156)
\t\t(up-filter-distance c: -1 c: 7)
\t\t(up-find-local c: 2556 c: 12)
\t\t(up-filter-status c: 0 c: 0)
\t\t(up-reset-search 1 0 0 0)
\t\t(up-find-status-local c: 2556 c: 12)
\t\t(up-get-search-state rim-hubs)
\t\t(up-remove-objects search-local 44 > 5)
\t\t(up-get-search-state rim-adjacent)
\t\t(up-filter-distance c: -1 c: 5)
\t\t(up-find-local c: 903 c: 24)
\t\t(up-reset-search 1 0 0 0)
\t\t(up-find-status-local c: 903 c: 24)
\t\t(up-remove-objects search-local 81 == 82)
\t\t(up-remove-objects search-local 81 == 598)
\t\t(up-filter-status c: 2 c: 0)
\t\t(up-find-resource c: wood c: 1)
\t\t(up-filter-status c: 3 c: 0)
\t\t(up-find-resource c: gold c: 1)
\t\t(up-find-resource c: stone c: 1)
\t\t(up-find-resource c: 907 c: 1)
\t\t(up-get-search-state rim-neighbors)
\t\t(up-modify-goal rim-kinds c:* 500)
\t\t(up-full-reset-search))
"""
    if number == 485:
        return before(text, "(up-modify-goal var676 g:= varTmp1870)",
                      "(or (goal rim-adjacent 0)",
                      "    (or (up-compare-goal var672 == farm) (or (up-compare-goal var672 == castle)",
                      "    (or (up-compare-goal var672 == outpost) (or (up-compare-goal var672 == watch-tower)",
                      "        (up-compare-goal var672 == bombard-tower))))))",
                      "(or (up-compare-goal var672 c:!= 2556)",
                      "    (and (goal rim-hubs 0) (and (goal rim-neighbors 0)",
                      "    (and (up-modify-goal varTmp1870 g:- rim-kinds)",
                      "    (and (up-compare-goal varTmp1870 g:< var676)",
                      "    (and (up-compare-goal rim-kinds > 0)",
                      "    (or (goal rim-done 0) (or (wood-amount >= 225)",
                      "        (and (wood-amount >= 185) (up-compare-goal rim-kinds >= 1000))))))))))")
    if number == 491:
        # Only an actual build, never the dry-run search, owns the cooldown.
        return before(text, "=>", "(or (up-compare-goal var672 != 2556) (up-modify-goal rim-issued c:= 1))")
    if number in (540, 541):
        # 538 narrows this anchor search to houses, markets and blacksmiths.
        return before(text, "=>", "(not (civ-selected incan))")
    if number in (634, 9228):
        # This particular remote search explicitly focuses on my-player-number.
        return TOKEN.sub(lambda m: "rim-" + m[0], text)
    if number == 850:
        text = text.replace("var1664 c:= 4)", "var1664 c:= rim-farm-base)")
        text = text.replace("varTmp2219 c:* 2)", "varTmp2219 c:* rim-tc-extra)")
        return before(text, "(up-modify-goal varTmp2220 c:max 0)",
                      "(up-reset-search 0 0 1 1)", "(up-find-remote c: farm c: 6)",
                      "(up-get-search-state rim-neighbors)", "(up-modify-goal rim-kinds c:* rim-density)",
                      "(up-modify-goal varTmp2220 g:- rim-kinds)")
    return text


def early_food(number, text):
    # Bypass the settlement score for the opening ring. 861 tries all eight
    # close TC footprints, then 862 still has the normal mill fallback.
    close_first = ("(and (civ-selected incan) (and (current-age <= feudal-age) "
                   "(building-type-count-total farm < 6)))")
    if number == 854:
        return text.replace("(up-compare-goal var1659 c:== -1)",
                            f"(or (up-compare-goal var1659 c:== -1) {close_first})")
    if number == 861:
        return before(text, "=>", "(or (not (civ-selected incan))",
                      f"    (or (building-type-count rim-mill == 0) {close_first}))")
    if number in (6825, 6826):
        # The existing 17/22 villager floors otherwise wait for zero foragers.
        return text.replace("(unit-type-count-total villager-forager c:== 0)", f"""(or (unit-type-count-total villager-forager c:== 0)
\t\t\t(and {close_first}
\t\t\t(and (wood-amount >= 85) (and (idle-farm-count == 0)
\t\t\t(and (up-pending-objects c: farm == 0) (and (not (town-under-attack))
\t\t\t     (or (building-type-count-total barracks > 0) (building-type-count-total dock > 0))))))))""")
    # Don't let the host immediately reassign the pair to berries, farms,
    # a lure or a different resource while they are walking to the bird.
    if number in (8983, 8999, 9017, 9065, 9091, 9159, 9414, 9428, 9442):
        text, hits = re.subn(r"\(up-find-local c: class-villager c: \d+\)",
                             r"\g<0>" + "\n\t\t(up-remove-objects search-local 0 g:== rim-bird-a)"
                             "\n\t\t(up-remove-objects search-local 0 g:== rim-bird-b)", text)
        if hits != 1:
            raise ValueError(f"Unexpected worker selector in rule {number}")
    return text


def hunting(number, text):
    if number == 9114:
        return before(text, "=>", "(up-timer-status rim-lure-timer != timer-triggered)")
    if number == 9115:
        return before(text, "(up-modify-sn 151 c:= -1)", "(disable-timer rim-lure-timer)")
    if number == 9131:
        return before(text, "(up-filter-distance c: -1 g: var3760)", "(up-modify-goal var3760 c:min 23)")
    if number == 9132:
        # Don't fall through to the old all-object-ID scan when no huntable
        # is found locally. Keep the same destination and return convention.
        return "\t(defrule\n\t\t(true)\n\t\t=>\n\t\t(up-jump-direct c: 9140))\n"
    if number == 9140:
        return before(text, "(up-set-precise-target-point vec24)",
                      "(up-remove-objects search-remote object_data-carry c:< 200)",
                      "(up-remove-objects search-remote object_data-status c:!= status-ready)")
    if number == 9144:
        return text.replace("var3759 c:<= 42)", "var3759 c:<= 23)")
    if number == 9145:
        # Check meat at home BEFORE removing carcasses with zero assigned
        # hunters. Sheep/boar handoffs otherwise open a false second-lure window.
        return before(text, "(up-filter-status c: status-ready c: list-active)",
                      "(up-filter-status c: 5 c: 1)", "(up-find-resource c: 910 c: 8)",
                      "(up-reset-search 0 0 1 0)",
                      "(up-filter-status c: 5 c: 0)", "(up-find-resource c: 910 c: 8)",
                      "(up-filter-status c: 4 c: 0)", "(up-find-resource c: 910 c: 8)",
                      "(up-remove-objects search-remote 16 < 70)",
                      "(up-get-search-state rim-hunt-local)", "(up-reset-search 0 0 1 1)")
    if number == 9155:
        text = text.replace("(true)", "(up-compare-sn 151 == -1)")
        text = before(text, "=>", "(goal rim-carcasses 0)", "(not (town-under-attack))",
                      "(up-set-target-by-id g: var3762)", "(up-object-data 20 == 0)",
                      "(up-object-data 2 == 910)", "(up-object-data 19 == 2)", "(up-object-data 16 >= 200)")
        return before(text, "(up-modify-sn 151 g:= var3762)", "(enable-timer rim-lure-timer 15)")
    if number == 9159:
        # varTmp5209 reuses the Y half of vec2Tmp624 before rule 9160.
        text = before(text, "(up-set-precise-target-point vec2Tmp624)",
                      "(up-copy-point rim-prey-x vec2Tmp624)")
        return before(text, "(up-get-object-type-data c: villager object_data-maxhp varTmp5209)",
                      "(up-remove-objects search-local 17 > 0)",
                      "(up-remove-objects search-local 35 > 0)",
                      "(up-remove-objects search-local 7 == 910)")
    if number == 9160:
        text = before(text, "=>", "(up-point-explored rim-prey-x != 0)",
                      "(up-set-target-object search-local c: 0)", "(up-path-distance rim-prey-x 0 <= 26)",
                      "(up-path-distance vec24 0 <= 12)", "(not (town-under-attack))")
        return before(text, "(up-create-group 0 0 c: 5)", "(enable-timer rim-lure-timer 80)",
                      "(up-get-fact 22 0 rim-lure-seat)",
                      '(up-log-data 0 "RI:P%d:LURE" g: rim-lure-seat)',
                      '(up-log-data 0 "RI:SEC=%d" g: timeSec)')
    if number == 9161:
        return text.replace("sn-enable-boar-hunting c:= 1)", "sn-enable-boar-hunting c:= 0)")
    if number == 9166:
        return before(text, "(up-modify-goal var3766 c:= 4)",
                      "(up-set-target-by-id s: 151)", "(up-get-object-data 10 rim-prey-hp)",
                      "(up-set-target-object search-remote c: 0)")
    if number == 9167:
        return text.replace("varTmp5225 c:< 520)", "varTmp5225 c:<= rim-kill-radius)")
    if number in (9168, 9169):
        return before(text, "=>", "(up-compare-goal varTmp5218 c:< 0)",
                      "(or (up-compare-goal varTmp5225 c:<= rim-kill-radius) (up-compare-goal rim-prey-hp > 40))")
    if number in (9173, 9174):
        return before(text, "=>", "(up-compare-goal varTmp5218 g:!= varTmp5211)")
    if number == 9175:
        return text.replace("varTmp5216 c:<= 8)", "varTmp5216 c:<= 13)")
    if number == 9181:
        # Aim through the TC, not at its near corner. Coordinates here are
        # hundredths of a tile; the boar must cross the footprint itself.
        return before(text, "(up-get-point-distance vec2Tmp627 vec2593 varTmp5234)",
                      "(up-copy-point vec2593 vec2Tmp629)",
                      "(up-lerp-tiles vec2593 vec2Tmp628 c: -120)",
                      "(up-bound-precise-point vec2593 1 c: 0)")
    if number == 9182:
        # A hunter can still be shooting although the last move destination
        # already equals the return point. Do not wait nine seconds to move.
        return text.replace("(or (up-compare-goal varTmp5234 c:> 30)",
                            "(or (or (up-compare-goal varTmp5214 c:!= actionid-move)\n"
                            "\t\t\t(up-compare-goal varTmp5234 c:> 30))")
    if number == 9188:
        return before(text, "=>", "(or (up-compare-goal varTmp5225 <= rim-kill-radius)",
                      "    (and (up-compare-goal varTmp5218 < 0) (up-compare-goal rim-prey-hp > 40)))")
    if number == 9210:
        return text.replace("object_data-to-precise c:> 450)", "object_data-to-precise c:> rim-kill-radius)")
    if number == 9213:
        text = before(text, "(up-clean-search search-remote object_data-to-precise search_order-ascending)",
                      "(up-remove-objects search-remote 0 s:!= 151)")
        return text.replace("object_data-to-precise c:> 650)", "object_data-to-precise c:> rim-kill-radius)")
    if number == 9214:
        # The boar left the kill zone. Do not let a previously queued TC
        # attack follow it, or interrupt the TC if it has switched targets.
        return before(text, "(up-modify-sn 472 c:= -1)", "(up-reset-search 1 1 0 0)",
                      "(up-add-object-by-id search-local s: 472)",
                      "(up-remove-objects search-local 23 s:!= 151)",
                      "(up-target-point vec24 action-stop formation-ignore stance-ignore)")
    if number == 9225:
        return """\t(defrule
\t\t(up-compare-goal varTmp5247 s:== 151)
\t\t(up-compare-goal varTmp5246 c:== actionid-attack)
\t\t=>
\t\t(up-reset-search 1 1 0 0)
\t\t(up-add-object-by-id search-local s: 472)
\t\t(up-target-point vec24 action-stop formation-ignore stance-ignore))
"""
    return text


def adapt_rule(number, text, corners):
    if number == 3575:
        text = text.replace('(up-change-name "Immortal v0.10f")', f'(up-change-name "{DISPLAY_NAME}")')
        text = text.replace('(chat-to-all "Immortal v0.10f")', f'(chat-to-all "{NAME} v{VERSION}")')
        text = text.replace("This script was compiled on:", "Base: Immortal v0.10f, compiled on:")
    if number in DRIVE_PREY:
        # Only live animals in the pushing/positioning code. Hunting, carcass
        # collection and food accounting must still see the three wild variants.
        filters = "".join(f"\n\t\t(up-remove-objects search-remote object_data-upgrade-type c:== {unit})"
                          for unit in (2084, 2086, 2088))
        text, count = re.subn(r"\(up-find-resource c: class-prey-animal c: \d+\)", r"\g<0>" + filters, text)
        if count != 1:
            raise ValueError(f"Unexpected prey selection in rule {number}")
    if number in QUICK_WALL:
        # Uncoordinated quickwalls and their cleanup must not override the gate.
        text = text.replace("\t\t=>", "\t\t(not (or (map-type 12) (map-type 196)))\n\t\t=>")
    if number == 435 or 6096 <= number <= 6118 or 6257 <= number <= 6268:
        return text

    def local_token(match):
        name = match[0]
        # A settlement counts once, not as three distinct age prerequisites.
        if number in (6423, 6439) and name in ("mill", "mining-camp"):
            return name
        return "rim-" + name

    text = LOCAL.sub(lambda m: TOKEN.sub(local_token, m[0]), text)
    text = dropsite_budget(number, text)
    if 473 <= number <= 861 or number == 9228:
        text = placement(number, text, corners)
    if 9114 <= number <= 9225:
        text = hunting(number, text)
    text = early_food(number, text)
    if number in (3065, 8626, 8833, 8835):
        anchor = "(up-find-local c: class-monk c: 240)"
        text = text.replace(anchor, anchor + "\n\t\t(up-remove-objects search-local 0 g:== rim-courier)")
    if number in (856, 859, 6214):
        text = text.replace("c:== mill)", "c:== rim-mill)")
    if number == 6363:
        text = text.replace("\t\t=>", "\t\t(or (not (civ-selected incan)) (up-can-train _true_ c: rim-eagle-scout))\n\t\t=>")
    return text


def patched_source(data):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Expected the original Immortal v0.10f; refusing to patch another rule layout")
    original = data.decode("ascii").replace("\r\n", "\n")
    header, *parts = RULE.split(original)
    if list(map(int, parts[::2])) != list(range(9736)):
        raise ValueError("Unexpected Immortal dispatch table")
    constants = dict(re.findall(r"\(defconst (\S+) (-?\d+)\)", header))
    result = [f"; {NAME} v{VERSION} | Based on Immortal v0.10f\n", header, aliases(constants)]
    rules = parts[1::2]
    corners = rules[483].split("\t\t=>\n")[1].rstrip()[:-1]
    for number, old in enumerate(rules):
        new = adapt_rule(number, old, corners)
        if new != old:
            if new.count("(defrule") != 1 or JUMPS.findall(new) != JUMPS.findall(old):
                raise ValueError(f"Control flow changed at rule {number}")
            if re.sub(r'"[^"]*"', "", new).count("(") - 1 > 32:
                raise ValueError(f"Rule {number} exceeds the engine limit")
        result.extend((f"\t; Rule #{number}\n", new))
    # Even a single extra defrule before the last return would shift addresses.
    for module in MODULES:
        result.append(f'(load "{NAME}/{module}")\n')
    return "".join(result)


def package(data):
    ai = Path("resources") / "_common" / "ai"
    info = {"Title": NAME, "Author": "TheMaximalBeing (original Immortal); local modifications",
            "Description": f"{NAME} v{VERSION}. Unofficial local adaptation of Immortal v0.10f for AoE2 DE."}
    # DE can enumerate a renamed .ai without resolving its new .per in the
    # current mod index. Keep the file pair stable across releases.
    files = {Path("info.json"): json.dumps(info, indent=2) + "\n", ai / f"{NAME}.ai": "",
             ai / f"{NAME}.per": patched_source(data)}
    for module in MODULES:
        source = FOREST if module == "forest" else HERE / f"{module}.per"
        files[ai / NAME / source.name] = source.read_text("ascii").replace('"RR:', '"RI:')
    return {path: text.replace("\n", "\r\n").encode("ascii") for path, text in files.items()}


def build():
    files = package(ORIGINAL.read_bytes())
    for entry in (OUTPUT / "resources" / "_common" / "ai").glob("*.ai"):
        if entry.relative_to(OUTPUT) not in files:
            raise FileExistsError(f"Back up and move the previous AI package before rebuilding: {OUTPUT}")
    for relative, data in files.items():
        path = OUTPUT / relative
        if path.exists() and path.read_bytes() != data:
            raise FileExistsError(f"Back up and move the existing mod before rebuilding: {OUTPUT}")
    for relative, data in files.items():
        path = OUTPUT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
        if path.read_bytes() != data:
            raise OSError(f"Could not verify {path}")
    print(f"Built {NAME} v{VERSION} in {OUTPUT}")


if __name__ == "__main__":
    build()
