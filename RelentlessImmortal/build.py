"""Build a local, standalone AI from the user's unmodified Immortal v0.10f."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

if __package__:
    from . import civs, orders
else:
    import civs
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
RELEASE_13 = HERE.parent / "RelentlessImmortal-0.0.2-civs.zip"
RELEASE_13_SHA256 = "a1a51254106d3b7cabb39bebdd2de998ec46483853180e8e7c94cf3fdaed6b3f"
RULE = re.compile(r"(?m)^\t; Rule #(\d+)\n")
JUMPS = re.compile(r"\((?:up-jump-(?:direct|rule)|up-modify-goal ___ra\d+___) [^)]+\)")

# Local capabilities only: never substitute the observer's units for an enemy's.
LOCAL = re.compile(
    r"\((?:up-(?:find-(?:status-)?local|pending-objects|pending-placement|reset-placement|"
    r"can-build|build|add-object-cost|train|can-train|research-status|get-fact|"
    r"train-site-ready|compare-const|get-object-type-data|"
    r"modify-goal \w+ c:=|modify-sn (?:170|171) c:=)|building-type-count(?:-total)?) [^()\"\n]*\)"
)
TOKEN = re.compile(r"(?<![\w-])(?:" + "|".join(sorted(civs.REPLACEMENTS)) + r")(?![\w-])")
DRIVE_PREY = {3605, 8485, 8503, 8910, 9032}
QUICK_WALL = {5656, 5657, 5673, 5674, 5675, 5676}
MODULES = ("economy", "forest", "relics", "breach", "charge", "handicap")
RAID_ENTRY = 4911
RAID_END = 4953
RAID = HERE / "raid.per"
FIELD_ENTRY = 6042
FIELD_END = 6119
FIELD = HERE / "field.per"
TEAM_ENTRY = 4708
TEAM_END = 4766
TEAM = HERE / "battle.per"
SUPPORT = HERE / "support.per"
SUPPORT_ENTRY = 4817
MARCH_ENTRY = 4850
SUPPORT_END = 4860
TREB = HERE / "treb.per"
SIEGE = HERE / "siege.per"
WALL_ENTRY = 1976
RAM_ENTRY = 1987
ESCORT_ENTRY = 2002
WALL_END = 2007
BUILD_ORDER_ENTRY = 7706
GAP = HERE / "passage.per"
GAP_ENTRY = 7763
GAP_NEXT = 7767
BATTERY = HERE / "battery.per"
BATTERY_ENTRY = 7787
BATTERY_END = 7814
SCREEN_ENTRY = 6109
SCREEN_END = 6114
LATE_ORDER_ENTRY = 7820
ROAM_ENTRY = 7835
ROAM_END = 7844
TRIBUTE_ENTRY = 8079
GAP_CHECK = 8093
FRONTIER = HERE / "frontier.per"
FRONTIER_ENTRY = 8102
FRONTIER_END = 8167
# Each search state occupies four consecutive goals, including the two last-count fields.
HOOKS = {"rim-neighbors": 730, "rim-kinds": 732, "rim-hunt-local": 734,
         "rim-seat": 701, "rim-time": 702, "rim-home-x": 706, "rim-home-y": 707,
         "rim-local": 712, "rim-remote": 714, "rim-no-escrow": 717,
         "rim-watch": 821, "rim-wave": 823, "rim-home-scan": 863,
         # Embedded battle and batch rules load before breach.per and charge.per.
         "rim-wall-id": 723, "rim-slot": 724, "rim-siege-timer": 88, "rim-strength": 875, "rim-round": 847,
         "rim-front": 839, "rim-need": 840, "rim-radius": 843, "rim-wall-start": 846,
         "rim-next-group": 904, "rim-batch-start": 906, "rim-shooter": 851, "rim-victim": 852,
         "rim-contact-x": 857, "rim-contact-y": 858,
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
         "rim-market-orders": 943, "rim-market-side": 944,
         "rim-observed": 945, "rim-field-slots": 946, "rim-wet-count": 947,
         "rim-herders": 948, "rim-pasture-after": 949, "rim-extra": 950,
         "rim-quick-timer": 80, "rim-market-timer": 97, "rim-direction-timer": 100,
         "rim-quarry": 822, "rim-alert": 862, "rim-riders": 18, "rim-breach-timer": 87, "rim-rest-timer": 56}
BATTLE_SELECTORS = {
    1115: "(up-create-group 0 0 c: 8)",  # Common clustering entry.
    8287: "(up-remove-objects search-local object_data-action c:!= actionid-explore)",
    8626: "(up-set-precise-target-point vec25)",
}


def aliases(constants):
    lines = [f"(defconst {key} {value})" for key, value in HOOKS.items()]
    lines.extend(civs.aliases(constants))
    lines.extend(f"(defconst {key} {value})" for key, value in orders.GOALS.items())
    for path in (RAID, FIELD, TEAM, TREB, SIEGE, SUPPORT, GAP, BATTERY, FRONTIER):
        lines.append(path.read_text("ascii").partition("(defrule")[0].rstrip())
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
        text = before(text, "=>", "(or (up-compare-const rim-mill != 2556) (up-compare-goal rim-budgeted == 0))")
        return before(text, "(up-setup-cost-data _false vec412)", "(set-goal rim-budgeted 1)")
    if number == 6426:
        text = before(text, "(up-modify-goal vec412_W c:+ 100)",
                      "(or (up-compare-const rim-mill != 2556) (and (up-compare-goal rim-budgeted == 0)",
                      "    (building-type-count-total 2556 == 0)))")
        text = text.replace("vec412_W c:+ 100)", "vec412_W c:+ rim-drop-price)")
        text = before(text, "(up-compare-flag boolvar615 c:!= 8388608)", "(up-modify-goal rim-budgeted c:= 1)")
    # Unpositioned fallback orders would bypass the site checks, even for
    # the first settlement. Keep the regular placement code for other civs.
    if number in (6414, 6426, 6428, 6429, 6784):
        return before(text, "=>", "(up-compare-const rim-mill != 2556)")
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
\t\t\t(and (up-compare-const rim-mill == 2556) (building-type-count-total 2556 > 0)))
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
        return before(text, "=>", "(up-compare-const rim-mill != 2556)")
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
    return text


def market(number, text):
    if number == 3591:
        return before(text, "(up-modify-sn sn-boar-lure-destination c:= 0)",
                      "(set-goal rim-market-orders 0)", "(set-goal rim-market-side 0)")
    if number == 7201:
        # Guilds discounts commodity trades, not tribute. Keep the host's
        # tech scoring, but allow sustained demand in team games too.
        return """\t(defrule
\t\t(current-age == imperial-age)
\t\t(up-compare-goal rim-market-orders >= 6)
\t\t(up-timer-status rim-direction-timer == timer-running)
\t\t(up-timer-status rim-defend-timer != timer-running)
\t\t(food-amount >= 600)
\t\t(gold-amount >= 400)
\t\t(up-can-research 0 c: ri-guilds)
\t\t=>""" + text.split("=>", 1)[1]
    if number == 8070:
        # 8069 checked the planned fortification cost. Reuse the first of
        # the two castle orders to measure the gap, not to stockpile stone.
        return orders.rule(["true"], ["up-modify-goal varTmp3301 g:= vec414_S",
                                      "up-modify-goal varTmp3301 g:- vec45_S"])

    order = re.search(r"\(up-(buy|sell)-commodity c: (food|wood|stone) c: 100\)", text)
    if not order:
        return text
    direction, resource = order.groups()
    side = 1 if direction == "buy" else 2
    rebuild = number in (8067, 8068)
    checks = ["(up-timer-status rim-market-timer != timer-running)"]
    if not rebuild:
        checks.extend(["(building-type-count town-center > 0)",
                       f"(or (up-compare-goal rim-market-side == {side})",
                       "    (up-timer-status rim-direction-timer != timer-running))"])

    if number <= 8050:
        # vec45 includes resources being carried home; vec425 is the
        # surplus after planned expenses. Don't trade just to balance stock.
        checks.append("(or (up-compare-sn 352 > 1) (current-age == imperial-age))")
        if direction == "sell":
            stock = "F" if resource == "food" else "W"
            checks.extend(["(up-compare-goal vec45_G < 75)", "(up-compare-goal vec425_G < 0)",
                           f"(up-compare-goal vec425_{stock} >= 300)"])
        elif resource == "stone":
            checks.extend(["(building-type-count-total town-center s:< 363)",
                           "(up-pending-objects c: town-center-foundation == 0)",
                           "(up-compare-goal vec45_S < 100)", "(gold-amount >= 400)",
                           "(commodity-buying-price stone < 200)"])
        else:
            stock, floor = ("F", 50) if resource == "food" else ("W", 60)
            checks.extend([f"(up-compare-goal vec45_{stock} < {floor})", "(gold-amount >= 350)",
                           f"(commodity-buying-price {resource} < 150)"])
    elif number in (8060, 8061):
        # 8058 reserves the actual age-up gold. Normally buy only the last
        # lot, retaining the late starvation escape when gold is plentiful.
        limit, advance = (300, "ri-castle-age") if number == 8060 else (350, "ri-imperial-age")
        text = text.replace(f"(up-compare-goal vec4108_F c:< {limit})", """(or (up-compare-goal vec4108_F <= 100)
\t\t\t(and (and (up-compare-goal timeSec >= 1500) (unit-type-count villager >= 45))
\t\t\t     (and (wood-amount >= 450) (gold-amount >= 450))))""")
        checks.append(f"(up-research-status c: {advance} == research-available)")
    elif direction == "sell":
        # Never sell food needed to advance, or sell wood just to buy food.
        advance = "ri-castle-age" if number in (8062, 8064) else "ri-imperial-age"
        price = {"food": "var2614", "wood": "var2615", "stone": "var2616"}[resource]
        if number != 8072:
            text = "\t(defrule\n\t\t" + text[text.index("(up-compare-goal varTmp3299 c:< 100)"):]
        else:
            checks.append("(up-compare-goal vec414_S <= 100)")
        checks.extend([f"(up-research-status c: {advance} == research-available)",
                       "(up-compare-goal vec4108_G > 10)", f"(up-compare-goal vec4108_G g:<= {price})",
                       f"(up-compare-goal vec4107_F <= {-100 if resource == 'food' else 0})"])
    elif rebuild:
        checks.append("(building-type-count-total town-center == 0)")
        if resource == "stone":
            # No nearby stone mine is not itself a shortfall (original 8067).
            text = orders.rule(["up-compare-goal vec45_S g:< vec414_S", "up-compare-goal vec45_S < 100"],
                               ["up-buy-commodity c: stone c: 100", "up-modify-flag boolvar734 c:+ 8388608"])
    elif number == 8071:
        text = orders.rule(["building-type-count-total castle == 0",
                            "up-compare-goal varTmp3301 > 0", "up-compare-goal varTmp3301 <= 100",
                            "or (up-compare-sn 352 > 1) (current-age == imperial-age)",
                            "gold-amount >= 400", "up-compare-goal var2613 < 185"],
                           ["up-buy-commodity c: stone c: 100", "up-modify-flag boolvar734 c:+ 8388608"])

    # 8051 resets the host's per-pass flag, and 8072 ignores it altogether.
    # One shared timer must therefore guard every actual order, on both sides.
    permission = f"(can-{direction}-commodity {resource})"
    if f"\n\t\t{permission}\n" not in text:
        checks.append(permission)
    text = before(text, "=>", *checks)
    return before(text, order[0], f"(enable-timer rim-market-timer {8 if rebuild else 30})",
                  "(enable-timer rim-direction-timer 90)", f"(set-goal rim-market-side {side})",
                  "(up-modify-goal rim-market-orders c:+ 1)")


def early_food(number, text):
    # Bypass the settlement score for the opening ring. 861 tries all eight
    # close TC footprints, then 862 still has the normal mill fallback.
    close_first = ("(and (up-compare-const rim-mill == 2556) (and (current-age <= feudal-age) "
                   "(building-type-count-total farm < 6)))")
    if number == 854:
        return text.replace("(up-compare-goal var1659 c:== -1)",
                            f"(or (up-compare-goal var1659 c:== -1) {close_first})")
    if number == 861:
        return before(text, "=>", "(or (up-compare-const rim-mill != 2556)",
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


def quick_wall(number, text):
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
    return text


def embedded_rules(path):
    source = path.read_text("ascii")
    rules = re.findall(r"(?ms)^\(defrule\b.*?^\)\n?", source)
    if not rules or len(rules) != source.count("(defrule") or any(text.count("(") - 1 > 32 for text in rules):
        raise ValueError(f"Unexpected rule layout in {path.name}")
    return rules


def field_rules():
    # 6033 and the fall-through from 6040 must both skip the retired
    # wall removals. Combat enters at 6042 or 6098 after the home check.
    rules = embedded_rules(FIELD)
    returns = {6043: FRONTIER_ENTRY, 6088: 6116, 6097: 7842, 6100: 9968, 6104: 9969,
               6105: 9972, 6114: 9937, 6115: 9938, 6118: 6089}
    # The client recorded an advancing batch cursor but zero saved members.
    # Always store from index zero, with a literal ID, then consume the tagged prefix.
    batches = [orders.rule([f"goal rim-next-group {i}"], [
        f"up-create-group 0 0 c: {i}", f"up-get-group-size c: {i} rim-slot",
        f"up-modify-group-flag 1 c: {i}", f"up-remove-objects search-local 73 == {i}",
        "up-get-search-state rim-local", "up-modify-goal rim-batch-start g:- rim-local",
        "up-modify-goal rim-saved g:+ rim-slot", f"up-jump-direct c: {SCREEN_END}"]) for i in range(10, 13)]
    _, screen = battery_rules()
    rules[6106 - FIELD_ENTRY:6106 - FIELD_ENTRY] = batches + screen
    if len(rules) != FIELD_END - FIELD_ENTRY or any(
            f"(up-jump-direct c: {target})" not in rules[address - FIELD_ENTRY]
            for address, target in returns.items()):
        raise ValueError("Field rules must fit and return to the original combat addresses")
    skip = orders.rule(["true"], [f"up-jump-direct c: {FIELD_END}"])
    return [skip, *rules]


def team_rules():
    rules = embedded_rules(TEAM)
    if len(rules) != TEAM_END - TEAM_ENTRY or f"(up-jump-direct c: {SUPPORT_ENTRY})" not in rules[-1]:
        raise ValueError(f"Invalid battlefield layout: {len(rules)} rules")
    return rules


def siege_rules():
    rules = embedded_rules(SIEGE)
    returns = {1976: WALL_END, 1977: WALL_END, RAM_ENTRY - 1: WALL_END,
               ESCORT_ENTRY - 1: MARCH_ENTRY, ESCORT_ENTRY: 9944, 2003: 9946, 2005: 9946, 2006: 9946}
    if len(rules) != WALL_END - WALL_ENTRY or any(
            f"(up-jump-direct c: {target})" not in rules[address - WALL_ENTRY]
            for address, target in returns.items()):
        raise ValueError("Invalid wall search, ram or escort return address")
    return rules


def support_rules():
    rules = embedded_rules(SUPPORT)
    if (len(rules) != SUPPORT_END - SUPPORT_ENTRY
            or "(up-jump-direct c: 7791)" not in rules[4834 - SUPPORT_ENTRY]
            or "(up-jump-direct c: 4844)" not in rules[4841 - SUPPORT_ENTRY]
            or "(up-jump-direct c: 7795)" not in rules[4836 - SUPPORT_ENTRY]
            or "(up-jump-rule -1)" not in rules[4842 - SUPPORT_ENTRY]
            or "(up-jump-direct g: rim-aim-return)" not in rules[4843 - SUPPORT_ENTRY]
            or "(up-jump-direct c: 9878)" not in rules[MARCH_ENTRY - SUPPORT_ENTRY - 1]
            or "(up-jump-direct c: 9923)" not in rules[-1]):
        raise ValueError(f"Invalid support or ram march layout: {len(rules)} rules")
    return rules


def build_order_rules(rules, first, stop, resume):
    """Keep the host's loader and all coefficients; share the empty stone column."""
    stone = stop - 2
    packed = []
    for index in range(first, resume, 6):
        guard, *columns, tail = rules[index:index + 6]
        plan = re.search(r"\(up-compare-sn 162 c:!= (\d+)\)", guard)
        if (not plan or f"(up-jump-direct c: {index + 6})" not in guard
                or "(up-modify-goal vec411_S g:= var2561)" not in tail):
            raise ValueError(f"Unexpected build order dispatch at {index}")
        for offset, column in enumerate(columns):
            # The leading up-modify-goal was a fact in an unconditional rule.
            # Execute it only for the selected plan, before the other writes.
            ops = re.findall(r"\(([^()]+)\)", column)
            if (not all(op.startswith("up-modify-goal ") for op in ops[:-2])
                    or ops[-2:] != [f"up-modify-goal ___ra1___ c:= {index + offset + 2}",
                                    "up-jump-direct c: _fcn_dynamic_load_BO"]):
                raise ValueError(f"Unexpected build order column at {index + offset + 1}")
            if offset == 3:
                if ops[:-2] != ["up-modify-goal vec411_G g:= var2561", "up-modify-goal var2559 c:= 0"]:
                    raise ValueError("Cannot share a nonempty stone column")
                continue
            dest = stone if offset == 2 else first + len(packed) + 1
            ops[-2] = f"up-modify-goal ___ra1___ c:= {dest}"
            packed.append(orders.rule([f"up-compare-sn 162 == {plan[1]}"], ops))
    packed.extend([
        orders.rule(["true"], [f"up-jump-direct c: {resume}"]),
        orders.rule(["true"], ["up-modify-goal vec411_G g:= var2561", "up-modify-goal var2559 c:= 0",
                               f"up-modify-goal ___ra1___ c:= {stone + 1}", "up-jump-direct c: _fcn_dynamic_load_BO"]),
        orders.rule(["true"], ["up-modify-goal vec411_S g:= var2561", f"up-jump-direct c: {resume}"]),
    ])
    if len(packed) != stop - first or any(s.count("(") - 1 > 32 for s in packed):
        raise ValueError("Invalid build order column layout")
    return packed


def passage_rules():
    rules = embedded_rules(GAP)
    split = BATTERY_ENTRY - GAP_ENTRY
    if len(rules) != split + FRONTIER_ENTRY - GAP_CHECK:
        raise ValueError(f"Unexpected passage layout: {len(rules)}")
    return rules[:split], rules[split:]


def battery_rules():
    battery = embedded_rules(BATTERY)
    split = BATTERY_END - BATTERY_ENTRY
    if (len(battery) != split + SCREEN_END - SCREEN_ENTRY
            or "(up-jump-direct c: 4835)" not in battery[split + 1]
            or "(up-jump-direct c: 7798)" not in battery[-1]):
        raise ValueError("Unexpected battery and screen layout")
    return battery[:split], battery[split:]


def frontline_rules():
    gap, _ = passage_rules()
    battery, _ = battery_rules()
    if (len(battery) != BATTERY_END - BATTERY_ENTRY
            or f"(up-jump-direct c: {GAP_CHECK})" not in gap[1]
            or "(up-jump-direct c: 9957)" not in gap[GAP_NEXT - GAP_ENTRY]
            or "(up-jump-direct c: 9957)" not in gap[-1]
            or "(up-jump-direct c: 9944)" not in battery[7790 - BATTERY_ENTRY]
            or "(up-jump-direct c: 6109)" not in battery[7794 - BATTERY_ENTRY]
            or "(up-jump-direct c: 4837)" not in battery[7795 - BATTERY_ENTRY]
            or "(up-jump-direct c: 6111)" not in battery[7797 - BATTERY_ENTRY]
            or "(up-jump-direct c: 9984)" not in battery[-1]):
        raise ValueError(f"Unexpected passage/battery layout: {len(gap)}, {len(battery)}")
    return gap + battery


def frontier_rules():
    _, checks = passage_rules()
    rules = embedded_rules(FRONTIER)
    split = FRONTIER_END - FRONTIER_ENTRY
    patrol, roam = rules[:split], rules[split:]
    if (len(roam) != ROAM_END - ROAM_ENTRY
            or "(up-jump-direct c: 7783)" not in checks[-1]
            or f"(up-jump-direct c: {ROAM_ENTRY})" not in patrol[8104 - FRONTIER_ENTRY]
            or "(up-jump-direct c: 7839)" not in patrol[8132 - FRONTIER_ENTRY]
            or "(up-set-group search-local c: rim-patrol)" not in patrol[8160 - FRONTIER_ENTRY]
            or "(up-jump-direct c: 6044)" not in patrol[-1]
            or "(up-jump-direct c: 8105)" not in roam[3]
            or f"(up-jump-direct c: {TEAM_ENTRY})" not in roam[-1]):
        raise ValueError(f"Unexpected frontier layout: {len(patrol)}, {len(roam)}")
    return checks + patrol, roam


def tribute_rules(rules):
    """The eight unrolled 11-rule blocks use identical physical scratch goals."""
    first = rules[TRIBUTE_ENTRY:TRIBUTE_ENTRY + 11]
    rows = []
    for text in first:
        text = text.replace("player-1", "focus-player").replace(
            "up-compare-const 1 c:!= my-player-number", "up-compare-sn sn-focus-player-number c:!= my-player-number")
        # One new prologue moves the two timing exits and next-seat target by one.
        rows.append(text.replace("direct c: 8086)", "direct c: 8087)").replace("direct c: 8090)", "direct c: 8091)"))
    return [
        orders.rule(["true"], ["up-modify-goal rim-tribute-focus s:= sn-focus-player-number",
                               "set-strategic-number sn-focus-player-number 1"]),
        *rows,
        orders.rule(["up-compare-goal var2619 > 0", "building-type-count market > 0",
                     "up-compare-sn sn-focus-player-number < 8"],
                    ["up-modify-sn sn-focus-player-number c:+ 1", "up-jump-direct c: 8080"]),
        orders.rule(["true"], ["up-modify-sn sn-focus-player-number g:= rim-tribute-focus",
                               f"up-jump-direct c: {FRONTIER_END}"]),
    ]


def install_battle(rules):
    weights = [orders.rule([guard], actions) for guard, actions in civs.opening_weights(rules)]
    weights.append(orders.rule(["true"], [f"up-jump-direct c: {TEAM_END}"]))
    trebs = embedded_rules(TREB)
    if len(weights) != TEAM_ENTRY - 4656 or len(trebs) != 11:
        raise ValueError("Unexpected opening weights or trebuchet layout")
    late = [orders.rule([guard], actions) for guard, actions in civs.late_weights(rules)]
    late.append(orders.rule(["true"], [f"up-jump-direct c: {SUPPORT_END}"]))
    if len(late) != SUPPORT_ENTRY - TEAM_END or any(t.count("(") - 1 > 32 for t in late):
        raise ValueError("Unexpected late army weight layout")
    rules[4656:TEAM_END] = weights + team_rules()
    rules[TEAM_END:SUPPORT_END] = late + support_rules()
    # Only the two trebuchet forms use role 2. Leave ram and cannon micro intact.
    rules[2889] = orders.rule(["up-compare-goal var121 == 2"], [f"up-jump-direct c: {BATTERY_ENTRY}"])
    rules[2943:2954] = trebs
    rules[WALL_ENTRY:WALL_END] = siege_rules()
    patrol, roam = frontier_rules()
    # Plan 20 has real stone weights, so leave its six rules untouched.
    opening = build_order_rules(rules, BUILD_ORDER_ENTRY, GAP_ENTRY, BATTERY_END)
    rules[BUILD_ORDER_ENTRY:BATTERY_END] = opening + frontline_rules()
    rules[LATE_ORDER_ENTRY:ROAM_END] = build_order_rules(rules, LATE_ORDER_ENTRY, ROAM_ENTRY, ROAM_END) + roam
    rules[TRIBUTE_ENTRY:FRONTIER_END] = tribute_rules(rules) + patrol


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
    text = civs.strategy(number, text)
    if orders.ENTRY <= number < orders.TABLE:
        # Chat production has explicit line aliases. Command 103 still needs
        # a tree-cutting Onager, not the local equivalent for general siege.
        return text
    if number == 3573:
        return before(text, "(disable-self)", "(set-goal rim-no-resign 0)", *orders.RESET,
                      "(up-reset-cost-data rim-raid-state)", "(up-reset-cost-data rim-expand-until)",
                      "(set-goal rim-wild-victim -1)")
    if number == 3591:
        text = before(text, "(up-modify-sn sn-target-point-adjustment c:= 5)",
                      "(set-goal rim-pasture-after 0)", "(set-goal rim-rock-log 0)",
                      "(up-reset-cost-data rim-ram-food)", "(set-goal rim-ram-priority 0)",
                      "(up-reset-cost-data rim-parry-id)", "(up-reset-cost-data rim-treb-food)",
                      "(up-reset-cost-data rim-treb-save)", "(set-goal rim-road-last -1)",
                      "(set-goal rim-push-open 0)", "(set-goal rim-push-until 0)",
                      "(set-goal rim-battery-safe 0)", "(set-goal rim-keep-id -1)", "(set-goal rim-gun-id -1)",
                      "(up-reset-cost-data rim-claim)", "(set-goal rim-flank-side 16)",
                      "(set-goal rim-avoid-until 0)", "(set-goal rim-bank-wood -1)",
                      "(set-goal rim-mine-after 0)", "(set-goal rim-roam-turn 0)", "(set-goal rim-roam-until 0)",
                      "(up-get-point position-self rim-avoid-x)",
                      "(set-goal rim-civic-weight 0)", "(set-goal rim-fort-weight 0)", "(set-goal rim-fort-request 0)",
                      "(up-get-point position-self rim-colony-x)", "(up-get-point position-self rim-rampart-x)")
    if number == 3592:
        return before(text, "(up-set-timer c: 1 c: 0)", "(set-goal rim-host-siege 0)",
                      "(set-goal rim-aim-next rim-aim-first)")
    if number in (7576, 7579, 7582):
        # DE may not expose an order to pending/total counts until the next pass.
        text = before(text, f"(up-jump-direct c: {number + 2})", "(set-goal rim-host-siege 1)")
    if number == 6271:
        # The host releases its escrow at 7690, before our end-of-pass order.
        return before(text, "(up-modify-goal ___ra1___ c:= 6272)",
                      "(up-modify-goal vec412_W g:max rim-treb-wood)",
                      "(up-modify-goal vec412_G g:max rim-treb-gold)")
    if number == 2777:
        # Recheck the rebuilt list before 2778's empty-list exit, not inside
        # the cycling fire loop where removing the final target breaks modulo.
        return before(text, "(up-get-search-state vec41)",
                      "(up-remove-objects search-remote 2 == 927)",
                      "(up-remove-objects search-remote 2 == 939)")
    if number in (6544, 6567):
        return before(text, "(up-compare-flag boolvar157 c:== 1073741824)",
                      "(or (goal rim-ram-priority 0) (building-type-count-total archery-range < 2))")
    if number == 7467:
        # This independent military builder uses the highest-scoring building.
        return text.replace("(up-compare-goal timeSec c:> 4)", """(and (up-compare-goal timeSec c:> 4)
\t\t\t(not (and (goal rim-ram-priority 1)
\t\t\t\t(and (up-compare-goal var2276 == archery-range) (building-type-count-total archery-range >= 2)))))""")
    if number == 6966:
        # The host has already budgeted housing, villagers, the first TC and
        # farms. Keep that floor across 495's reset and 7690's escrow release.
        return before(text, "(up-modify-goal ___ra1___ c:= 6967)",
                      "(up-modify-goal vec412_W g:max rim-ram-wood)",
                      "(up-modify-goal vec412_G g:max rim-ram-gold)",
                      "(up-modify-goal vec412_F g:max rim-ram-food)",
                      "(up-modify-goal rim-bank-wood g:= vec444_W)",
                      "(up-modify-goal rim-bank-wood g:+ vec412_W)",
                      "(up-modify-goal rim-bank-wood c:+ rim-drop-price)",
                      "(up-modify-goal rim-bank-wood c:+ 100)",
                      "(up-modify-goal rim-bank-food g:= vec444_F)",
                      "(up-modify-goal rim-bank-food g:+ vec412_F)",
                      "(up-modify-goal rim-bank-food c:+ 20)")
    if number == 2876:
        return before(text, "=>", "(up-research-status c: ri-britons-warwolf == research-complete)")
    if number == 2887:
        return before(text, "=>", "(up-compare-goal var121 != 2)")
    if number == 2937:
        return before(text, "(up-get-object-data object_data-class-id varTmp4892)",
                      "(up-get-object-data 0 rim-engine)", "(up-get-point position-object rim-hull-x)",
                      "(set-goal rim-return-fire -1)", "(set-goal rim-aimed-class -1)",
                      "(up-get-object-data 35 rim-hull-hit)", "(up-modify-goal rim-hull-hit g:max rim-hold)",
                      "(up-modify-goal rim-hull-hit g:max rim-move)")
    if number in (2958, 2973, 2975, 2977, 2982, 2986, 2999):
        # Fire control must not cancel a transformation, chase, or aim at the ground.
        return before(text, "=>", "(up-compare-goal var121 != 2)")
    if number == 3000:
        return orders.rule(["up-compare-goal varTmp4895 g:!= varTmp4910",
                            "up-set-target-by-id g: varTmp4910",
                            """or (up-compare-goal var121 != 2)
            (or (and (and (goal rim-battery-safe 1)
                          (and (or (goal rim-wave 1) (up-compare-flag boolvar79 c:== 65536))
                               (up-point-distance rim-hull-x rim-nest-x <= 1)))
                     (or (up-object-data 2 == 954)
                         (or (up-compare-goal rim-keep-id < 0) (up-compare-goal varTmp4910 g:== rim-keep-id))))
                (and (up-object-data 2 == 954)
                     (or (up-point-distance rim-hull-x rim-home-x <= 6)
                         (up-compare-goal varTmp4910 g:== rim-return-fire))))"""], [
            "up-get-object-data 2 rim-aimed-class",
            "up-target-objects _true action-default formation-ignore stance-stand-ground",
            'up-log-data 0 "RI:P%d:GUNAIM" c: my-player-number',
            'up-log-data 0 "RI:SEC=%d" g: timeSec',
            'up-log-data 0 "RI:UNIT=%d" g: rim-engine',
            'up-log-data 0 "RI:CLASS=%d" g: varTmp4892',
            'up-log-data 0 "RI:VICTIM=%d" g: varTmp4910',
            'up-log-data 0 "RI:TYPE=%d" g: varTmp4911'])
    if number == 3001:
        # The leading write also runs on the ground-fire jump from 2999.
        return orders.rule(["up-modify-goal var3305 c:= 0", "up-compare-goal var121 == 2",
                            "goal rim-aimed-class 954", "up-compare-goal rim-aim-next >= rim-aim-first",
                            "up-compare-goal rim-aim-next < rim-aim-end"], [
            "up-set-indirect-goal g: rim-aim-next g: rim-engine", "up-modify-goal rim-aim-next c:+ 1"])
    if number in (3216, 3263):
        # The formation and the individual target can report different forms of the same line.
        target = "var134" if number == 3216 else "varTmp5091"
        return before(text, "=>", "(or (up-compare-const rim-mangonel != 280)",
                      "    (or (up-compare-goal timeSec g:>= rim-mass-until)",
                      "        (or (up-compare-goal rim-engaged >= 3)",
                      f"            (and (up-compare-goal {target} g:!= rim-mass-base)",
                      f"                 (up-compare-goal {target} g:!= rim-mass-upgrade)))))")
    if number == 4596:
        # 4594 already refreshed vec41. Remember a live attacker, not every fort or packed gun.
        return orders.rule([
            "up-compare-goal varTmp1213 == 954", "up-set-target-object search-remote g: var498",
            "up-object-data 5 == 600", "up-object-data 10 > 0", "up-object-target-data 20 == my-player-number",
            "up-object-target-data 10 > 0",
            "or (up-object-target-data 81 == 82) (up-object-target-data 81 == 109)",
            "up-get-object-data 8 rim-enemy-gun-x", "up-get-object-data 9 rim-enemy-gun-y",
            "up-point-explored rim-enemy-gun-x == 15"], [
            "up-get-object-data 0 rim-counter-id", "up-modify-goal rim-heavy-until g:= timeSec",
            "up-modify-goal rim-heavy-until c:+ 12"])
    if number == 7575:
        # Standard offensive purchases are made after live post/escort checks at 4838-4840.
        text = text.replace("(up-compare-const trebuchet c:> 0)", """(and (up-compare-const trebuchet c:> 0)
\t\t\t(or (up-compare-const rim-treb-site != 82)
\t\t\t    (and (and (up-compare-goal var2435 == 0) (up-compare-goal timeSec g:< rim-heavy-until))
\t\t\t         (and (and (up-compare-goal rim-hold == 0) (up-compare-goal rim-move == 0))
\t\t\t              (and (up-compare-goal rim-plan == 0) (up-pending-objects c: trebuchet == 0))))))""")
    if number == 7578:
        return text.replace("(up-compare-goal var2437 s:< 366)",
                            "(and (up-compare-goal rim-treb-save == 0) (up-compare-goal var2437 s:< 366))")
    if number == 7581:
        return text.replace("(up-compare-goal var2436 s:< 367)",
                            "(and (up-compare-goal rim-treb-save == 0) (up-compare-goal var2436 s:< 367))")
    if number == 4476:
        return before(text, "(up-modify-sn 363 c:max 1)", "(up-modify-sn 363 g:max rim-expand-goal)")
    if number == 6173:
        return before(text, "=>", "(goal rim-expand-goal 0)")
    if number == 6679:
        text = before(text, "(nand (and (up-compare-goal timeSec c:> 1)",
                      "(up-modify-sn 363 g:max rim-expand-goal)")
        return text.replace("(building-type-count-total town-center s:< 363)",
                            """(and (building-type-count-total town-center s:< 363)
\t\t\t\t(or (goal rim-ram-priority 0) (building-type-count-total town-center < 2)))""")
    # Bias only the first regular attempt. The initial expansion, emergency
    # castle, placement checks, quotas and fallback attempts stay with the host.
    if number in (6713, 6723):
        center = "vec2292" if number == 6713 else "vec2298"
        return before(text, "(up-jump-direct c: _fcn_placeBuildingOnResource)",
                      f"(up-lerp-percent {center} rim-colony-x g: rim-civic-weight)")
    if number == 7546:
        return before(text, "(up-jump-direct c: _fcn_place_fort_at_camp)",
                      "(up-lerp-percent vec2331 rim-rampart-x g: rim-fort-weight)")
    if number == 7512:
        return text.replace("(up-compare-flag boolvar695 c:== 8388608)",
                            "(or (goal rim-early-fort 1) (up-compare-flag boolvar695 c:== 8388608))")
    if number == 7529:
        return text.replace("(up-compare-goal varTmp3027 c:< 200)",
                            "(or (goal rim-early-fort 1) (up-compare-goal varTmp3027 c:< 200))")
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
    if 5670 <= number <= 5676:
        text = quick_wall(number, text)
    if 6682 <= number <= 6743 or number == 6366:
        text = expansion(number, text)
    if number in (3591, 7201) or 8034 <= number <= 8072:
        text = market(number, text)
    if (number == 435 or SUPPORT_ENTRY <= number < SUPPORT_END or BUILD_ORDER_ENTRY <= number < BATTERY_END
            or LATE_ORDER_ENTRY <= number < ROAM_END or TRIBUTE_ENTRY <= number < FRONTIER_END
            or FIELD_ENTRY - 1 <= number < FIELD_END or 6257 <= number <= 6268):
        return text

    def local_token(match):
        name = match[0]
        # A settlement counts once, not as three distinct age prerequisites.
        if number in (6423, 6439) and name in ("mill", "mining-camp"):
            return name
        # Both infantry orders can train Champi, but there is only one
        # queue and one army. Count it in the Eagle slot, not both slots.
        if number in (6202, 7226) and name in ("militia", "militia-line"):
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
        text = before(text, "=>", "(or (up-compare-const rim-mill != 2556) (up-can-train _true_ c: rim-eagle-scout))")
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
    install_battle(rules)
    rules[FIELD_ENTRY - 1:FIELD_END] = field_rules()
    # 9132 skips the old full-ID boar scan. The only path into these
    # slots is now 9735 -> raid -> guard -> first extension rule (9736).
    rules[9133:9140] = guard_rules()
    rules[9735] = rules[9735].replace("(up-modify-goal ptimeMilli g:= timeMilli))",
                                      f"(up-modify-goal ptimeMilli g:= timeMilli)\n\t\t(up-jump-direct c: {RAID_ENTRY}))")
    for number, old in enumerate(rules):
        new = adapt_rule(number, old, corners)
        khitan = civs.pastures(number, new)
        for variant in {new, khitan} - {old}:
            if variant.count("(defrule") != 1 or JUMPS.findall(variant) != JUMPS.findall(old):
                raise ValueError(f"Control flow changed at rule {number}")
            if re.sub(r'"[^"]*"', "", variant).count("(") - 1 > 32:
                raise ValueError(f"Rule {number} exceeds the engine limit")
        if khitan != new:
            # Exactly one rule at this address, including in multiplayer.
            new = (f"#load-if-defined KHITANS-CIV\n{khitan}#end-if\n"
                   f"#load-if-not-defined KHITANS-CIV\n{new}#end-if\n")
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


def recall_control(data):
    """Reproduce the original recall control from the archived 1.3 ZIP."""
    if hashlib.sha256(data).hexdigest() != RELEASE_13_SHA256:
        raise ValueError("Expected the original RI mod 1.3 archive; refusing to mix builds")
    entry = f"resources/_common/ai/{NAME}.per"
    command = b"    (up-target-point rim-danger-x action-attack-move -1 stance-defensive)\r\n"
    result = BytesIO()
    with ZipFile(BytesIO(data)) as base, ZipFile(result, "w") as control:
        host = base.read(entry)
        start = host.index(b"\t; Rule #9133\r\n")
        end = host.index(b"\t; Rule #9134\r\n", start)
        offset = host.index(command, start, end)
        host = host[:offset] + host[offset + len(command):]
        for item in base.infolist():
            control.writestr(item, host if item.filename == entry else base.read(item), compresslevel=9)
    return result.getvalue()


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control-9133", action="store_true",
                        help="Build the isolated RI 1.3 control ZIP without the home recall attack-move")
    if parser.parse_args().control_9133:
        output = RELEASE_13.with_name("RelentlessImmortal-0.0.2-9133-control.zip")
        archive = recall_control(RELEASE_13.read_bytes())
        with output.open("xb") as stream:
            stream.write(archive)
        print(f"Built RI 1.3 recall control in {output}")
    else:
        build()
