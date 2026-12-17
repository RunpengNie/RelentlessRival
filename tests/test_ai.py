"""Run the packaged rules against supplied facts, not a simulation of AoE2."""

from functools import cache
import csv
import operator
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from check_match import check, export_matches


AI = Path(__file__).resolve().parents[1] / "RelentlessRival/resources/_common/ai"
VALUES = {
    "dark-age": 0, "feudal-age": 1, "castle-age": 2, "imperial-age": 3,
    "timer-disabled": 0, "timer-triggered": 1, "timer-running": 2,
    "research-unavailable": 0, "research-pending": 2,
}
COMPARE = {"==": operator.eq, "!=": operator.ne, ">": operator.gt,
           "<": operator.lt, ">=": operator.ge, "<=": operator.le}
MATH = {"=": lambda a, b: b, "+": operator.add, "-": operator.sub,
        "*": operator.mul, "z/": operator.floordiv, "min": min, "max": max,
        "/": lambda a, b: (a + b // 2) // b}


def forms(name, flags):
    """Read only the load/conditional and S-expression subset used in this AI."""
    stack = [[]]
    active = [True]
    for line in (AI / (name + ".per")).read_text("ascii").splitlines():
        code = line.partition(";")[0].strip()
        if code.startswith("#load-if-defined "):
            active.append(active[-1] and code.split()[1] in flags)
        elif code == "#end-if":
            active.pop()
        elif code.startswith("#"):
            raise ValueError(code)
        elif active[-1]:
            for token in re.findall(r'[()]|[^\s()]+', code):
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
    if stack != [[]] or active != [True]:
        raise ValueError(f"Unbalanced script: {name}")


@cache
def program(role):
    flags = {"solo": (), "duo": ("UP-ALLY-IN-GAME",), "flank": ("UP-ALLY-IN-GAME",),
             "pocket": ("UP-ALLY-IN-GAME", "UP-POCKET-POSITION")}[role]
    values = VALUES.copy()
    rules = []
    for form in forms("RelentlessRival", flags):
        if form[0] == "defconst":
            values[form[1]] = int(form[2])
        elif form[0] == "defrule":
            arrow = form.index("=>")
            rules.append((form[1:arrow], form[arrow + 1:]))
        else:
            raise ValueError(form)
    return values, rules


class Snapshot:
    """Only goals, SNs and timers persist. Counts, permissions and DUC results are inputs."""

    def __init__(self, role="solo"):
        self.constants, self.rules = program(role)
        self.state = {}
        self.timers = {}
        self.disabled = set()
        self.facts = {"population-cap": 200, "player-number": 1, "building-type-count town-center": 1,
                      "up-players-in-game ally": {"solo": 1, "duo": 2, "flank": 3, "pocket": 3}[role]}

    def value(self, token):
        if token.lstrip("-").isdigit():
            return int(token)
        return self.constants.get(token, token)

    def timer(self, key):
        if key not in self.timers:
            return 0
        return 2 if self.now < self.timers[key] else 1

    def matches(self, expr):
        op, *args = expr
        if op == "true":
            return True
        if op == "not":
            return not self.matches(args[0])
        if op in ("and", "or"):
            return (all if op == "and" else any)(self.matches(x) for x in args)
        if op == "goal":
            return self.state[args[0]] == self.value(args[1])
        if op == "timer-triggered":
            return self.timer(args[0]) == 1
        if op == "up-can-train":
            unit = self.state[args[2]] if args[1] == "g:" else args[2]
            return self.facts.get(f"can-train {unit}", False)
        if len(args) < 2 or args[-2].split(":")[-1] not in COMPARE:
            key = " ".join(str(self.value(x)) if x.startswith("rr-") else x for x in expr)
            return self.facts.get(key, False)
        if op == "up-timer-status":
            left = self.timer(args[0])
        elif op in ("up-compare-goal", "strategic-number"):
            left = self.state.get(args[0], 0)
        else:
            key = " ".join(expr[:-2])
            left = self.facts.get(key, self.facts.get(key.replace("-count-total", "-count"), 0))
        right = self.state[args[-1]] if args[-2].startswith("g:") else self.value(args[-1])
        return COMPARE[args[-2].split(":")[-1]](left, right)

    def step(self, now=0):
        self.now = now
        self.facts["game-time"] = now
        events = []
        for i, (facts, actions) in enumerate(self.rules):
            if i in self.disabled or not all(self.matches(f) for f in facts):
                continue
            for op, *args in actions:
                if op == "disable-self":
                    self.disabled.add(i)
                elif op == "enable-timer":
                    self.timers[args[0]] = now + int(args[1])
                elif op == "disable-timer":
                    self.timers.pop(args[0], None)
                elif op in ("set-goal", "set-strategic-number"):
                    self.state[args[0]] = self.value(args[1])
                elif op in ("up-modify-goal", "up-modify-sn"):
                    key, kind, arg = args
                    source, math = kind.split(":")
                    value = self.value(arg) if source == "c" else self.state[arg]
                    self.state[key] = MATH[math](self.state.get(key, 0), value)
                elif op == "up-get-fact":
                    key = {0: "game-time", 1: "population-cap", 5: "food-amount", 6: "wood-amount",
                           7: "stone-amount", 8: "gold-amount", 13: "soldier-count", 16: "warboat-count",
                           19: "current-age", 21: "civilization", 22: "player-number",
                           25: "unit-type-count " + args[1], 28: "building-type-count " + args[1]}[self.value(args[0])]
                    self.state[args[2]] = self.facts.get(key, 0)
                elif op == "up-log-data":
                    events.append(args[1].strip('"').replace("%d", str(self.state[args[3]])))
                elif op == "up-get-player-fact":
                    self.state[args[-1]] = self.facts[args[1]]
                elif op == "up-find-player":
                    self.state[args[-1]] = self.facts.get("closest-enemy", -1)
                elif op == "up-get-search-state":
                    self.state["gl-local-count"], self.state["gl-remote-count"] = self.facts["search"]
                elif op == "up-get-point":
                    self.state[args[1]], self.state[args[1][:-1] + "y"] = self.facts["point"]
                elif op == "up-train":
                    unit = self.state[args[2]] if args[1] == "g:" else args[2]
                    events.append("train " + unit)
                else:
                    if op == "acknowledge-taunt":
                        del self.facts["taunt-detected any-ally " + args[1]]
                    events.append(" ".join([op] + args))
        return events


class Decisions(unittest.TestCase):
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
        ai.facts.update({"current-age": 1, "soldier-count": 7, "players-building-count any-enemy": 1})
        events += ai.step(720)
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
        ai.facts["players-unit-type-count any-enemy cavalry-class"] = 5
        self.assertIn("train spearman-line", ai.step(907))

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

    def test_walls_delay_but_never_permanently_stop_an_attack(self):
        for siege, wait in ((0, 81), (1, 5)):
            with self.subTest(siege=siege):
                ai = Snapshot()
                ai.facts.update({"current-age": 2, "soldier-count": 16,
                                 "players-building-type-count any-enemy wall-class": 10})
                self.assertNotIn("attack-now", ai.step(1200))
                ai.facts["unit-type-count battering-ram-line"] = siege
                self.assertIn("attack-now", ai.step(1200 + wait))
                self.assertNotIn("attack-now", ai.step(1201 + wait))
                ai.facts["soldier-count"] = 6
                self.assertIn("up-retreat-now", ai.step(1202 + wait))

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
        self.assertNotIn("attack-now", events)
        self.assertIn("attack-now", ai.step(1165))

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
                ai.facts.update({"current-age": 2, "soldier-count": 7, "closest-enemy": 2,
                                 "up-allied-goal any-ally gl-message": ai.value("rr-push"),
                                 "rr-fact-ally-sn": 4, "player-in-game focus-player": live,
                                 "players-stance focus-player enemy": True})
                self.assertIn("attack-now", ai.step(1200))
                self.assertEqual(ai.state["sn-target-player-number"], target)


if __name__ == "__main__":
    unittest.main()
