"""Build a local, standalone AI from the user's unmodified Immortal v0.10f."""

import hashlib
import json
from pathlib import Path
import re

if __package__:
    from . import orders
else:
    import orders


HERE = Path(__file__).resolve().parent
RESOURCES = HERE.parent / "resources"
ORIGINAL = RESOURCES / "DE_VERSION Immortal v0.10f" / "Immortal v0d10f.per"
SHA256 = "3880d7ab3ab1d1e5718cfc43a7f55754d760273d863ac46696262b1d65316db7"
FOREST = HERE.parent / "RelentlessRival" / "resources" / "_common" / "ai" / "RelentlessRival" / "forest.per"
NAME = "RelentlessImmortal"
VERSION = "0.0.2"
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
MODULES = ("economy", "forest", "relics", "breach", "charge", "handicap")
RAID_ENTRY = 4911
RAID_END = 4953
RAID = HERE / "raid.per"
# Each search state occupies four consecutive goals, including the two last-count fields.
HOOKS = {"rim-neighbors": 730, "rim-kinds": 732, "rim-hunt-local": 734,
         "rim-carcasses": 736, "rim-courier": 738, "rim-prey-x": 739, "rim-prey-y": 740,
         "rim-prey-hp": 741, "rim-lure-seat": 742, "rim-lure-timer": 89,
         "rim-kill-radius": 240, "rim-budgeted": 743, "rim-issued": 744,
         "rim-hubs": 745, "rim-adjacent": 763, "rim-done": 704, "rim-site-timer": 84,
         "rim-bird-a": 767, "rim-bird-b": 768, "rim-battery": 10,
         "rim-retry-x": 878, "rim-retry-y": 879, "rim-retry-kind": 880, "rim-retry-timer": 63,
         "rim-regroup-x": 913, "rim-regroup-y": 914, "rim-no-resign": 915,
         "rim-defend-timer": 74, "rim-recall-timer": 75, "rim-danger-x": 916, "rim-danger-y": 917,
         "rim-guard-focus": 918, "rim-responders": 919, "rim-beasts": 921, "rim-beast-index": 924,
         "rim-beast-id": 925, "rim-protected": 926, "rim-beast-x": 927, "rim-beast-y": 928,
         "rim-guard-stage": 929, "rim-older-x": 930, "rim-older-y": 931,
         "rim-expand-x": 932, "rim-expand-y": 933, "rim-quick-x": 934, "rim-quick-y": 935,
         "rim-tc-delay": 936, "rim-wild-victim": 938,
         "rim-expand-until": 939, "rim-older-until": 940, "rim-map-x": 941, "rim-map-y": 942,
         "rim-quick-timer": 80, "rim-food-timer": 97,
         "rim-quarry": 822, "rim-alert": 862, "rim-riders": 18, "rim-breach-timer": 87, "rim-rest-timer": 56}
BATTLE_SELECTORS = {
    1115: "(up-create-group 0 0 c: 8)",  # Common clustering entry.
    8287: "(up-remove-objects search-local object_data-action c:!= actionid-explore)",
    8626: "(up-set-precise-target-point vec25)",
}


def aliases(constants):
    lines = [f"(defconst {key} {value})" for key, value in (HOOKS | orders.GOALS).items()]
    lines.append(RAID.read_text("ascii").partition("(defrule")[0].rstrip())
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
    if number == 474:
        # Availability uses unit 109. Every footprint probe and the actual
        # build-line must use its foundation (621), not just the last order.
        return """\t(defrule
\t\t(up-modify-goal var676 c:= 2147483647)
\t\t(up-modify-goal var677 c:= 0)
\t\t(up-modify-goal vec2153_x c:= -1)
\t\t(up-modify-goal vec2153_y c:= -1)
\t\t(up-compare-goal var672 == town-center)
\t\t=>
\t\t(up-modify-goal var672 c:= town-center-foundation))
"""
    # The original loop minimizes distance in hundredths of a tile. Set up
    # the four footprint probes after 481 consumes its scratch point pairs;
    # 483 also checks the reverse order: a house queued after a settlement.
    if number == 481:
        return text.rstrip()[:-1] + "\n\t\t(set-goal rim-adjacent 0)\n\t\t(set-goal rim-kinds 0)\n" + corners + ")\n"
    if number == 482:
        text = text.replace("(up-compare-goal varTmp1870 g:< var676)",
                            "(or (and (up-compare-goal var672 c:!= 2556) (up-compare-goal varTmp1870 g:< var676))\n"
                            "\t\t\t(and (up-compare-goal var672 c:== 2556)\n"
                            "\t\t\t\t(and (up-compare-goal varTmp1870 c:<= 450) (up-point-explored vec2156 != 0))))")
        # Only avoid a failed footprint: a standing foundation makes the
        # previous tile unbuildable and must not block neighboring houses.
        site = "(up-can-build-line _true_ vec2156 g: var672)"
        return text.replace(site, f"""(and {site}
\t\t\t\t(not (and (or (up-compare-goal var672 == mining-camp)
\t\t\t\t              (and (or (map-type 12) (map-type 196))
\t\t\t\t                   (or (up-compare-goal var672 == house) (up-compare-goal var672 == castle))))
\t\t\t\t          (and (and (up-timer-status rim-retry-timer == timer-running)
\t\t\t\t                    (up-compare-goal var672 g:== rim-retry-kind))
\t\t\t\t               (and (up-point-distance vec2156 rim-retry-x <= 6)
\t\t\t\t                    (up-can-build-line _true_ rim-retry-x g: var672))))))""")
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
    if number == 484:
        # The same two empty sites can alternate for hundreds of orders.
        # Skip their immediate surroundings, not the whole expansion search.
        return text.replace("(nand ", "(or (nand ", 1).replace("\n\t\t=>", """
\t\t\t(and (and (up-compare-goal var672 == town-center-foundation)
\t\t\t          (building-type-count town-center > 0))
\t\t\t     (or (and (up-compare-goal timeSec g:< rim-expand-until)
\t\t\t              (up-point-distance vec2156 rim-expand-x <= 3))
\t\t\t         (and (up-compare-goal timeSec g:< rim-older-until)
\t\t\t              (up-point-distance vec2156 rim-older-x <= 3)))))
\t\t=>""")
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
    if number == 490:
        return """\t(defrule
\t\t(up-compare-goal var675 != 1)
\t\t(up-compare-goal var672 == 2556)
\t\t=>
\t\t(set-goal rim-issued 1))
"""
    if number == 491:
        # Only an actual build, never the dry-run search, owns the cooldown.
        return before(text, "(up-build-line vec2153 vec2153 g: var672)",
                      "(up-copy-point rim-retry-x vec2153)", "(up-modify-goal rim-retry-kind g:= var672)",
                      "(enable-timer rim-retry-timer 10)")
    if number in (540, 541):
        # 538 narrows this anchor search to houses, markets and blacksmiths.
        return before(text, "=>", "(not (civ-selected incan))")
    if number in (634, 9228):
        # This particular remote search explicitly focuses on my-player-number.
        return TOKEN.sub(lambda m: "rim-" + m[0], text)
    if number in (790, 793):
        kind = "GOLD" if number == 790 else "STONE"
        return re.sub(r'\(up-chat-data-to-self "[^"]+" g: var1065\)',
                      f'(up-log-data 0 "RI:P%d:{kind}SITE" c: my-player-number)\n'
                      '\t\t(up-log-data 0 "RI:SEC=%d" g: timeSec)\n'
                      '\t\t(up-log-data 0 "RI:REJECT=%d" g: var1065)', text)
    if number == 850:
        text = text.replace("var1664 c:= 4)", "var1664 c:= rim-farm-base)")
        text = text.replace("varTmp2219 c:* 2)", "varTmp2219 c:* rim-tc-extra)")
        return before(text, "(up-modify-goal varTmp2220 c:max 0)",
                      "(up-reset-search 0 0 1 1)", "(up-find-remote c: farm c: 6)",
                      "(up-get-search-state rim-neighbors)", "(up-modify-goal rim-kinds c:* rim-density)",
                      "(up-modify-goal varTmp2220 g:- rim-kinds)")
    return text


def expansion(number, text):
    if number == 6366:
        return text.replace("(up-pending-objects c: town-center c:== 0)",
                            "(and (up-pending-objects c: town-center c:== 0)\n"
                            "\t\t\t     (up-pending-objects c: town-center-foundation == 0))")
    if number == 6682:
        # 6681 read the total including unfinished TCs. A pending first
        # foundation is not a completed anchor for the modulo in 6684.
        return text.replace("(up-can-build 0 c: town-center)", """(and (and (up-can-build 0 c: town-center)
\t\t\t         (building-type-count town-center g:>= var1692))
\t\t\t    (and (up-pending-objects c: town-center-foundation == 0)
\t\t\t         (up-pending-objects c: town-center == 0)))""")
    if number == 6685:
        # A first TC has only the scattered villagers' initial vision.
        # Don't demand eight resources or wait 100s for a second search.
        return before(text, "(up-modify-goal varTmp2317 c:max 1)", "(up-modify-goal varTmp2317 c:min 3)")
    if number == 6734:
        return text.replace("(up-compare-goal timeSec c:> 100)",
                            "(or (up-compare-goal timeSec c:> 100)\n"
                            "\t\t\t\t(and (building-type-count-total town-center == 0) (up-compare-goal timeSec >= 10)))")
    if number == 6742:
        # The host returns y*500+x. Each site expires independently: a
        # subsequent order must not renew an old exclusion indefinitely.
        return """\t(defrule
\t\t(up-compare-goal var1694 >= 0)
\t\t(building-type-count town-center > 0)
\t\t=>
\t\t(up-copy-point rim-older-x rim-expand-x)
\t\t(up-modify-goal rim-older-until g:= rim-expand-until)
\t\t(up-modify-goal rim-expand-x g:= var1694)
\t\t(up-modify-goal rim-expand-x c:mod 500)
\t\t(up-modify-goal rim-expand-y g:= var1694)
\t\t(up-modify-goal rim-expand-y c:z/ 500)
\t\t(up-modify-goal rim-expand-until g:= timeSec)
\t\t(up-modify-goal rim-expand-until c:+ 35)
\t\t(enable-timer 25 10))
"""
    if number == 6743:
        return """\t(defrule
\t\t(up-compare-goal var1694 < 0)
\t\t=>
\t\t(up-get-fact 29 town-center rim-tc-delay)
\t\t(up-modify-goal rim-tc-delay c:min 1)
\t\t(up-modify-goal rim-tc-delay c:* 18)
\t\t(up-modify-goal rim-tc-delay c:+ 2)
\t\t(up-set-timer c: 25 g: rim-tc-delay)
\t\t(up-log-data 0 "RI:P%d:TCSITE" c: my-player-number)
\t\t(up-log-data 0 "RI:SEC=%d" g: timeSec)
\t\t(up-log-data 0 "RI:REJECT=%d" g: var1694))
"""
    if number in (8060, 8061):
        # 8058 already subtracted the real age-up cost (including gold).
        # A deep food deficit must not suppress purchases indefinitely.
        deficit, advance = (300, "ri-castle-age") if number == 8060 else (350, "ri-imperial-age")
        ordinary = f"(up-compare-goal vec4108_F c:< {deficit})"
        text = text.replace(ordinary, f"""(or {ordinary}
\t\t\t(and (and (up-compare-goal timeSec >= 1500) (unit-type-count villager >= 45))
\t\t\t     (and (and (wood-amount >= 450) (gold-amount >= 450))
\t\t\t          (and (up-research-status c: {advance} == research-available)
\t\t\t               (up-timer-status rim-food-timer != timer-running)))))""")
        return before(text, "(up-buy-commodity c: food c: 100)", "(enable-timer rim-food-timer 8)")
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
    if number == 9143:
        return text.replace("=>\n\t\t(up-set-target-object search-remote c: 0)",
                            "(up-set-target-object search-remote c: 0)\n\t\t=>")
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


def player_positions(number, text):
    # Match the live-player count in 3941. A resigned ally can still own
    # buildings, and a vacant seat must not end the scan of later players.
    if number == 3947:
        return text.replace("(nand (up-compare-goal var297 c:< 8)\n\t\t\t(player-valid focus))",
                            "(up-compare-goal var297 c:>= 8)")
    if number == 3949:
        return text.replace("(not (stance-toward focus diplomacy_stance-ally))",
                            "(nand (and (player-valid focus) (player-in-game focus))\n"
                            "\t\t\t(stance-toward focus diplomacy_stance-ally))")
    if number == 3954:
        # With missing landmarks the host skips its map estimate. Without
        # initialized slots, every known position overwrites slot zero and
        # the other seven scratch values become bogus march coordinates.
        return before(text, "(up-jump-direct c: 3965)",
                      "(up-reset-cost-data array13_0)", "(up-reset-cost-data array13_4)",
                      "(up-modify-goal var296 c:= 8)")
    if number in (4017, 4018):
        anchor = "(or (players-stance target diplomacy_stance-ally)" if number == 4017 else "(true)"
        return before(text, anchor, "(player-valid target)", "(player-in-game target)",
                      "(up-compare-goal varTmp221 c:> 0)")
    if number == 4045:
        # A missing strategic target must not match an empty slot. Seed
        # from the first valid enemy in the newly rebuilt position table.
        text = text.replace("(up-compare-sn 339 s:== 321)",
                            "(up-compare-sn 321 > 0)\n\t\t(or (up-compare-sn 339 <= 0) (up-compare-sn 339 s:== 321))")
        return before(text, "(up-copy-point vec29 vec214)", "(up-modify-sn 339 s:= 321)")
    if number in (4046, 4047, 4048):
        return before(text, "=>", "(up-compare-sn 339 > 0)")
    if number == 4057:
        return text.replace("(up-compare-sn 339 c:!= -1)", "(up-compare-sn 339 c:> 0)")
    if number == 4059:
        return text.replace("(up-compare-goal var380 c:!= -1)", "(up-compare-goal var380 c:> 0)")
    if number == 4077:
        # Never write SN 339 in an OR operand. A zero chat override would
        # otherwise assign Gaia even in a match with no human players.
        return """\t(defrule
\t\t(up-modify-sn 340 s:= 339)
\t\t(up-compare-goal rim-enemy > 0)
\t\t=>
\t\t(up-modify-sn 339 g:= rim-enemy)
\t\t(up-modify-sn 340 s:= 339))
"""
    return text


def forest_regroup(number, text):
    # Only 2498 chooses a random point around a defensive rally. Mark
    # this pass, not an attack, a retreat or a later group's destination.
    if number == 2409:
        return before(text, "(up-modify-goal vec229_y c:= -1)", "(set-goal rim-regroup-x -1)")
    if number == 2498:
        return text.rstrip()[:-1] + """
\t\t(up-copy-point rim-regroup-x vec229)
\t\t(up-modify-goal rim-regroup-x c:z/ 100)
\t\t(up-modify-goal rim-regroup-y c:z/ 100))
"""
    if number == 2615:
        return text.replace("(up-compare-goal vec229_x c:== -1)", """(or (up-compare-goal vec229_x c:== -1)
\t\t\t(and (and (or (map-type 12) (map-type 196)) (up-compare-goal var93 c:== 7))
\t\t\t     (and (up-compare-goal rim-regroup-x c:>= 0)
\t\t\t          (or (up-point-distance vec225 vec231 c:<= 400)
\t\t\t              (or (not (up-set-target-object search-local c: 0))
\t\t\t                  (up-path-distance rim-regroup-x 1 c:== 65535))))))""")
    return text


def wall_survey(number, text):
    if number == 5670:
        return before(text, "(not (up-can-build-line _true_ vec2Tmp113 c: palisade-wall))",
                      "(not (or (map-type 12) (map-type 196)))",
                      "(or (up-timer-status rim-quick-timer != timer-running)",
                      "    (up-point-distance vec2Tmp108 rim-quick-x > 1))")
    if number == 5672:
        return before(text, "(up-modify-goal vec2Tmp114_x c:+ 1)",
                      "(up-get-point position-map-size rim-map-x)", "(up-copy-point rim-quick-x vec2Tmp114)",
                      "(enable-timer rim-quick-timer 8)")
    if 5673 <= number <= 5676:
        return before(text, "(not (up-point-contains vec2Tmp114 c: class-villager))",
                      "(up-compare-goal vec2Tmp114_x >= 0)", "(up-compare-goal vec2Tmp114_y >= 0)",
                      "(up-compare-goal vec2Tmp114_x g:< rim-map-x)", "(up-compare-goal vec2Tmp114_y g:< rim-map-y)",
                      "(up-can-build-line _true_ vec2Tmp114 c: palisade-wall)")
    if number == 6042:
        return text.replace("(nand ", "(or (or (map-type 12) (map-type 196)) (nand ", 1).replace(
            "\n\t\t=>", ")\n\t\t=>")
    if number == 6056:
        return text.replace("(up-set-precise-target-point vec2Tmp167)", "(up-set-target-point vec2Tmp167)")
    if number == 6062:
        # A rounded division of a negative diagonal can yield (0,0).
        # Both adjacent axes must advance by at most one tile per step.
        return re.sub(r"\(up-get-point-distance vec21 vec2Tmp169 varTmp1849\).*?"
                      r"\(up-modify-goal vec2Tmp169_y g:/ varTmp1849\)",
                      "(up-modify-goal vec2Tmp169_x c:min 1)\n"
                      "\t\t(up-modify-goal vec2Tmp169_x c:max -1)\n"
                      "\t\t(up-modify-goal vec2Tmp169_y c:min 1)\n"
                      "\t\t(up-modify-goal vec2Tmp169_y c:max -1)", text, flags=re.S)
    if number == 6066:
        return text.replace('(chat-local-to-self "critical bug fjgh")',
                            '(up-log-data 0 "RI:P%d:WALLVECTOR" c: my-player-number)\n'
                            '\t\t(up-log-data 0 "RI:SEC=%d" g: timeSec)')
    if number in (6068, 6069, 6078, 6079, 6080):
        # DE evaluates both sides of logical operators. Check bounds as
        # separate facts before querying terrain, not inside the same NOR.
        point = {6068: "vec2141", 6069: "vec2142", 6078: "vec2147"}.get(number, "vec2Tmp173")
        facts = [f"(up-compare-goal {point}_{axis} >= 0)" for axis in "xy"]
        facts += [f"(up-compare-goal {point}_{axis} g:< vec2Tmp166_{axis})" for axis in "xy"]
        facts.append(f"(up-point-explored {point} != 0)")
        facts += [f"(not (up-point-contains {point} c: class-{resource}))"
                  for resource in ("tree", "gold-mine", "stone-mine")]
        return "\t(defrule\n\t\t" + "\n\t\t".join(facts) + "\n\t\t=>" + text.split("=>", 1)[1]
    if number == 6093:
        return before(text, "(up-full-reset-search)", "(up-bound-point vec2143 vec2143)",
                      "(up-bound-point vec2144 vec2144)")
    if number in (6094, 6095):
        return before(text, "=>", "(up-point-explored vec2143 != 0)")
    return text


def embedded_rules(path):
    source = path.read_text("ascii")
    rules = re.findall(r"(?ms)^\(defrule\b.*?^\)\n?", source)
    if not rules or len(rules) != source.count("(defrule") or any(text.count("(") - 1 > 32 for text in rules):
        raise ValueError(f"Unexpected rule layout in {path.name}")
    return rules


def local_wall_search():
    # Replace the sweep over every map object ID with two owner-scoped
    # searches. Don't index or take a remainder on an empty wall list.
    def walls(inactive):
        find = "up-find-status-local" if inactive else "up-find-local"
        setup = ["up-reset-search 1 0 0 0", "up-filter-status c: 2 c: 1"] if inactive else ["up-full-reset-search"]
        return orders.rule(["true"], [
            *setup, f"{find} c: class-wall c: 240", f"{find} c: class-gate c: 240",
            "up-remove-objects search-local 81 == 64", "up-remove-objects search-local 81 == 88",
            "up-clean-search search-local -1 0", "up-get-search-state vec41",
        ])

    return [walls(False), orders.rule(["up-compare-goal vec41_F >= 240"], ["up-jump-direct c: 6047"]),
            walls(True), orders.rule(["up-compare-goal vec41_F < 2"], ["up-jump-direct c: 6096"])]


def guard_rules():
    rules = embedded_rules(HERE / "guard.per")
    if len(rules) != 7:
        raise ValueError("Unexpected end-of-pass guard layout")
    return rules


def install_raids(rules):
    # 4861..4952 formerly chose one of two enemy counter tables. The
    # strategic path must jump past the field orders, even for unknown civs.
    weights = list(orders.weight_rules(rules, 4861, "array7", [
        "up-compare-sn 349 == 1", "or (up-compare-sn 349 == 2) (up-compare-sn 349 == 3)",
    ]))
    skip = [f"up-jump-direct c: {RAID_END}"]
    strategic = [orders.rule(["or (up-compare-sn 349 < 1) (up-compare-sn 349 > 3)"], skip),
                 *weights, orders.rule(["true"], skip)]
    field = embedded_rules(RAID)
    if len(strategic) != RAID_ENTRY - 4861 or any(t.count("(") - 1 > 32 for t in strategic):
        raise ValueError("Unexpected counter table layout")
    spare = RAID_END - RAID_ENTRY - len(field)
    if spare < 0 or "(up-jump-direct c: 9133)" not in field[-1]:
        raise ValueError("Raid rules must fit and return to the guard")
    rules[4861:RAID_ENTRY] = strategic
    rules[RAID_ENTRY:RAID_END] = field + [orders.rule(["true"], ["do-nothing"])] * spare


def resignation(number, text):
    # Reuse the host's two taunt slots. The early exit at 9722 leads to
    # 9728, before either GG, the resource tribute or timer 47 can fire.
    if number in (9721, 9728):
        command, locked, reply = (105, 0, "resign-auto") if number == 9721 else (104, 1, "no-resign")
        cancel = "\n\t\t(disable-timer 47)" if locked else ""
        return f"""\t(defrule
\t\t(taunt-detected any-human {command})
\t\t=>
\t\t(set-goal rim-fast-loss 0)
\t\t(set-goal rim-no-resign {locked}){cancel}
\t\t(up-chat-data-to-player this-any-human "RI:P%d:{reply}" c: my-player-number)
\t\t(acknowledge-taunt this-any-human {command})
\t\t(up-log-data 0 "RI:P%d:RESIGNMODE" c: my-player-number)
\t\t(up-log-data 0 "RI:SEC=%d" g: timeSec)
\t\t(up-log-data 0 "RI:LOCKED=%d" g: rim-no-resign))
"""
    if number == 9722:
        timer = "(up-timer-status 47 c:== timer-disabled)"
        text = before(text, "(up-modify-goal varTmp5551 g:%* varTmp5548)",
                      "(up-modify-goal varTmp5551 g:+ rim-fast-loss)")
        return text.replace(timer, f"(and {timer}\n"
                            "\t\t\t\t\t(and (goal rim-no-resign 0) (not (taunt-detected any-human 104))))")
    if number == 9729:
        return before(text, "=>", "(goal rim-no-resign 0)")
    return text


def adapt_rule(number, text, corners):
    if number == 3573:
        return before(text, "(disable-self)", "(set-goal rim-no-resign 0)", *orders.RESET,
                      "(up-reset-cost-data rim-raid-state)", "(up-reset-cost-data rim-expand-until)",
                      "(set-goal rim-wild-victim -1)")
    if number == 1562:
        return before(text, "(up-get-search-state vec41)",
                      "(up-remove-objects search-local 0 g:== rim-wild-victim)",
                      "(up-remove-objects search-local object_data-target-class-id == class-predator-animal)")
    if number == 1675:
        return text.replace("(up-compare-flag boolvar224 c:== 2)",
                            "(or (up-compare-flag boolvar224 c:== 2)\n"
                            "\t\t\t(or (up-compare-goal var95 <= 0) (up-timer-status rim-defend-timer == timer-running)))")
    if number == 2408:
        # A missing seat decodes to (0,0). Never randomize a search around
        # it and clamp the resulting army orders to the eight-tile border.
        return text.replace("(up-compare-goal var122 c:!= 2)", """(or (up-compare-goal var122 c:!= 2)
\t\t\t(and (up-compare-goal var93 == 6)
\t\t\t\t(or (up-timer-status rim-defend-timer == timer-running)
\t\t\t\t    (and (up-compare-goal vec228_x <= 0) (up-compare-goal vec228_y <= 0)))))""")
    if number == 4173:
        return text.replace("(up-compare-sn 351 c:!= -1)\n\t\t(up-compare-flag boolvar86 c:== 8388608)",
                            "(or (up-timer-status rim-defend-timer == timer-running)\n"
                            "\t\t\t(and (up-compare-sn 351 c:!= -1) (up-compare-flag boolvar86 c:== 8388608)))")
    if number == 4175:
        # The host has just isolated its attack bit. Change that bit only,
        # after saving the previous decision and before publishing the new one.
        return before(text, "(up-modify-flag boolvar79 g:+ var426)",
                      "(up-modify-goal var426 g:max rim-force)", "(up-modify-goal var426 g:- rim-hold)",
                      "(up-modify-goal var426 c:max 0)")
    if number == 6346:
        return text.replace("(nand ", "(or (goal rim-vils -1)\n\t\t\t(nand ").replace("100)))", "100))))")
    if number == 589:
        # 588 read the actual training building, even for non-stable units.
        return before(text, "=>", """(or (up-compare-goal rim-navy != -1)
\t\t\t(or (and (up-compare-goal varTmp2038 != dock) (up-compare-goal varTmp2038 != harbor))
\t\t\t    (or (up-compare-goal var832 == fishing-ship)
\t\t\t        (or (up-compare-goal var832 == trade-cog) (up-compare-goal var832 == transport-ship)))))""")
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
    if 5670 <= number <= 5676 or 6042 <= number <= 6095:
        text = wall_survey(number, text)
    if 6682 <= number <= 6743 or number in (6366, 8060, 8061):
        text = expansion(number, text)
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
    if 2409 <= number <= 2615:
        text = forest_regroup(number, text)
    if 3947 <= number <= 4077:
        text = player_positions(number, text)
    if 9114 <= number <= 9225:
        text = hunting(number, text)
    if 9721 <= number <= 9729:
        text = resignation(number, text)
    # Immortal uses flags 0..9. Keep its tag-9 cleanup, scouts and melee
    # clustering from taking back the DE groups held by breach/charge.
    if number in (3617, 3619):
        text = text.replace("object_data-tag c:< 9)", "object_data-tag c:!= 9)")
    if number in (8323, 8500, 8709, 8835):
        text = text.replace("object_data-tag c:== 9)", "object_data-tag c:>= 9)")
    if number in BATTLE_SELECTORS:
        text = before(text, BATTLE_SELECTORS[number], "(up-remove-objects search-local object_data-tag c:>= rim-battery)")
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
    orders.install(rules)
    install_raids(rules)
    rules[6043:6047] = local_wall_search()
    # 9132 skips the old full-ID boar scan. The only path into these
    # slots is now 9735 -> raid -> guard -> first extension rule (9736).
    rules[9133:9140] = guard_rules()
    rules[9735] = rules[9735].replace("(up-modify-goal ptimeMilli g:= timeMilli))",
                                      f"(up-modify-goal ptimeMilli g:= timeMilli)\n\t\t(up-jump-direct c: {RAID_ENTRY}))")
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
