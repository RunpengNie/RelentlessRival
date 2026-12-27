"""Compile chat listeners into a fixed-size, separately entered region of the host."""

from pathlib import Path
import re


FIRST = 31
LIMIT = 261
ENTRY = FIRST + 1
CIV_COUNT = 45
STAGES = 5
TABLE = LIMIT - (1 + CIV_COUNT + STAGES)
HANDLERS = Path(__file__).with_name("orders.per")
GOALS = {
    "rim-order": 1000, "rim-sender": 1001, "rim-chat-focus": 1002, "rim-amount": 1003,
    "rim-hold": 1004, "rim-force": 1005, "rim-enemy": 1006, "rim-vils": 1007,
    "rim-navy": 1008, "rim-donor": 1009, "rim-give": 1010, "rim-active": 1011,
    "rim-plan": 1012, "rim-primary": 1013, "rim-secondary": 1014, "rim-school": 1015,
    "rim-counter": 1016, "rim-wonder": 1017, "rim-wall-town": 1018, "rim-fast-loss": 1019,
    "rim-ping": 1020, "rim-marker": 1021, "rim-ping-x": 1022, "rim-ping-y": 1023,
    "rim-first-x": 1024, "rim-first-y": 1025, "rim-structure": 1026, "rim-march": 1027,
    "rim-move": 1028, "rim-partner": 1029, "rim-move-x": 1030, "rim-move-y": 1031,
    "rim-army-x": 1032, "rim-army-y": 1033, "rim-old-x": 1034, "rim-old-y": 1035,
    "rim-send": 1036, "rim-prune": 1037,
    "rim-train": 1038, "rim-standard": 1039, "rim-upgrade": 1040, "rim-place": 1041,
    "rim-balance": 1042, "rim-report": 1043,
    "rim-choice-1": 1044, "rim-choice-2": 1045, "rim-choice-3": 1046, "rim-choice-4": 1047,
    "rim-choice-5": 1048, "rim-choice-6": 1049, "rim-scan": 1050, "rim-picked": 1051,
    "rim-gift-timer": 65, "rim-push-timer": 66, "rim-mark-timer": 67,
    "rim-order-timer": 68, "rim-move-timer": 69, "rim-production-timer": 70,
    "rim-plan-timer": 71, "rim-vil-timer": 72, "rim-order-wall-timer": 73,
}
RESET = [f"(up-reset-cost-data {i})" for i in range(1000, 1052, 4)]

# Primary line, accompanying line, production building, Immortal opening
# (zero keeps the existing opening). The actual technology tree still wins.
PLANS = {
    19: (-291, "rim-mangonel-line", 49, 0), 34: (-292, -293, 45, 21), 60: ("rim-knight-line", -299, 101, 0),
    72: ("rim-militia-line", -295, 12, 0), 73: ("rim-knight-line", "rim-cavalry-archer-line", 101, 15),
    74: (-299, -297, 87, 7), 75: (-292, -293, 45, 21),
    76: ("rim-militia-line", 0, 12, 10), 77: (-299, 0, 87, 5),
    78: (-297, 0, 87, 6), 79: (-299, -297, 87, 7), 80: (-286, 0, 101, 1),
    81: ("rim-militia-line", 0, 12, 8), 82: ("rim-eagle-scout-line", 0, 12, 12),
    83: (0, 0, 0, 20), 84: (-299, 0, 87, 19), 85: ("rim-cavalry-archer-line", 0, 87, 19),
    86: ("my-unique-unit", 0, 82, 17), 87: ("rim-knight-line", 0, 101, 15),
    88: (-249, 0, 101, 15), 89: ("rim-scorpion-line", 0, 49, 0), 90: (125, 0, 104, 18),
    91: (125, "rim-mangonel-line", 104, 18), 92: ("rim-eagle-scout-line", 0, 12, 16),
    93: (-295, -291, 12, 0), 94: ("rim-eagle-scout-line", 0, 12, 16),
    95: (-299, 0, 87, 19), 96: ("rim-militia-line", 0, 12, 0),
    97: (-292, 0, 45, 21), 98: (-293, 0, 45, 21), 99: (-294, 0, 45, 21),
    100: (-292, 0, 45, 21), 101: (-293, 0, 45, 21), 102: (0, 0, 45, 21),
}
CHOICES = {
    81: ("rim-ri-man-at-arms",), 84: ("ri-crossbowman",), 92: ("rim-ri-eagle-warrior",),
    93: ("ri-pikeman", "ri-halberdier"), 94: ("rim-ri-eagle-warrior", "rim-ri-elite-eagle-warrior"),
    95: ("ri-crossbowman", "ri-arbalest"),
    96: ("rim-ri-man-at-arms", "rim-ri-long-swordsman", "rim-ri-two-handed-swordsman", "ri-champion"),
    100: ("ri-war-galley",), 101: ("ri-war-galley",),
    102: ("longboat-line", "turtle-ship-line", "caravel-line", 1750, 1948, 1795),
}

SOCIAL = {
    1: "Ready.", 2: "Understood.", 7: "Steady!", 8: "Challenge accepted.",
    9: "A surprise?", 10: "See you on the field.", 11: "Ha!", 12: "Hold the line!",
    13: "No excuses.", 14: "Ready when you are.", 15: "Watch the flank.",
    16: "Scouts alert.", 17: "Guard your crown.", 18: "Faith alone?",
    19: "Mind the walls.", 20: "Show me.", 21: "Bring a ram.", 22: "Stand clear.",
    23: "Watch the roads.", 24: "Not over yet.", 25: "As you wish.", 26: "Time is short.",
    27: "Worth the wait.", 28: "Still standing.", 29: "Ready to work.", 30: "Keep the faith.",
    39: "Alliance signal.", 40: "Enemy signal.", 41: "Neutral signal.",
}


def rule(facts, actions):
    lines = ["\t(defrule", *(f"\t\t({f})" for f in facts), "\t\t=>",
             *(f"\t\t({a})" for a in actions)]
    return "\n".join(lines) + ")\n"


def listen(number, *actions, public=False, reply=True):
    who = "any-human" if public else "any-human-ally"
    facts = ["goal rim-order 0", f"taunt-detected {who} {number}",
             f"up-get-player-fact this-{who} 22 0 rim-sender",
             "up-modify-sn sn-focus-player-number g:= rim-sender", "player-in-game focus-player"]
    if not public:
        facts += ["stance-toward focus-player ally", "players-stance focus-player ally"]
    receipt = [f'up-chat-data-to-player focus-player "RI:P%d:request-{number}" c: my-player-number'] if reply else []
    return rule(facts, [f"acknowledge-taunt focus-player {number}", f"set-goal rim-order {number}",
                        *receipt, *actions])


def start_attack():
    return ["set-goal rim-hold 0", "up-modify-goal rim-force c:= 65536",
            "set-goal rim-move 0", "enable-timer rim-push-timer 120", "attack-now"]


def plan(number):
    primary, secondary, school, opening = PLANS[number]
    actions = [f"set-goal rim-plan {number}", f"set-goal rim-primary {primary}",
               f"set-goal rim-secondary {secondary}", f"set-goal rim-school {school}",
               "enable-timer rim-plan-timer 300", "disable-timer rim-production-timer",
               "up-reset-cost-data rim-choice-1", "up-reset-cost-data rim-choice-5"]
    actions.extend(f"set-goal rim-choice-{i} {item}" for i, item in enumerate(CHOICES.get(number, ()), 1))
    if opening:
        actions.append(f"set-strategic-number 161 {opening}")
    if school == 45:
        actions.append("set-goal rim-navy 1")
    if number >= 76:
        actions.extend(start_attack())
    return actions


def listeners():
    # One command per pass. The other senders' flags remain pending until
    # acknowledged, so no request can inherit another player's coordinates.
    yield rule(["or (up-compare-goal loopCounter <= 0) (and (goal rim-active 0) (not (player-human any-human)))"],
               ["up-jump-direct c: _fcn_script_body_"])
    yield rule(["true"], ["up-modify-goal rim-chat-focus s:= sn-focus-player-number",
                          "set-goal rim-order 0", "set-goal rim-send 0", "set-goal rim-give 0",
                          "set-goal rim-place 0", "set-goal rim-prune 0", "set-goal rim-train 0",
                          "set-goal rim-march 0", "set-goal rim-picked 0", "set-goal rim-balance 300"])
    for n in (48, 51):
        yield listen(n, f"set-goal rim-move {n}", "up-modify-goal rim-partner g:= rim-sender",
                     "disable-timer rim-move-timer", "enable-timer rim-order-timer 60")
    for n in (3, 4, 5, 6, 38):
        yield listen(n, f"set-goal rim-give {n}", reply=False)
    for n in (31, 222):
        yield listen(n, *start_attack())
    yield listen(32, "set-goal rim-vils -1")
    yield listen(33, "set-goal rim-vils 1", "disable-timer rim-vil-timer")
    yield listen(35, "set-goal rim-navy -1")
    for n in (36, 45):
        yield listen(n, "up-modify-goal rim-hold c:= 65536", "set-goal rim-force 0", "set-goal rim-enemy 0",
                     "up-reset-attack-now", "set-goal rim-move 45", "set-goal rim-ping 0", "disable-timer rim-move-timer",
                     "enable-timer rim-order-timer 20",
                     "disable-timer rim-push-timer" if n == 36 else "enable-timer rim-push-timer 30")
    yield listen(37, "set-goal rim-wonder 1")
    yield listen(42, "up-get-fact 19 0 rim-report",
                 'up-chat-data-to-player focus-player "RI:age=%d" g: rim-report', reply=False)
    yield listen(43, 'up-chat-data-to-player focus-player "RI:strategy=%d" s: 161',
                 'up-chat-data-to-player focus-player "RI:target=P%d" s: 339',
                 'up-chat-data-to-player focus-player "RI:order=%d" g: rim-plan', reply=False)
    yield listen(44, *(op for name, fact in RESOURCES.items() for op in
                       (f"up-get-fact {fact} 0 rim-report",
                        f'up-chat-data-to-player focus-player "RI:{name}=%d" g: rim-report')), reply=False)
    yield listen(46, "up-full-reset-search", "up-set-target-point vec26", "up-filter-include 4 -1 -1 -1",
                 "up-find-local c: -1 c: 240", "up-remove-objects search-local 5 == 605",
                 "up-remove-objects search-local 17 > 0", "up-clean-search search-local 44 1", reply=False)
    for n in (47, 49, 50, 52, 53, 54, 69, 103):
        building = {49: 12, 50: 79, 52: 84, 53: 621, 54: 72}.get(n, 0)
        yield listen(n, f"set-goal rim-ping {n}", "up-modify-goal rim-marker g:= rim-sender",
                     f"set-goal rim-structure {building}", "up-find-player-flare focus-player rim-old-x",
                     "set-goal rim-first-x -1", "set-goal rim-ping-x -1", "enable-timer rim-mark-timer 45",
                     'up-chat-data-to-player focus-player "RI:P%d:mark-location" c: my-player-number', reply=False)
    yield listen(55, "set-goal rim-wall-town 1", "enable-wall-placement 1", "disable-timer rim-order-wall-timer")
    yield listen(56, "set-goal rim-counter 1", "disable-timer rim-production-timer")
    yield listen(57, "set-goal rim-counter 0")
    yield listen(58, "up-modify-goal rim-donor g:= rim-sender", "disable-timer rim-gift-timer")
    yield listen(59, "set-goal rim-donor 0")
    for n in range(61, 69):
        yield listen(n, f"set-goal rim-picked {n - 60}", reply=False)
    for n in (70, 71, 147):
        yield listen(n, f"set-goal rim-prune {n}", "up-get-fact 1 0 rim-amount",
                     "up-modify-goal rim-amount c:%* 55")
    for n in PLANS:
        yield listen(n, *plan(n))
    yield listen(221, "set-goal rim-ping 0", "set-goal rim-move 0", "set-goal rim-hold 0",
                 "set-goal rim-force 0", "set-goal rim-enemy 0", "up-reset-attack-now")
    yield listen(205, "up-modify-goal rim-fast-loss c:+ 10", "up-modify-goal rim-fast-loss c:min 20",
                 'up-chat-data-to-player focus-player "RI:P%d:early-resign" c: my-player-number',
                 public=True, reply=False)
    for n, message in SOCIAL.items():
        yield listen(n, f'up-chat-data-to-player focus-player "RI:P%d {message}" c: my-player-number',
                     public=True, reply=False)
    yield rule(["or (or (goal rim-order 12) (goal rim-order 16)) (or (goal rim-order 18) (goal rim-order 23))",
                "stance-toward focus-player ally", "players-stance focus-player ally"],
               ["up-modify-goal rim-move g:= rim-order", "up-modify-goal rim-partner g:= rim-sender",
                "disable-timer rim-move-timer", "enable-timer rim-order-timer 60"])


RESOURCES = {"food": 5, "wood": 6, "gold": 8, "stone": 7}


def command_rules():
    gifts = []
    for n, (name, fact) in enumerate(RESOURCES.items(), 3):
        gifts.append(rule([f"goal rim-give {n}", "building-type-count market > 0",
                           f"up-get-fact {fact} 0 rim-amount", "up-compare-goal rim-amount >= 130"],
                          [f"up-tribute-to-player focus-player {name} c: 100", "set-goal rim-send 1"]))
    for name, fact in RESOURCES.items():
        gifts.append(rule(["or (goal rim-give 38) (goal rim-give 58)", "building-type-count market > 0",
                           f"up-get-fact {fact} 0 rim-amount", "up-modify-goal rim-amount g:- rim-balance",
                           "up-compare-goal rim-amount >= 20", "up-modify-goal rim-amount c:%* 75"],
                          [f"up-tribute-to-player focus-player {name} g: rim-amount", "set-goal rim-send 1"]))
    counters = []
    for threat, count, response in (("cavalry", 3, "spearman"), ("archery", 3, "skirmisher"),
                                    ("siege-weapon", 2, "scout-cavalry"), ("infantry", 3, "archer")):
        counters.append(rule(["goal rim-train 1", "goal rim-counter 1", "up-compare-sn 339 >= 1",
                              "up-modify-sn sn-focus-player-number s:= 339", "player-in-game focus-player",
                              "stance-toward focus-player enemy",
                              f"players-unit-type-count focus-player class-{threat} >= {count}",
                              f"up-can-train 0 c: {response}-line"],
                             [f"set-goal rim-standard {response}-line", "set-goal rim-train 2"]))
    body = HANDLERS.read_text("ascii")
    for marker, rules in (("; @tributes", gifts), ("; @counters", counters)):
        if body.count(marker) != 1:
            raise ValueError(f"Expected one dispatch point: {marker}")
        body = body.replace(marker, "".join(rules))
    body = re.sub(r"(?m)^;.*$", "", body)
    handlers = re.split(r"(?m)(?=^[ \t]*\(defrule\b)", body)
    return [*listeners(), *(text.rstrip() + "\n" for text in handlers if text.strip())]


def weight_rules(rules, first, array, conditions):
    # Transpose mutually exclusive 45-row tables. Each caller consumes
    # its selected vector before the next one reuses scratch 1200..1279.
    rows = {}
    for level in range(len(conditions)):
        start = first + (CIV_COUNT + 1) * level
        for text in rules[start + 1:start + 1 + CIV_COUNT]:
            civ = re.search(r"\(players-civ target ([\w-]+)\)", text)[1]
            cells = re.findall(rf"\(up-modify-goal {array}_(\d+) c:\+ (-?\d+)\)", text)
            if not cells or len(cells) != text.count("(") - 2 or len(dict(cells)) != len(cells):
                raise ValueError("Unrecognized player weight table")
            rows.setdefault(civ, []).extend(
                f"set-goal {1200 + 16 * level + int(index)} {value}" for index, value in cells)
    yield rule(["true"], [f"up-reset-cost-data {i}" for i in range(1200, 1200 + 16 * len(conditions), 4)])
    for civ, cells in rows.items():
        yield rule([f"players-civ target {civ}"], cells)
    for level, condition in enumerate(conditions):
        yield rule([condition], [f"up-modify-goal {array}_{i} g:+ {1200 + level * 16 + i}" for i in range(16)])


def install(rules):
    weights = list(weight_rules(rules, FIRST, "array23", [f"up-compare-sn 349 == {i+1}" for i in range(STAGES)]))
    chat = command_rules()
    if len(weights) != LIMIT - TABLE or len(chat) > TABLE - ENTRY:
        raise ValueError(f"Invalid command layout: {len(chat)} commands, {len(weights)} weight rules")

    def jump(destination):
        return rule(["true"], [f"up-jump-direct c: {destination}"])

    # Keep every address outside the tables unchanged. Neither entry
    # executes the alignment slots between the two independent paths.
    rules[0] = jump(ENTRY)
    rules[FIRST] = jump(TABLE)
    if "(up-jump-direct c: _fcn_script_body_)" not in chat[-1]:
        raise ValueError("Missing return from chat dispatch")
    rules[ENTRY:TABLE] = [*chat, *[rule(["true"], ["do-nothing"])] * (TABLE - ENTRY - len(chat))]
    rules[TABLE:LIMIT] = weights
    for i in (0, *range(FIRST, LIMIT)):
        if rules[i].count("(defrule") != 1 or rules[i].count("(") - 1 > 32:
            raise ValueError(f"Invalid command or weight rule {i}")
