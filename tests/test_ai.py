"""Run the packaged rules against supplied facts, not a simulation of AoE2."""

from functools import cache
from math import dist
import csv
import operator
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from check_match import check, export_matches
from duc import Searches, battlefield, obj


AI = Path(__file__).resolve().parents[1] / "RelentlessRival/resources/_common/ai"
VALUES = {
    "dark-age": 0, "feudal-age": 1, "castle-age": 2, "imperial-age": 3,
    "timer-disabled": 0, "timer-triggered": 1, "timer-running": 2,
    "research-unavailable": 0, "research-pending": 2, "research-complete": 3,
}
COMPARE = {"==": operator.eq, "!=": operator.ne, ">": operator.gt,
           "<": operator.lt, ">=": operator.ge, "<=": operator.le}
COST_TABLES = {"up-add-object-cost": "object-costs", "up-add-research-cost": "research-costs"}
MATH = {"=": lambda a, b: b, "+": operator.add, "-": operator.sub,
        "*": operator.mul, "z/": operator.floordiv, "mod": operator.mod, "min": min, "max": max,
        "/": lambda a, b: (a + b // 2) // b, "%*": lambda a, b: (a * b + 50) // 100}


def forms(name, flags):
    yield from parse((AI / (name + ".per")).read_text("ascii"), flags, name)


def active_lines(source, flags, name="script"):
    active = [True]
    for line in source.splitlines():
        code = re.sub(r'("[^"]*")|;.*', r'\1', line).strip()
        if code.startswith("#load-if-defined "):
            active.append(active[-1] and code.split()[1] in flags)
        elif code.startswith("#load-if-not-defined "):
            active.append(active[-1] and code.split()[1] not in flags)
        elif code == "#end-if":
            active.pop()
        elif code.startswith("#"):
            raise ValueError(code)
        elif active[-1]:
            yield code
    if active != [True]:
        raise ValueError(f"Unbalanced conditionals: {name}")


def parse(source, flags=(), name="script"):
    """Read only the load/conditional and S-expression subset used in this AI."""
    stack = [[]]
    for code in active_lines(source, flags, name):
        for token in re.findall(r'"[^"]*"|[()]|[^\s()]+', code):
            if token == "(":
                stack.append([])
            elif token == ")":
                node = tuple(stack.pop())
                if node[0] == "load":
                    yield from forms(node[1].strip('"'), flags)
                elif len(stack) == 1:
                    yield node
                else:
                    stack[-1].append(node)
            else:
                stack[-1].append(token)
    if stack != [[]]:
        raise ValueError(f"Unbalanced script: {name}")


@cache
def program(role):
    flags = {"solo": (), "duo": ("UP-ALLY-IN-GAME",), "flank": ("UP-ALLY-IN-GAME",),
             "pocket": ("UP-ALLY-IN-GAME", "UP-POCKET-POSITION")}[role]
    return compile_rules(forms("RelentlessRival", flags))


def compile_rules(entries):
    values = VALUES.copy()
    rules = []
    for form in entries:
        if form[0] == "defconst":
            value = int(form[2])
            if not -32768 <= value <= 32767:
                raise ValueError(f"Defconst outside signed 16-bit range: {form[1]} = {value}")
            if form[1] in values and values[form[1]] != value:
                raise ValueError(f"Conflicting defconst: {form[1]}")
            values[form[1]] = value
        elif form[0] == "defrule":
            arrow = form.index("=>")
            rules.append((form[1:arrow], form[arrow + 1:]))
        else:
            raise ValueError(form)
    return values, rules


class Snapshot:
    """Only goals, SNs and timers persist. Counts, permissions and DUC results are inputs."""

    def __init__(self, role="solo", *, script=None):
        self.constants, self.rules = program(role) if script is None else script
        self.state = {"sn-focus-player-number": 0, "sn-target-player-number": 0}
        self.goals = {v: k for k, v in self.constants.items() if k.startswith(("gl-", "bf-", "rim-"))}
        self.timers = {}
        self.disabled = set()
        self.jump_targets = {}
        self.duc = Searches(self)
        self.facts = {"population-cap": 200, "player-number": 1, "building-type-count town-center": 1,
                      "up-players-in-game ally": {"solo": 1, "duo": 2, "flank": 3, "pocket": 3}[role]}

    def value(self, token):
        if token.lstrip("-").isdigit():
            return int(token)
        if token == "my-player-number":
            return self.facts["player-number"]
        return self.constants.get(token, token)

    def timer(self, key):
        if key not in self.timers:
            return 0
        return 2 if self.now < self.timers[key] else 1

    def training_unit(self, escrow, source, unit):
        if escrow != "0" and self.state.get(escrow) not in (0, 1):
            raise ValueError(f"Invalid training escrow goal: {escrow}")
        return self.state[unit] if source == "g:" else self.fact_key([unit])

    def compare(self, left, op, arg):
        right = self.state[arg] if op.startswith(("g:", "s:")) else self.value(arg)
        return COMPARE[op.split(":")[-1]](left, right)

    def modify(self, key, kind, arg):
        source, math = kind.split(":")
        value = self.value(arg) if source == "c" else self.state[arg]
        self.state[key] = MATH[math](self.state.get(key, 0), value)

    def fact_key(self, tokens):
        return " ".join(str(self.value(x)) if x.startswith(("rr-", "rim-")) else x for x in tokens)

    def get_fact(self, source, parameter, destination):
        number = self.value(source)
        key = {0: "game-time", 1: "population-cap", 4: "idle-farm-count", 5: "food-amount", 6: "wood-amount",
               7: "stone-amount", 8: "gold-amount", 10: "commodity-buying-price", 11: "commodity-selling-price",
               13: "soldier-count", 16: "warboat-count",
               19: "current-age", 21: "civilization", 22: "player-number", 25: "unit-type-count",
               26: "unit-type-count-total", 28: "building-type-count", 29: "building-type-count-total",
               33: "random-number", 34: "resource-amount", 56: "fe-idle-pasture-count"}[number]
        if number in (10, 11, 25, 26, 28, 29, 34):
            key = self.fact_key((key, parameter))
        self.state[destination] = self.facts.get(key, self.facts.get(key.replace("-count-total", "-count"), 0))

    def matches(self, expr):
        op, *args = expr
        if op == "true":
            return True
        if op == "not":
            return not self.matches(args[0])
        if op in ("and", "or", "nand", "nor"):
            operands = (self.matches(x) for x in args)
            if self.facts.get("evaluate-both-operands"):
                operands = list(operands)
            result = (all if op in ("and", "nand") else any)(operands)
            return not result if op in ("nand", "nor") else result
        if op == "goal":
            return self.state[args[0]] == self.value(args[1])
        if op == "timer-triggered":
            return self.timer(args[0]) == 1
        if "taunts" in self.facts:
            humans = self.facts["humans"]
            if op == "player-human" and args[0] == "any-human":
                return bool(humans)
            if op == "player-in-game" and args[0] == "any-human-ally":
                return bool((humans & self.facts["allies"]) - self.facts.get("resigned", set()))
            if op == "taunt-detected":
                for player, number in sorted(self.facts["taunts"]):
                    if player not in humans or number != int(args[1]):
                        continue
                    if args[0] == "any-human" or (args[0] == "any-human-ally" and player in self.facts["allies"]):
                        self.taunter = player
                        return True
                return False
            if op == "up-get-player-fact" and args[0].startswith("this-any-human") and self.value(args[1]) == 22:
                self.state[args[-1]] = self.taunter
                return True
        if op == "up-allied-goal" and "allied-goals" in self.facts:
            for player, goals in self.facts["allied-goals"].items():
                if player not in self.facts["allies"]:
                    continue
                if args[0] == "focus-player" and player != self.state["sn-focus-player-number"]:
                    continue
                if self.compare(goals.get(args[1], 0), *args[2:]):
                    if args[0] == "any-ally":
                        self.any_ally = player
                    return True
            return False
        if "enemies" in self.facts and args and (args[0] == "focus-player" or
                                                  ("player-stats" in self.facts and args[0].startswith("player-"))):
            focus = self.state["sn-focus-player-number"] if args[0] == "focus-player" else self.value(args[0])
            if op in ("player-valid", "player-in-game"):
                present = (focus == self.facts["player-number"] or focus in self.facts["enemies"]
                           or focus in self.facts.get("allies", ()))
                return present and (op == "player-valid" or focus not in self.facts.get("resigned", ()))
            if op in ("players-stance", "stance-toward") and args[1] == "enemy":
                return focus in self.facts["enemies"]
            if op in ("players-stance", "stance-toward") and args[1] in ("ally", "diplomacy_stance-ally"):
                return focus in self.facts.get("allies", ())
            if "player-stats" in self.facts:
                stats = self.facts["player-stats"][focus]
                if op == "up-get-player-fact":
                    self.state[args[-1]] = stats[args[2]]
                    return True
                if op == "up-allied-resource-amount":
                    return self.compare(stats[args[1]], *args[2:])
        if op == "up-set-target-object":
            return self.duc.select(*args)
        if op == "up-get-fact":
            self.get_fact(*args)
            return True
        if op == "up-get-player-fact" and args[:2] == ["target", "unit-type-count"]:
            self.state[args[3]] = self.facts.get(f"players-unit-type-count target {self.value(args[2])}", 0)
            return True
        if op in ("up-get-object-data", "up-set-target-by-id", "up-add-object-by-id"):
            return self.duc.apply(op, args, self.compare)
        if op in ("up-modify-goal", "up-modify-sn"):
            self.modify(*args)
            return True
        if op == "up-point-contains":
            return self.duc.arg(*args[1:]) in self.facts.get("tiles", {}).get(self.duc.point(args[0]), ())
        if op == "up-can-build-line":
            site = self.duc.point(args[1])
            unit = self.duc.arg(*args[2:])
            return self.state[args[0]] == 1 and (unit, site) in self.facts.get("sites", set())
        if op == "up-can-build" and args[0] != "0":
            unit = self.duc.arg(*args[1:])
            return self.state[args[0]] == 1 and self.facts.get(f"can-build {unit}", False)
        if op == "up-can-train":
            unit = self.training_unit(*args)
            return self.facts.get(f"can-train {unit}", False)
        if op == "up-can-research":
            return self.facts.get(f"can-research {self.duc.arg(*args[1:])}", False)
        if len(args) < 2 or args[-2].split(":")[-1] not in COMPARE:
            return self.facts.get(self.fact_key(expr), False)
        if op == "up-timer-status":
            left = self.timer(args[0])
        elif op == "up-point-explored":
            left = self.facts.get("explored", {}).get(self.duc.point(args[0]), 0)
        elif op == "up-point-distance":
            left = round(dist(self.duc.point(args[0]), self.duc.point(args[1])))
        elif op == "up-path-distance":
            pt = self.duc.point(args[0])
            paths = self.facts.get("paths", {})
            if self.duc.target is not None:
                paths = self.duc.target.get("paths", paths)
            left = paths.get(pt, 65535)
        elif op == "up-object-data":
            left = self.duc.field(self.duc.target, self.value(args[0]))
        elif op == "up-object-target-data" and self.duc.target is not None and self.duc.target[23] >= 0:
            target = next((o for o in self.facts.get("objects", ()) if id(o) == self.duc.target[23]), None)
            if target is None:
                return False
            left = self.duc.field(target, self.value(args[0]))
        elif op == "up-pending-objects":
            left = self.facts.get(f"up-pending-objects c: {self.duc.arg(*args[:2])}", 0)
        elif op == "up-object-type-count-total":
            unit = self.duc.arg(*args[:2])
            left = next((self.facts[f"{kind} {unit}"] for kind in
                         ("unit-type-count-total", "unit-type-count", "building-type-count-total", "building-type-count")
                         if f"{kind} {unit}" in self.facts), 0)
        elif op == "up-compare-const":
            left = self.value(args[0])
        elif op in ("up-compare-goal", "up-compare-sn", "strategic-number"):
            left = self.state.get(args[0], 0)
        else:
            key = self.fact_key(expr[:-2])
            left = self.facts.get(key, self.facts.get(key.replace("-count-total", "-count"), 0))
        return self.compare(left, *args[-2:])

    def step(self, now=0):
        self.now = now
        self.facts["game-time"] = now
        self.duc.orders.clear()
        self.duc.sites.clear()
        events = []
        i = -1
        repeats = 0
        while i + 1 < len(self.rules):
            i += 1
            facts, actions = self.rules[i]
            if i in self.disabled or not all(self.matches(f) for f in facts):
                continue
            for op, *args in actions:
                if op == "disable-self":
                    self.disabled.add(i)
                elif op in ("up-jump-direct", "up-jump-rule"):
                    if op == "up-jump-direct":
                        address = self.value(args[1]) if args[0] == "c:" else self.state.get(args[1])
                        if address not in self.jump_targets:
                            events.append(" ".join([op] + args))
                            continue
                        target = self.jump_targets[address]
                    else:
                        delta = self.value(args[0])
                        target = i + 1 + delta
                        if not 0 <= target < len(self.rules):
                            raise ValueError(f"Invalid relative jump at {i}: {delta}")
                    if target <= i:
                        repeats += 1
                        if repeats > 240:
                            raise ValueError(f"Unbounded rule loop at {i}")
                    i = target - 1
                    break
                elif op == "enable-timer":
                    self.timers[args[0]] = now + int(args[1])
                elif op == "up-set-timer" and args[0] == "c:":
                    self.timers[args[1]] = now + self.duc.arg(*args[2:])
                elif op == "disable-timer":
                    self.timers.pop(args[0], None)
                elif op in ("set-goal", "set-strategic-number"):
                    self.state[args[0]] = self.value(args[1])
                elif op in ("up-modify-goal", "up-modify-sn"):
                    self.modify(*args)
                elif op == "up-modify-flag":
                    key, kind, value = args
                    mask = self.duc.arg(kind[:2], value)
                    current = self.state.get(key, 0)
                    self.state[key] = current | mask if kind.endswith("+") else current & ~mask
                elif op in ("up-setup-cost-data", "up-reset-cost-data"):
                    first = self.value(args[-1])
                    if op == "up-setup-cost-data":
                        self.cost_start = first
                    if op == "up-reset-cost-data" or self.value(args[0]) == 1:
                        for address in range(first, first + 4):
                            self.state[self.goals.get(address, str(address))] = 0
                    events.append(" ".join([op] + args))
                elif op in COST_TABLES and COST_TABLES[op] in self.facts:
                    item = self.duc.arg(*args[:2])
                    count = self.duc.arg(*args[2:])
                    for address, cost in enumerate(self.facts[COST_TABLES[op]][item], self.cost_start):
                        self.state[self.goals[address]] += cost * count
                    events.append(" ".join([op] + args))
                elif op == "up-get-indirect-goal":
                    address = self.duc.arg(*args[:2])
                    self.state[args[2]] = self.state[self.goals.get(address, str(address))]
                elif op == "up-set-indirect-goal":
                    address = self.duc.arg(*args[:2])
                    self.state[self.goals.get(address, str(address))] = self.duc.arg(*args[2:])
                elif op == "up-get-fact":
                    self.get_fact(*args)
                elif op == "up-get-object-type-data" and "object-types" in self.facts:
                    unit = self.duc.arg(*args[:2])
                    self.state[args[3]] = self.facts["object-types"][unit][self.value(args[2])]
                elif op in ("up-log-data", "up-chat-data-to-player"):
                    value = self.value(args[3]) if args[2] == "c:" else self.state[args[3]]
                    value = {"castle": 82, "watch-tower": 79, "palisade-wall": 72, "stone-wall": 117}.get(value, value)
                    if not isinstance(value, int):
                        raise ValueError(f"Unresolved log value: {value}")
                    message = args[1].strip('"').replace("%d", str(value))
                    events.append(message if op == "up-log-data" else f'chat-to-player {args[0]} "{message}"')
                elif op == "up-get-player-fact":
                    if args[:2] == ["target", "unit-type-count"]:
                        self.matches((op, *args))
                    elif args[0] == "this-any-ally" and "allied-goals" in self.facts:
                        if self.value(args[1]) == 22:
                            self.state[args[-1]] = self.any_ally
                        elif self.value(args[1]) == 36:
                            self.state[args[-1]] = self.facts["allied-goals"][self.any_ally][args[2]]
                        else:
                            raise ValueError(f"Unsupported allied fact: {args}")
                    else:
                        self.state[args[-1]] = self.facts[args[1]]
                elif op in ("up-find-player", "up-find-next-player") and self.value(args[1]) == 3:
                    key = f"{op} {args[0]} {args[1]}"
                    if key in self.facts:
                        self.state[args[-1]] = self.facts[key]
                        continue
                    players = sorted({self.facts["player-number"], *self.facts.get("allies", ())}
                                     if args[0] == "ally" else self.facts.get("enemies", ()))
                    current = self.state.get(args[-1], -1)
                    self.state[args[-1]] = (-1 if not players else players[-1] if op == "up-find-player" else
                                            next((p for p in players if p > current), players[0]))
                elif op == "up-find-player":
                    source = "closest-ally" if args[0] == "player_stance-ally" else "closest-enemy"
                    if args[1] == "rr-attacker":
                        source = "attacker"
                    self.state[args[-1]] = self.facts.get(source, -1)
                elif op == "up-train":
                    events.append("train " + str(self.training_unit(*args)))
                elif op == "up-tribute-to-player" and ("taunts" in self.facts or "player-stats" in self.facts):
                    target = self.state["sn-focus-player-number"] if args[0] == "focus-player" else self.value(args[0])
                    events.append(f"tribute {target} {args[1]} {self.duc.arg(*args[2:])}")
                elif op == "acknowledge-taunt" and "taunts" in self.facts:
                    sender = self.state["sn-focus-player-number"] if args[0] == "focus-player" else self.taunter
                    self.facts["taunts"].remove((sender, int(args[1])))
                elif not self.duc.apply(op, args, self.compare):
                    if op == "acknowledge-taunt":
                        sender = args[0].removeprefix("this-")
                        del self.facts[f"taunt-detected {sender} {args[1]}"]
                    events.append(" ".join([op] + args))
        return events


class Decisions(unittest.TestCase):
    def test_defconst_overflow_is_rejected_but_goal_literals_can_be_wider(self):
        for value in (-32769, 32768, 2147483647):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "rim-stable-limit"):
                compile_rules(parse(f"(defconst rim-stable-limit {value})"))
        ai = Snapshot(script=compile_rules(parse("""
            (defconst low -32768)
            (defconst high 32767)
            (defrule (up-compare-const low < high) => (up-modify-goal limit c:= 2147483647))
        """)))
        ai.step()
        self.assertEqual(ai.state["limit"], 2147483647)

    def test_search_operands_resolve_when_the_script_loads(self):
        # DE resolves these operands even if the scenario never triggers the rule.
        native_fields = {"object-data-garrisoned", "object-data-hitpoints"}
        for role in ("solo", "pocket"):
            ai = Snapshot(role)
            for _, actions in ai.rules:
                for action in actions:
                    if action[0] not in ("up-remove-objects", "up-clean-search"):
                        continue
                    with self.subTest(role=role, action=action):
                        if action[2] not in native_fields:
                            self.assertIsInstance(ai.value(action[2]), int)
                        if action[0] == "up-clean-search":
                            self.assertIn(ai.value(action[3]), range(3))

    def test_review_preserves_team_and_short_games_without_overwriting(self):
        flank, pocket = Snapshot("flank"), Snapshot("pocket")
        pocket.facts.update({"player-number": 3, "civilization": 2, "unit-type-count villager": 7,
                             "gold-amount": 130, "soldier-count": 5})
        lines = ["unrelated client text"] + flank.step() + pocket.step()
        lines += flank.step(2) + pocket.step(2)
        lines += pocket.step(10) + pocket.step(62)
        restart = Snapshot()
        restart.facts["player-number"] = 4
        lines += restart.step() + Snapshot().step() + Snapshot().step()

        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "reviews"
            self.assertEqual(export_matches(lines, out), 3)
            with (out / "match-001.csv").open(encoding="utf-8-sig") as stream:
                game = list(csv.DictReader(stream))
            self.assertEqual({row["PLAYER"] for row in game}, {"1", "3"})
            samples = [r for r in game if r["PLAYER"] == "3" and r["EVENT"] == "SNAPSHOT"]
            self.assertEqual([r["SEC"] for r in samples], ["2", "62"])
            self.assertEqual((samples[0]["VILS"], samples[0]["GOLD"], samples[0]["ARMY"]), ("7", "130", "5"))
            with (out / "match-003.csv").open(encoding="utf-8-sig") as stream:
                self.assertEqual([r["EVENT"] for r in csv.DictReader(stream)], ["START"])
            with self.assertRaises(FileExistsError):
                export_matches(lines, out)

    def test_review_rejects_missing_boundaries_and_stripped_timestamps(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "reviews"
            for lines in ([], ["RR:P1:START"], ["RR:P2:ATTACK", "RR:SEC=660"]):
                with self.subTest(lines=lines), self.assertRaises(ValueError):
                    export_matches(lines, out)
            self.assertFalse(out.exists())

    def test_log_uses_reached_ages_and_never_combines_two_games(self):
        ai = Snapshot()
        ai.facts.update({"unit-type-count villager": 18, "can-research feudal-age": True})
        events = ai.step(480)
        self.assertNotIn("RR:P1:FEUDAL", events)
        troops = battlefield(ai, 7)
        ai.facts["current-age"] = 1
        events += ai.step(720)
        events += ai.step(732)
        for unit in troops:
            unit["point"] = (64, 50)
        events += ai.step(735)
        with self.assertRaisesRegex(ValueError, "CASTLE"):
            check(events)
        ai.facts["current-age"] = 2
        events += ai.step(1200)
        self.assertEqual(check(events)["1"]["ATTACK"], 1)
        with self.assertRaisesRegex(ValueError, "Expected 2"):
            check(events, expected=2)
        with self.assertRaisesRegex(ValueError, "repeated start"):
            check(events + events)

    def test_water_nomad_reserves_first_tc(self):
        ai = Snapshot()
        ai.facts.update({"map-type water-nomad": True, "building-type-count town-center": 0,
                         "unit-type-count villager": 8, "can-build town-center": True,
                         "can-build dock": True, "can-build house": True, "population-headroom": 190})
        self.assertEqual([e for e in ai.step() if e.startswith("build ")], ["build town-center"])
        ai.facts["building-type-count town-center"] = 1
        self.assertIn("build dock", ai.step(60))

    def test_pocket_without_stable_and_scouted_counters(self):
        ai = Snapshot("pocket")
        ai.facts.update({"current-age": 2, "can-train archer-line": True,
                         "can-train spearman-line": True, "up-research-status c: ri-crossbow": 1})
        self.assertIn("train archer-line", ai.step(900))
        ai.facts["players-unit-type-count any-enemy knight-line"] = 5
        self.assertIn("train spearman-line", ai.step(907))

    def test_bohemian_response_to_scouted_skirmishers_and_knights(self):
        for role in ("solo", "pocket"):
            with self.subTest(role=role):
                ai = Snapshot(role)
                ai.facts.update({"current-age": 2, "civ-selected bohemians": True,
                                 "unit-available knight-line": True, "can-train knight-line": True,
                                 "can-build stable": True, "up-research-status c: ri-crossbow": 1,
                                 "can-train archer-line": True, "can-train spearman-line": True,
                                 "can-train monk": True, "can-build siege-workshop": True,
                                 "can-build university": True, "unit-available archer-line": True,
                                 "players-unit-type-count any-enemy skirmisher-line": 6})
                opening = ai.step(1400)
                self.assertIn("build siege-workshop", opening)
                self.assertIn("build university", opening)
                self.assertIn("train spearman-line", opening)
                self.assertNotIn("train archer-line", opening)
                self.assertNotIn("build stable", opening)
                self.assertNotIn("train monk", opening)
                ai.facts.update({"players-unit-type-count any-enemy knight-line": 3,
                                 "can-research ri-chemistry": True, "can-train mangonel-line": True})
                orders = ai.step(1407)
                self.assertIn("research ri-chemistry", orders)
                self.assertNotIn("train hand-cannoneer", orders)
                ai.facts.update({"unit-available hand-cannoneer": True, "can-train hand-cannoneer": True})
                orders = ai.step(1510)
                self.assertNotIn("train knight-line", orders)
                self.assertNotIn("train archer-line", orders)
                for unit in ("hand-cannoneer", "spearman-line", "monk", "mangonel-line"):
                    self.assertIn("train " + unit, orders)
                ai.facts.update({"current-age": 3, "can-train -235": True,
                                 "unit-type-count -235": 1, "can-research 787": True})
                late = ai.step(2000)
                self.assertIn("train rr-bombard-line", late)
                self.assertIn("research rr-houfnice-tech", late)

    def test_bohemian_archers_are_a_response_not_a_default(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 1, "civ-selected bohemians": True,
                         "can-train spearman-line": True, "unit-available archer-line": True,
                         "can-train archer-line": True, "can-train skirmisher-line": True})
        self.assertNotIn("train archer-line", ai.step(700))
        ai.facts["players-unit-type-count any-enemy militiaman-line"] = 5
        self.assertIn("train archer-line", ai.step(710))
        ai.facts.update({"players-unit-type-count any-enemy archer-line": 7,
                         "players-unit-type-count any-enemy skirmisher-line": 6})
        orders = ai.step(720)
        self.assertIn("train skirmisher-line", orders)
        self.assertNotIn("train archer-line", orders)

    def test_arabia_bohemians_make_a_mobile_pair_before_castle_without_skipping_home_spears(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 1, "map-type 9": True, "civ-selected bohemians": True,
                         "unit-type-count villager": 22, "unit-type-count scout-cavalry-line": 1,
                         "soldier-count": 2, "wood-amount": 140, "food-amount": 212, "gold-amount": 344,
                         "can-build blacksmith": True, "building-available stable": True,
                         "can-train spearman-line": True, "can-build farm": True})
        orders = ai.step(738)
        self.assertNotIn("build blacksmith", orders)
        self.assertNotIn("build farm", orders)
        self.assertGreater(ai.state["sn-wood-gatherer-percentage"], ai.state["sn-gold-gatherer-percentage"])
        ai.facts.update({"wood-amount": 180, "can-build stable": True})
        self.assertIn("build stable", ai.step(747))
        ai.facts.update({"building-type-count stable": 1, "can-train scout-cavalry-line": True})
        orders = ai.step(780)
        self.assertIn("train scout-cavalry-line", orders)
        self.assertIn("train spearman-line", orders)
        self.assertIn("build blacksmith", orders)
        ai.facts.update({"players-unit-type-count any-enemy spearman-line": 2})
        self.assertNotIn("train scout-cavalry-line", ai.step(788))

    def test_mass_archers_add_light_cavalry_and_rams_without_replacing_pikes_and_guns(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 2, "civ-selected bohemians": True, "soldier-count": 8,
                         "building-type-count town-center": 2, "food-amount": 410, "wood-amount": 420,
                         "building-available stable": True, "can-build stable": True,
                         "can-build siege-workshop": True, "unit-available hand-cannoneer": True,
                         "can-train hand-cannoneer": True, "can-train spearman-line": True,
                         "players-unit-type-count any-enemy archer-line": 8})
        start = ai.step(1440)
        self.assertIn("build stable", start)
        self.assertIn("build siege-workshop", start)
        ai.facts.update({"building-type-count stable": 1, "unit-type-count scout-cavalry-line": 3,
                         "can-train scout-cavalry-line": True, "can-train battering-ram-line": True,
                         "can-research ri-light-cavalry": True, "can-research ri-chain-barding": True})
        orders = ai.step(1490)
        for unit in ("spearman-line", "hand-cannoneer", "scout-cavalry-line", "battering-ram-line"):
            self.assertIn("train " + unit, orders)
        self.assertIn("research ri-light-cavalry", orders)
        self.assertIn("research ri-chain-barding", orders)
        self.assertEqual(ai.state["gl-main"], "hand-cannoneer")
        ai.facts["players-unit-type-count any-enemy spearman-line"] = 6
        self.assertNotIn("train scout-cavalry-line", ai.step(1497))
        ai.facts.update({"players-unit-type-count any-enemy spearman-line": 0,
                         "players-unit-type-count any-enemy archer-line": 0})
        self.assertNotIn("train scout-cavalry-line", ai.step(1560))

    def test_early_arabia_stone_reserve_and_last_lot_for_a_castle(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 1, "map-type 9": True, "unit-type-count villager": 23,
                         "stone-amount": 75, "gold-amount": 540, "wood-amount": 240, "food-amount": 300})
        ai.step(850)
        self.assertGreater(ai.state["sn-stone-gatherer-percentage"], 0)
        ai.facts.update({"current-age": 2, "building-type-count town-center": 2,
                         "unit-type-count villager": 40, "stone-amount": 510, "can-buy-commodity stone": True})
        self.assertNotIn("buy-commodity stone", ai.step(1580))
        self.assertGreater(ai.state["sn-stone-gatherer-percentage"], 7)
        self.assertLessEqual(ai.state["sn-camp-max-distance"], 25)
        ai.facts["stone-amount"] = 550
        self.assertIn("buy-commodity stone", ai.step(1590))
        ai.facts["stone-amount"] = 650
        self.assertNotIn("buy-commodity stone", ai.step(1603))
        self.assertEqual(sum(ai.state[f"sn-{r}-gatherer-percentage"] for r in ("food", "wood", "gold", "stone")), 100)

    def test_expansion_uses_surplus_gold_and_releases_wood_if_blocked(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 2, "unit-type-count villager": 44,
                         "gold-amount": 900, "stone-amount": 75, "wood-amount": 250,
                         "can-buy-commodity stone": True, "building-type-count archery-range": 1,
                         "can-build archery-range": True, "can-train archer-line": True})
        orders = ai.step(1400)
        self.assertIn("buy-commodity stone", orders)
        self.assertNotIn("build archery-range", orders)
        self.assertIn("train archer-line", orders)
        self.assertIn("build archery-range", ai.step(1456))
        ai.facts.update({"wood-amount": 310, "stone-amount": 175, "can-build town-center": True})
        self.assertIn("build town-center", ai.step(1492))
        ai.facts.update({"up-enemy-units-in-town": 4, "unit-type-count villager": 85,
                         "point": (45, 51), "soldier-count": 7})
        defense = ai.step(1500)
        self.assertNotIn("build town-center", defense)
        self.assertIn("train archer-line", defense)

    def test_feudal_market_breaks_the_gold_glut_seen_in_replays(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 1, "unit-type-count villager": 37,
                         "food-amount": 569, "gold-amount": 1498, "wood-amount": 152,
                         "can-buy-commodity food": True})
        self.assertIn("buy-commodity food", ai.step(1208))
        self.assertNotIn("buy-commodity food", ai.step(1209))
        self.assertLess(ai.state["sn-gold-gatherer-percentage"], 10)

    def test_feudal_crisis_releases_mining_labor_once_and_buys_both_shortages(self):
        ai = Snapshot()
        ai.facts.update({"map-type 9": True, "current-age": 1, "unit-type-count villager": 38,
                         "food-amount": 21, "wood-amount": 35, "gold-amount": 1265, "stone-amount": 800,
                         "up-enemy-units-in-town": 3, "building-type-count market": 1,
                         "can-buy-commodity wood": True, "can-buy-commodity food": True})
        orders = ai.step(1902)
        self.assertIn("up-retask-gatherers gold c: 4", orders)
        self.assertIn("up-retask-gatherers stone c: 3", orders)
        self.assertIn("buy-commodity food", orders)
        self.assertNotIn("buy-commodity wood", orders)
        self.assertEqual(sum(ai.state[f"sn-{k}-gatherer-percentage"] for k in ("food", "wood")), 100)
        self.assertEqual(ai.state["sn-number-civilian-militia"], 0)
        for t in range(1903, 1910):
            self.assertFalse(any("retask" in x or "commodity" in x for x in ai.step(t)))
        self.assertIn("buy-commodity wood", ai.step(1910))
        ai.facts.update({"gold-amount": 530, "stone-amount": 210, "up-enemy-units-in-town": 0})
        for t in (1918, 1930):
            self.assertFalse(any("retask" in x for x in ai.step(t)))
            self.assertEqual(ai.state["sn-maximum-gold-drop-distance"], -2)
            self.assertEqual(ai.state["sn-maximum-stone-drop-distance"], -2)
        ai.facts["gold-amount"] = 385
        ai.step(1940)
        self.assertGreater(ai.state["sn-maximum-gold-drop-distance"], 0)
        self.assertEqual(ai.state["sn-maximum-stone-drop-distance"], -2)
        ai.facts["current-age"] = 2
        ai.step(1942)
        self.assertGreater(ai.state["sn-maximum-stone-drop-distance"], 0)
        self.assertGreater(ai.state["sn-number-civilian-militia"], 0)
        self.assertGreater(ai.state["sn-gold-gatherer-percentage"], 0)

    def test_feudal_market_wood_is_not_spent_on_optional_farms_while_under_pressure(self):
        ai = Snapshot()
        ai.facts.update({"map-type 9": True, "current-age": 1, "unit-type-count villager": 29,
                         "food-amount": 210, "wood-amount": 165, "gold-amount": 530, "stone-amount": 200,
                         "up-enemy-units-in-town": 3, "building-available market": True,
                         "building-type-count stable": 1, "can-build farm": True, "can-build blacksmith": True})
        start = ai.step(1000)
        self.assertNotIn("build farm", start)
        self.assertNotIn("build blacksmith", start)
        ai.facts.update({"wood-amount": 175, "can-build market": True})
        self.assertIn("build market", ai.step(1002))
        ai.facts.update({"building-type-count-total market": 1, "wood-amount": 135})
        orders = ai.step(1003)
        self.assertNotIn("build market", orders)
        self.assertIn("build farm", orders)

    def test_late_stone_surplus_rebalances_labor_and_funds_shortages_in_steps(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 3, "civ-selected bohemians": True,
                         "building-type-count town-center": 2, "unit-type-count villager": 66,
                         "food-amount": 1504, "wood-amount": 129, "gold-amount": 21, "stone-amount": 1827,
                         "can-sell-commodity stone": True, "can-buy-commodity wood": True,
                         "can-sell-commodity food": True})
        self.assertIn("sell-commodity stone", ai.step(2517))
        shares = [f"sn-{res}-gatherer-percentage" for res in ("food", "wood", "gold", "stone")]
        self.assertEqual(sum(ai.state[key] for key in shares), 100)
        self.assertEqual(ai.state[shares[3]], 0)
        self.assertGreater(ai.state[shares[1]], ai.state[shares[0]])
        self.assertGreaterEqual(ai.state[shares[2]], 30)
        ai.facts.update({"gold-amount": 450, "stone-amount": 1727})
        self.assertFalse(any("-commodity " in e for e in ai.step(2520)))
        self.assertIn("buy-commodity wood", ai.step(2525))
        ai.facts.update({"gold-amount": 40, "stone-amount": 849})
        self.assertNotIn("sell-commodity stone", ai.step(2537))
        ai.facts.update({"stone-amount": 600, "food-amount": 100, "wood-amount": 700})
        ai.step(2546)
        self.assertGreater(ai.state[shares[3]], 0)
        self.assertGreater(ai.state[shares[0]], ai.state[shares[1]])
        self.assertEqual(sum(ai.state[key] for key in shares), 100)

    def test_tc_recovery_spends_available_gold_on_wood_not_more_stone(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 3, "building-type-count town-center": 0,
                         "unit-type-count villager": 2, "stone-amount": 1827, "gold-amount": 223,
                         "wood-amount": 85, "can-buy-commodity wood": True, "can-sell-commodity stone": True})
        orders = ai.step(2762)
        self.assertIn("buy-commodity wood", orders)
        self.assertNotIn("sell-commodity stone", orders)
        self.assertEqual(ai.state["sn-stone-gatherer-percentage"], 0)
        self.assertEqual(ai.state["sn-wood-gatherer-percentage"], 90)

    def test_tc_wood_window_stops_optional_camps_but_not_emergency_food(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 2, "unit-type-count villager": 44, "can-build farm": True,
                         "food-amount": 550, "wood-amount": 250, "stone-amount": 180,
                         "building-type-count lumber-camp": 1, "can-build lumber-camp": True,
                         "dropsite-min-distance wood": 8})
        orders = ai.step(1500)
        self.assertNotIn("build farm", orders)
        self.assertNotIn("build lumber-camp", orders)
        self.assertEqual(ai.state["sn-stone-gatherer-percentage"], 0)
        ai.facts["food-amount"] = 45
        self.assertIn("build farm", ai.step(1501))
        self.assertIn("build lumber-camp", ai.step(1556))

    def test_closed_opening_does_not_freeze_on_missing_gold(self):
        ai = Snapshot()
        ai.facts.update({"current-age": 1, "map-type arena": True, "unit-type-count villager": 28,
                         "can-train archer-line": True, "can-train villager": True})
        events = ai.step(700)
        self.assertIn("train villager", events)
        self.assertNotIn("train archer-line", events)
        self.assertIn("train archer-line", ai.step(781))

    def test_switch_for_spears_only_when_crossbow_is_in_tree(self):
        for crossbow, response in ((1, "archer-line"), (0, "knight-line")):
            with self.subTest(crossbow=crossbow):
                ai = Snapshot("duo")
                ai.facts.update({"current-age": 2, "civ-selected frankish": True,
                                 "unit-available knight-line": True, "can-train knight-line": True,
                                 "unit-available archer-line": True, "can-train archer-line": True,
                                 "up-research-status c: ri-crossbow": crossbow})
                self.assertIn("train knight-line", ai.step(1200))
                ai.facts["players-unit-type-count any-enemy spearman-line"] = 8
                self.assertIn("train " + response, ai.step(1207))
                ai.facts["players-unit-type-count any-enemy spearman-line"] = 0
                self.assertIn("train " + response, ai.step(1215))
                self.assertIn("train knight-line", ai.step(1253))

    def test_unknown_civ_uses_available_line_without_a_profile(self):
        ai = Snapshot("pocket")
        ai.facts.update({"current-age": 2, "unit-available knight-line": False,
                         "up-research-status c: ri-crossbow": 1, "can-train archer-line": True})
        self.assertIn("train archer-line", ai.step(1300))
        ai.facts.update({"unit-available camel-line": True, "can-train camel-line": True,
                         "players-unit-type-count any-enemy knight-line": 4})
        self.assertIn("train camel-line", ai.step(1307))

    def test_defend_before_answering_help_and_do_not_override_escort(self):
        ai = Snapshot("flank")
        ai.facts.update({"current-age": 2, "soldier-count": 16, "up-enemy-units-in-town": 4,
                         "taunt-detected any-ally 48": True, "rr-fact-player": 3,
                         "player-in-game focus-player": True, "players-stance focus-player ally": True,
                         "players-building-count focus-player": 5, "search": (4, 1), "point": (45, 51)})
        events = ai.step(1100)
        self.assertIn("acknowledge-taunt this-any-ally 48", events)
        self.assertIn("up-retreat-now", events)
        self.assertFalse(any(e.startswith("up-target-point") for e in events))
        ai.facts["up-enemy-units-in-town"] = 0
        events = ai.step(1119)
        self.assertTrue(any(e.startswith("up-target-point") for e in events))
        self.assertNotIn("RR:P1:PROBE", events)
        del ai.facts["search"]
        battlefield(ai)
        self.assertNotIn("RR:P1:PROBE", ai.step(1155))
        self.assertIn("RR:P1:PROBE", ai.step(1165))

    def test_trade_requires_live_ally_and_market(self):
        ai = Snapshot("pocket")
        ai.facts.update({"current-age": 3, "unit-type-count villager": 80,
                         "wood-amount": 400, "can-train trade-cart": True})
        self.assertNotIn("train trade-cart", ai.step())
        ai.facts["players-building-type-count any-ally market"] = 1
        self.assertIn("train trade-cart", ai.step(10))
        ai.facts["up-players-in-game ally"] = 1
        self.assertNotIn("train trade-cart", ai.step(20))

    def test_only_join_an_allied_push_against_a_live_enemy(self):
        for live, target in ((False, 2), (True, 4)):
            with self.subTest(live=live):
                ai = Snapshot("pocket")
                battlefield(ai, 7)
                ai.facts.update({"up-allied-goal any-ally gl-message": ai.value("rr-push"),
                                 "rr-fact-ally-sn": 4})
                if live:
                    ai.facts["enemies"].add(4)
                    ai.facts["objects"].append(obj((85, 50), "mill", 903, player=4, cmd=10))
                self.assertIn("RR:P1:PROBE", ai.step(1200))
                self.assertEqual(ai.state["sn-target-player-number"], target)


if __name__ == "__main__":
    unittest.main()
