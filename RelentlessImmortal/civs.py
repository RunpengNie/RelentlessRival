"""Civilization profiles for the DE tech trees added after Immortal v0.10f."""

from collections import defaultdict
import re
from typing import NamedTuple


class Profile(NamedTuple):
    number: int
    weights: str
    openings: tuple[int, int, int, int]
    raiders: int
    core: int
    unique: int
    slot: int
    techs: tuple[int, int, int]


# Open flank/solo, open pocket, walled flank/solo, walled pocket.
# Slot in the host's army vector: infantry 0, bows 3, cavalry 8.
# Techs: elite castle unit, Castle Age unique tech, Imperial Age unique tech.
PROFILES = {
    "SHU":        Profile(49, "briton",   (5, 19, 19, 19), -211, -299, -209, 0, (1064, 1069, 1070)),
    "WU":         Profile(50, "japanese", (8, 15, 19, 14), -211, -296, -208, 3, (1074, 1080, 1081)),
    "WEI":        Profile(51, "frankish", (3, 15, 15, 15), -211, -211, -210, 8, (1036, 1061, 1062)),
    "JURCHENS":   Profile(52, "magyar",   (2, 15, 15, 19), -298, -241, -205, 8, (991, 996, 997)),
    "KHITANS":    Profile(53, "tatars",   (2, 15, 19, 15), -298, -241, -204, 0, (1002, 1006, 1007)),
    "MUISCA":     Profile(57, "mayan",    (7, 19, 19, 17), -301, -299, -305, 3, (1364, 1365, 1366)),
    "MAPUCHE":    Profile(58, "mayan",    (11, 16, 19, 17), -302, -301, -306, 8, (1376, 1379, 1380)),
    "TUPI":       Profile(59, "mayan",    (5, 19, 19, 17), -301, -299, -307, 3, (1389, 1392, 1393)),
    "SAXONS":     Profile(60, "celtic",   (11, 15, 18, 14), -315, -296, -312, 0, (1462, 1491, 1464)),
    "VARANGIANS": Profile(61, "frankish", (4, 15, 15, 17), -315, -287, -313, 8, (1472, 1473, 1474)),
    "DANES":      Profile(62, "gothic",   (8, 19, 17, 14), -315, -296, -314, 0, (1482, 1484, 1483)),
}
OPENING_RULES = (4212, 4225, 4238, 4251)
TECH_RULES = {
    6867: ("elite-tech", "ri-britons-elite-longbowman"),
    7090: ("castle-tech", "ri-goths-anarchy"),
    7156: ("imperial-tech", "ri-franks-bearded-axe"),
}

SETTLEMENT = {
    "mill": 2556, "lumber-camp": 2556, "mining-camp": 2556,
    "militia": 2550, "eagle-scout": 2550, "militia-line": -301, "eagle-scout-line": -301,
    "ri-man-at-arms": 1402, "ri-long-swordsman": 1351, "ri-two-handed-swordsman": 1352,
    "ri-eagle-warrior": 1351, "ri-elite-eagle-warrior": 1352,
}
HEI_GUANG = {"knight": 1944, "knight-line": -211, "ri-cavalier": 1033,
             "trebuchet": 1942, "trebuchet-set": 1942}
STEPPE = {"knight": 1370, "knight-line": -241, "mangonel": 1904, "mangonel-line": -206, "ri-onager": 980}
MOUNTED = {"cavalry-archer": 2700, "cavalry-archer-line": -315, "ri-heavy-cavalry-archer": 1451}
BOLAS = {"cavalry-archer": 2569, "cavalry-archer-line": -302, "ri-heavy-cavalry-archer": 1378}
PASTURE = {"ri-horse-collar": 1014, "ri-heavy-plow": 1013, "ri-crop-rotation": 1012}
CAPABILITIES = {
    "INCAN": SETTLEMENT,
    "MUISCA": SETTLEMENT, "MAPUCHE": SETTLEMENT | BOLAS, "TUPI": SETTLEMENT,
    "SHU": HEI_GUANG | {"scorpion": 1962, "scorpion-line": 1962},
    "WU": HEI_GUANG,
    "WEI": HEI_GUANG | {"cavalry-archer": 1952, "cavalry-archer-line": 1952},
    "JURCHENS": STEPPE, "KHITANS": STEPPE | PASTURE,
    "SAXONS": MOUNTED, "VARANGIANS": MOUNTED, "DANES": MOUNTED,
}
REPLACEMENTS = set().union(*CAPABILITIES.values())


def aliases(constants):
    # The host compares a numeric civ ID at runtime, but DE selects a
    # single set of local unit/building IDs when loading the script.
    defaults = {name: constants[name] for name in sorted(REPLACEMENTS)}
    defaults.update({"farm-base": 4, "tc-extra": 2, "density": 0, "drop-price": 100,
                     "unique-slot": -1, "mounted-bows": 0, "core-line": -299, "new-civ": 0,
                     # DE stores defconst as signed 16-bit; INT32_MAX becomes -1 in both 6054 and 7263.
                     "stable-limit": 32767,
                     "treb-site": 82, "raid-default": -286})
    defaults.update({f"opening-{n}": 0 for n in OPENING_RULES})
    defaults.update({name: constants[original] for name, original in TECH_RULES.values()})
    for civ, changes in CAPABILITIES.items():
        values = defaults | changes
        if civ in PROFILES:
            profile = PROFILES[civ]
            values.update({f"opening-{n}": code for n, code in zip(OPENING_RULES, profile.openings)})
            values.update({name: tech for (name, _), tech in zip(TECH_RULES.values(), profile.techs)})
            values.update({"raid-default": profile.raiders, "unique-slot": profile.slot,
                           "core-line": profile.core, "new-civ": 1,
                           "mounted-bows": int("cavalry-archer" in changes or civ in ("JURCHENS", "KHITANS"))})
        if values["mill"] == 2556:
            values.update({"farm-base": -3, "tc-extra": 9, "density": 1, "drop-price": 125})
            if civ in PROFILES:
                values["stable-limit"] = 0
        if values["trebuchet"] == 1942:
            values["treb-site"] = 49
        yield f"#load-if-defined {civ}-CIV"
        yield from (f"(defconst rim-{k} {v})" for k, v in values.items())
        yield "#end-if"
    for civ in CAPABILITIES:
        yield f"#load-if-not-defined {civ}-CIV"
    yield from (f"(defconst rim-{k} {v})" for k, v in defaults.items())
    for _ in CAPABILITIES:
        yield "#end-if"


def _weight_match(match):
    predicate, template = match.groups()
    result = match[0]
    for profile in PROFILES.values():
        if profile.weights == template:
            result = f"(or {result} ({predicate} {profile.number}))"
    return result


def _army_cells(text):
    cells = dict(re.findall(r"\(up-modify-goal array7_(\d+) c:= (-?\d+)\)", text))
    for index in re.findall(r"\(up-add-point array7_(\d+) array7_\1 c: -1\)", text):
        cells[index] = cells[str(int(index) + 1)] = "0"
    return cells


def opening_weights(rules):
    """Transpose the three mutually exclusive branches before the 4766 overlay."""
    rows = defaultdict(list)
    guards = (
        "and (up-compare-sn 77 == 1) (up-compare-sn 75 < 120)",
        "or (up-compare-sn 77 == 2) (and (up-compare-sn 75 >= 120) (up-compare-sn 77 == 1))",
        "and (up-compare-sn 77 == 3) (up-compare-sn 75 < 210)",
    )
    initial = []
    apply = []
    for stage, (first, end) in enumerate(((4657, 4672), (4674, 4719), (4721, 4766))):
        # Unspecified cells inherit 4655, not zero. The later two defaults
        # also clear a pair with up-add-point X X c: -1.
        default = rules[first].split("(civ-selected")[0] if not stage else rules[first - 1]
        values = _army_cells(default)
        start = 1200 + 16 * stage
        base = []
        for i in range(16):
            source = f"c:= {values[str(i)]}" if str(i) in values else f"g:= array7_{i}"
            base.append(f"up-modify-goal {start + i} {source}")
        initial.append(base)
        apply.append([f"up-modify-goal array7_{i} g:= {start + i}" for i in range(16)])
        for text in rules[first:end]:
            name = re.search(r"\(civ-selected (\w+)\)", text)[1]
            actions = text.split("=>", 1)[1]
            cells = re.findall(r"\(up-modify-goal array7_(\d+) c:= (-?\d+)\)", actions)
            if not cells or len(cells) != actions.count("("):
                raise ValueError(f"Unexpected army weights for {name}")
            rows[name].extend(f"set-goal {start + int(i)} {value}" for i, value in cells)
    if len(rows) != 45:
        raise ValueError("Unexpected civilization count in opening table")
    yield from (("true", line) for line in initial)
    yield from ((f"civ-selected {name}", row) for name, row in rows.items())
    yield from zip(guards, apply)


def late_weights(rules):
    """The fifth overlay can run alone or on top of the fourth."""
    fourth = "or (up-compare-sn 77 == 4) (up-compare-sn 75 >= 210)"
    defaults = [_army_cells(rules[n]) for n in (4767, 4814)]
    rows, inherit = [], {}
    for a, b in zip(rules[4768:4813], rules[4815:4860]):
        name = re.search(r"\(civ-selected (\w+)\)", a)[1]
        if f"(civ-selected {name})" not in b:
            raise ValueError(f"Unpaired late army weights for {name}")
        early, late = _army_cells(a), _army_cells(b)
        actions = [f"set-goal {1200 + int(i)} {v}" for i, v in early.items()]
        actions.extend(f"set-goal {1216 + int(i)} {v}" for i, v in late.items())
        # Only a few cells are written by the fourth table but not the fifth.
        # Their input must survive if the fourth guard was false.
        for i in sorted(early.keys() - late.keys() - defaults[1].keys()):
            source = inherit.setdefault((i, early[i]), 1232 + len(inherit))
            actions.append(f"up-modify-goal {1216 + int(i)} g:= {source}")
        rows.append((f"civ-selected {name}", actions))
    for start, initial in zip((1200, 1216), defaults):
        actions = []
        for i in range(16):
            source = f"c:= {initial[str(i)]}" if str(i) in initial else f"g:= array7_{i}"
            actions.append(f"up-modify-goal {start + i} {source}")
        if start == 1200:
            actions.extend(f"up-modify-goal {slot} g:= array7_{i}" for (i, _), slot in inherit.items())
        yield "true", actions
    yield fourth, [f"set-goal {slot} {value}" for (_, value), slot in inherit.items()]
    yield from rows
    for guard, start in ((fourth, 1200), ("up-compare-sn 77 == 5", 1216)):
        yield guard, [f"up-modify-goal array7_{i} g:= {start + i}" for i in range(16)]


def _prepend(text, facts):
    return text.replace("(defrule\n", "(defrule\n\t\t" + "\n\t\t".join(facts) + "\n", 1)


def _observed(slot, lines, scale=1):
    # Rules 25/26 precede the host's division by 100, rule 28 follows it.
    yield f"(up-get-player-fact target unit-type-count {lines[0]} rim-observed)"
    for line in lines[1:]:
        yield f"(up-get-player-fact target unit-type-count {line} rim-extra)"
        yield "(up-modify-goal rim-observed g:+ rim-extra)"
    yield "(up-modify-goal var388 g:+ rim-observed)"
    if scale != 1:
        yield f"(up-modify-goal rim-observed c:* {scale})"
    yield f"(up-modify-goal array3_{slot} g:+ rim-observed)"


def _unique_lines(slot):
    return [p.unique for p in PROFILES.values() if p.slot == slot]


def strategy(number, text):
    # Never change the target's Knight, Steppe Lancer or Cavalry Archer
    # counts to the observer's equivalents. Add only formerly uncounted IDs.
    if number == 25:
        return _prepend(text, _observed(0, _unique_lines(0) + [-207, -311, -303, -304, 1974, 1976], 100))
    if number == 26:
        return _prepend(text, [*_observed(8, _unique_lines(8) + [-211], 100),
                               *_observed(3, [-302, -315, 1952], 142)])
    if number == 28:
        return _prepend(text, [*_observed(3, _unique_lines(3)), *_observed(1, [-301]),
                               *_observed(5, [1911]), *_observed(11, [-206, 1942, 1923]),
                               *_observed(12, [1962, 1980])])
    if number == 1661:
        counts = []
        for line in [-211, *_unique_lines(8)]:
            counts.extend([f"(up-get-player-fact target unit-type-count {line} rim-observed)",
                           "(up-modify-goal varTmp3826 g:+ rim-observed)"])
        return text.rstrip()[:-1] + "\n\t\t" + "\n\t\t".join(counts) + ")\n"
    if number in OPENING_RULES:
        # The original adds the matching old civilization's opening to zero.
        # Only new civilizations have a nonzero seed and none match old rows.
        return text.replace("(up-modify-sn 155 c:= 0)", f"(up-modify-sn 155 c:= rim-opening-{number})")
    if 4376 <= number <= 4381 or 4659 <= number <= 4703 or 4769 <= number <= 4813:
        return re.sub(r"\((civ-selected) ([a-z]+)\)", _weight_match, text)
    if 210 <= number <= 260 or 4861 <= number <= 4910 or 4954 <= number <= 4998:
        return re.sub(r"\((players-civ target) ([a-z]+)\)", _weight_match, text)
    if number in (4383, 5056):
        return text.replace("(civ-selected incan)", "(up-compare-const rim-mill == 2556)")
    if number == 5054:
        return text.replace("(civ-selected tatars)", "(or (civ-selected tatars) (civ-selected 53))")
    if number in TECH_RULES:
        # Reuse one score per technology, not the eligibility of the old
        # owner. The host still checks research status, cost and availability.
        name, original = TECH_RULES[number]
        text = text.replace(f"var47 c:= {original})", f"var47 c:= rim-{name})")
        if number != 6867:
            text = text.replace("(up-modify-goal var2080 g:= var44)", """(up-get-fact unit-type-count-total rim-core-line var2080)
\t\t(up-modify-goal var2080 c:* rim-new-civ)
\t\t(up-modify-goal var2080 g:max var44)""")
        return text
    if number in (7211, 7214, 7222):
        slot, template = {7211: (0, "sicilians"), 7214: (3, "briton"), 7222: (8, "georgians")}[number]
        return text.replace(f"(civ-selected {template})", f"""(or (civ-selected {template})
\t\t\t(and (up-compare-const rim-unique-slot == {slot})
\t\t\t     (and (building-type-count castle > 0) (up-train-site-ready c: my-unique-unit))))""")
    if number == 7216:
        return text.replace("(civ-selected turkish)", """(or (civ-selected turkish)
\t\t\t(and (up-compare-const rim-mounted-bows == 1) (unit-available rim-cavalry-archer)))""")
    if number in (7229, 7230):
        lines = [(p.unique, p.slot) for p in PROFILES.values()] + [(1911, 5)]
        if number == 7229:
            lines = [(-207, 0), (-311, 0), (1980, 12)]  # War Chariot in barrage mode.
        return _prepend(text, [fact for line, slot in lines for fact in (
            f"(up-get-fact unit-type-count-total {line} rim-observed)",
            f"(up-modify-goal array11_{slot} g:+ rim-observed)")])
    if number == 7246:
        return text.replace("(up-research-status c: ri-cavalier c:== research-complete)",
                            """(or (up-research-status c: ri-cavalier c:== research-complete)
\t\t\t(and (up-compare-const rim-knight == steppe-lancer)
\t\t\t     (up-research-status c: ri-elite-steppe-lancer == research-complete)))""")
    if number == 7263:
        # Opponent adjustments can re-enable cavalry even for a civ with
        # no Stable. Clamp the final demand, not the unit IDs passed to DE.
        return _prepend(text, [f"(up-modify-goal array10_{slot} c:min rim-stable-limit)"
                               for slot in range(6, 10)])
    if number == 7575:
        return text.replace("(building-type-count castle c:!= 0)", "(building-type-count rim-treb-site c:!= 0)")
    return text


# 1889 is the build/cost ID, not a countable plot. DE includes all pending
# foundations in 1897; only completed wetland pastures contribute to 1893.
PASTURE_READY = """(and (fe-idle-pasture-count == 0)
\t\t\t(and (up-pending-objects c: 1897 == 0)
\t\t\t     (and (up-pending-objects c: 1889 == 0) (up-compare-goal timeSec g:>= rim-pasture-after))))"""


def _plots(total=True, workers=False):
    fact = "building-type-count-total" if total else "building-type-count"
    yield f"(up-get-fact {fact} 1897 rim-field-slots)"
    yield f"(up-get-fact {fact} 1893 rim-wet-count)"
    yield "(up-modify-goal rim-field-slots g:+ rim-wet-count)"
    if workers:
        yield "(up-modify-goal rim-field-slots c:* 2)"


def pastures(number, text):
    """An address-for-address Khitan variant; ordinary farms keep the host path."""
    # Plot probes and worker searches use tile coordinates from up-get-point.
    if number in (850, 879, 912, 944, 6375, 9015):
        text = text.replace("up-set-precise-target-point", "up-set-target-point")
    if number == 490:
        # Same hook as the Settlement cooldown, mutually exclusive civs.
        text = text.replace("var672 == 2556", "var672 == 1889").replace("\n\t\t(set-goal rim-issued 1)", "")
    elif "farm" not in text and number != 9265:
        return text

    if number == 6207:
        # SNs 392/393 estimate food workers, not buildings or wood costs.
        text = _prepend(text, _plots(workers=True))
        text = re.sub(r"up-get-fact building-type-count-total farm (var70[89])",
                      r"up-modify-goal \1 g:= rim-field-slots", text)
    if number in (6232, 6971):
        # Only the difference (pending plots) is used; wet plots cancel.
        text = re.sub(r"(up-get-fact building-type-count(?:-total)?) farm ", r"\1 1897 ", text)
    if number == 6398:
        text = text.replace("unit-type-count-total class-farm", "building-type-count-total farm")
    if "(building-type-count-total farm " in text:
        labor = 6823 <= number <= 6833 or 8021 <= number <= 8023 or number in (9593, 9610)
        text = _prepend(text, _plots(workers=labor))
        text = text.replace("(building-type-count-total farm ", "(up-compare-goal rim-field-slots ")

    text = text.replace("(up-get-fact idle-farm-count ", "(up-get-fact 56 ")
    text = text.replace("(idle-farm-count ", "(fe-idle-pasture-count ")
    text = text.replace("(up-pending-objects c: farm ", "(up-pending-objects c: 1897 ")
    text = text.replace("var595 c:= farm)", "var595 c:= 1897)").replace("var595 c:== farm)", "var595 c:== 1897)")
    text = text.replace(" rice-farm ", " 1893 ").replace(" rice-farm)", " 1893)")
    if number == 839:
        text = text.replace("(up-pending-objects c: 1897 c:<= 6)", PASTURE_READY)
    if number == 846:
        text = text.replace("(not (up-can-build 0 c: farm))", f"(nand (can-build 1889) {PASTURE_READY})")
    if number == 6549:
        text = _prepend(text, [PASTURE_READY])
    if number in (6570, 9268):
        # 6570 also consumes the previous build's result and initializes
        # the next return value. Don't short-circuit those writes.
        text = text.replace("=>", f"{PASTURE_READY}\n\t\t(can-build 1889)\n\t\t=>")
    if number in (841, 864, 877, 893, 910, 926, 942, 958, 6549, 6570, 6768, 9268):
        text = re.sub(r"(?<![-\w])farm\b", "1889", text)
        text = text.replace("(up-can-build 0 c: 1889)", "(can-build 1889)")
    if number in (490, 864, 893, 926, 958, 9268):
        text = text.rstrip()[:-1] + """
\t\t(up-modify-goal rim-pasture-after g:= timeSec)
\t\t(up-modify-goal rim-pasture-after c:+ 5))
"""

    # Farm class also contains the pasture animals. Only use exact plot
    # IDs in our own searches, including the two focused on ourselves.
    side = "(?:local|remote)" if number in (850, 9013) else "local"
    text = re.sub(rf"(\(up-find-(?:status-)?{side} c:) (?:class-)?farm (c: \d+\))",
                  r"\1 1897 \2\n\t\t\1 1893 \2", text)
    if number == 9012:
        # fe-idle-pasture-count does not include a pasture with one herder.
        text = _prepend(text, [*_plots(total=False, workers=True),
                               "(up-get-fact unit-type-count 1891 rim-herders)",
                               "(up-get-fact unit-type-count 1892 rim-extra)",
                               "(up-modify-goal rim-herders g:+ rim-extra)"])
        text = text.replace("(fe-idle-pasture-count c:> 0)",
                            "(or (fe-idle-pasture-count > 0) (up-compare-goal rim-herders g:< rim-field-slots))")
        text = text.replace("unit-type-count-total villager-farmer g:!=", "up-compare-goal rim-herders g:<")
    if number == 9013:
        text = text.replace("object_data-tasks-count c:!= 0", "object_data-tasks-count c:>= 2")
        text = text.replace("(up-modify-goal varTmp5160 g:mod vec41_S)",
                            "(up-modify-goal vec41_S c:max 1)\n\t\t(up-modify-goal varTmp5160 g:mod vec41_S)")
    if number == 9265:
        text = text.replace("c: 357 c: 40", "c: 1894 c: 40")
        text = text.replace("\t\t(up-find-status-remote c: 1188 c: 40)\n", "")
    if number == 9267:
        # 9266 checked the depleted list. A lost target must also leave
        # zero local herders for 9268, never a stale reseed destination.
        return """\t(defrule
\t\t(up-modify-goal vec41_F c:= 0)
\t\t(up-compare-goal vec41_S > 0)
\t\t(up-modify-goal varTmp5340 g:= loopCounter)
\t\t(up-modify-goal varTmp5340 g:mod vec41_S)
\t\t(up-set-target-object search-remote g: varTmp5340)
\t\t=>
\t\t(up-get-point position-curr-object vec2Tmp652)
\t\t(up-set-target-point vec2Tmp652)
\t\t(up-filter-distance c: -1 c: 2)
\t\t(up-find-local c: 1891 c: 240)
\t\t(up-find-local c: 1892 c: 240)
\t\t(up-remove-objects search-local object_data-tasks-count c:!= 0)
\t\t(up-get-search-state vec41))
"""
    return text.replace("object_data-villager-type c:== lid_villager-farmer",
                        "object_data-target-class-id c:== class-farm")
