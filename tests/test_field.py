"""Coordinate fixtures for the packaged rules, not an engine or a pathfinder."""

import unittest
from unittest.mock import patch

from check_match import records
from duc import battlefield, forest_gap, obj
from test_ai import Snapshot


class Defense(unittest.TestCase):
    def arabia(self, **facts):
        ai = Snapshot()
        ai.facts.update({"map-type 9": True, "current-age": 2, "unit-type-count villager": 55,
                         "building-type-count town-center": 1, "can-build castle": True,
                         "stone-amount": 794, "wood-amount": 95, "closest-enemy": 2, "enemies": {2},
                         "points": {"position-self": (20, 50)}, "objects": [
                             obj((21, 50), "villager-class", cmd=3), obj((80, 50), 903, player=2, cmd=10)],
                         "explored": {}, "paths": {}, "sites": set()})
        ai.facts.update(facts)
        return ai

    def test_blocked_centerline_tries_both_sides_and_reports_the_block(self):
        for side in (-5, 5):
            with self.subTest(side=side):
                ai = self.arabia()
                free = (28, 50 + side)
                for point in [(28, 50), (31, 50), (34, 50), free]:
                    ai.facts["explored"][point] = 15
                    ai.facts["paths"][point] = 12
                ai.facts["sites"].add(("castle", free))
                log = ai.step(1903)
                rejected, = (r for r in records(log) if r["EVENT"] == "SITE")
                self.assertEqual((rejected["CAUSE"], rejected["X"], rejected["Y"]), (6, 28, 50))
                for now in range(1908, 1940, 5):
                    log += ai.step(now)
                built, = (r for r in records(log) if r["EVENT"] == "FORT")
                self.assertEqual((built["TYPE"], built["X"], built["Y"]), (82, *free))

    def test_short_tc_reserve_expires_and_forward_mine_beats_a_rear_camp(self):
        ai = self.arabia(**{"stone-amount": 677})
        ai.facts["objects"].extend((obj((8, 50), "lumber-camp", cmd=2),
                                    obj((39, 50), "mining-camp", cmd=2)))
        for pt in ((12, 50), (35, 50)):
            ai.facts["paths"][pt] = 15
            ai.facts["explored"][pt] = 15
            ai.facts["sites"].add(("castle", pt))
        self.assertIn("RR:CAUSE=8", ai.step(1842))
        ai.step(1898)
        self.assertFalse(ai.duc.sites)
        ai.step(1904)
        self.assertEqual(ai.duc.sites, [("castle", (35, 50), (35, 50))])

    def test_first_castle_checks_adjacent_footprints_before_losing_the_window(self):
        for hazard in (False, True):
            ai = self.arabia()
            alternate = (28, 53)
            ai.facts["explored"] = {(28, 50): 15, alternate: 15}
            ai.facts["paths"][alternate] = 10
            ai.facts["sites"].add(("castle", alternate))
            if hazard:
                ai.facts["objects"].append(obj((40, 50), 952, player=2, cmd=10))
            orders = ai.step(1903)
            if hazard:
                self.assertFalse(ai.duc.sites)
                self.assertIn("RR:CAUSE=4", orders)
            else:
                self.assertEqual(ai.duc.sites, [("castle", alternate, alternate)])
                self.assertIn("up-assign-builders c: castle c: 8", orders)

    def test_first_recording_stone_near_home_does_not_need_a_cross_map_camp(self):
        for case in ("clear", "covered", "unknown", "blocked"):
            with self.subTest(case=case):
                ai = Snapshot()
                stone, site = (74, 13), (75, 15)
                pile = obj(stone, "stone", player=0, cmd=1)
                pile[19] = 3
                ai.facts.update({"map-type 9": True, "current-age": 1, "unit-type-count villager": 24,
                                 "wood-amount": 180, "stone-amount": 75, "can-build mining-camp": True,
                                 "building-type-count mining-camp": 1, "points": {"position-self": (81, 27)},
                                 "objects": [pile, obj((80, 25), "villager-class", cmd=3),
                                             obj((68, 24), "mining-camp", cmd=2)],
                                 "sites": {("mining-camp", site)}, "paths": {site: 13},
                                 "explored": {stone: 128, site: 128}})
                if case == "covered":
                    ai.facts["objects"].append(obj((75, 12), "mining-camp", cmd=2))
                elif case == "unknown":
                    del ai.facts["explored"][stone]
                elif case == "blocked":
                    ai.facts["paths"].clear()
                ai.step(865)
                self.assertEqual(ai.duc.sites, [("mining-camp", site, site)] if case == "clear" else [])

    def test_arabia_posts_leave_an_open_lane_and_need_all_three_tiles(self):
        ai = self.arabia(**{"building-type-count town-center": 2, "can-build castle": False,
                            "stone-amount": 75, "wood-amount": 250})
        ai.facts["objects"].extend((obj((28, 50), 952, cmd=10), obj((30, 48), "mining-camp", cmd=2)))
        for y in (45, 46, 47, 53, 54, 55):
            ai.facts["explored"][31, y] = 15
            ai.facts["paths"][31, y] = 13
            ai.facts["sites"].add(("palisade-wall", (31, y)))
        orders = []
        for t in (1400, 1413):
            ai.step(t)
            orders += ai.duc.sites
        self.assertEqual({(a, b) for _, a, b in orders},
                         {((31, 47), (31, 45)), ((31, 53), (31, 55))})
        ai.facts["sites"] = {s for s in ai.facts["sites"] if s[1][1] not in (46, 54)}
        ai.step(1426)
        self.assertFalse(ai.duc.sites)

    def test_castle_covers_known_approach_or_waits(self):
        ai = Snapshot()
        front, back = (28, 50), (12, 50)
        ai.facts.update({"map-type 9": True, "current-age": 2, "unit-type-count villager": 50,
                         "building-type-count town-center": 2, "can-build castle": True,
                         "closest-enemy": 2, "player-in-game focus-player": True,
                         "players-stance focus-player enemy": True,
                         "points": {"position-self": (20, 50)}, "paths": {front: 8, back: 8},
                         "explored": {front: 15, back: 15}, "sites": {("castle", front), ("castle", back)},
                         "objects": [obj((21, 50), "villager-class", cmd=3)]})
        self.assertNotIn("build castle", ai.step(1300))
        self.assertFalse(ai.duc.sites)
        ai.facts["objects"].append(obj((80, 50), 903, "barracks", player=2, cmd=10))
        events = ai.step(1306)
        self.assertEqual(ai.duc.sites, [("castle", front, front)])
        site, = [r for r in records(events) if r["EVENT"] == "FORT"]
        self.assertEqual((site["TYPE"], site["X"], site["Y"]), (82, *front))
        ai.step(1312)
        self.assertFalse(ai.duc.sites)

    def test_no_blind_unreachable_or_overlapping_castle(self):
        for case in ("unknown", "unreachable", "occupied", "pending", "tower"):
            with self.subTest(case=case):
                ai = Snapshot()
                ai.facts.update({"current-age": 2, "unit-type-count villager": 48,
                                 "building-type-count town-center": 2, "can-build castle": True,
                                 "closest-enemy": 2, "player-in-game focus-player": True,
                                 "players-stance focus-player enemy": True,
                                 "points": {"position-self": (30, 30)}, "sites": {("castle", (30, 38))},
                                 "up-pending-objects c: castle": int(case == "pending"),
                                 "paths": {} if case == "unreachable" else {(30, 38): 8},
                                 "explored": {} if case == "unknown" else {(30, 38): 15},
                                 "objects": [obj((30, 31), "villager-class", cmd=3),
                                             obj((30, 80), 903, "mill", player=2, cmd=10)]})
                if case == "occupied":
                    ai.facts["objects"].append(obj((32, 40), "castle", 903, cmd=10))
                if case == "tower":
                    ai.facts["objects"].append(obj((30, 50), 952, "watch-tower", player=2, cmd=10))
                ai.step(1350)
                self.assertFalse(ai.duc.sites)

    def test_arabia_tower_faces_the_raiders_not_the_map_center(self):
        ai = Snapshot()
        ai.facts.update({"map-type 9": True, "current-age": 1, "unit-type-count villager": 23,
                         "attacker": 2, "closest-enemy": 2, "up-enemy-units-in-town": 3,
                         "player-in-game focus-player": True, "players-stance focus-player enemy": True,
                         "points": {"position-self": (40, 40), "position-center": (60, 60)},
                         "objects": [obj((39, 39), "villager-class", cmd=3),
                                     obj((26, 40), "scout-cavalry-line", player=2)],
                         "paths": {(32, 40): 9}, "explored": {(32, 40): 15},
                         "can-build watch-tower": True, "sites": {("watch-tower", (32, 40))}})
        ai.step(860)
        self.assertEqual(ai.duc.sites, [("watch-tower", (32, 40), (32, 40))])

    def test_feudal_tower_covers_working_gold_even_when_cavalry_approaches_from_the_other_side(self):
        for blocked in (False, True):
            ai = Snapshot()
            ore = obj((46.5, 24.5), "gold", 932, player=0, cmd=1)
            ore[19] = 3
            sites = [(57, 27), (46, 23), (47, 26)]
            ai.facts.update({"map-type 9": True, "current-age": 1, "unit-type-count villager": 24,
                             "attacker": 2, "enemies": {2}, "up-enemy-units-in-town": 3,
                             "building-type-count mining-camp": 1, "can-build watch-tower": True,
                             "points": {"position-self": (56, 19)},
                             "objects": [obj((58, 33), "scout-cavalry-line", player=2), ore,
                                         obj((43, 24), "mining-camp", cmd=2), obj((45, 24), "villager-class", cmd=3)],
                             "explored": {p: 15 for p in [*sites, (46, 24)]},
                             "paths": {p: 9 for p in sites}, "sites": {("watch-tower", p) for p in sites}})
            if blocked:
                ai.facts["sites"].remove(("watch-tower", (46, 23)))
            ai.step(809)
            if blocked:
                self.assertFalse(ai.duc.sites)
                ai.step(815)
            expected = (47, 26) if blocked else (46, 23)
            self.assertEqual(ai.duc.sites, [("watch-tower", expected, expected)])

    def test_forest_needs_two_tree_banks_and_a_finished_gate(self):
        for gate in (796, 792):
            with self.subTest(gate=gate):
                ai = Snapshot()
                at = forest_gap(ai, gate)
                mid, outer = at(31), at(34)
                ai.step(250)
                self.assertFalse(ai.duc.sites)
                ai.step(256)
                self.assertEqual(ai.duc.sites, [(gate, mid, mid)])
                ai.step(270)
                self.assertFalse(ai.duc.sites)
                ai.facts["objects"].append(obj(mid, "gate-class", cmd=10))
                ai.facts["objects"][-1][19] = 0
                ai.step(290)
                self.assertFalse(ai.duc.sites)
                ai.facts["objects"][-1][19] = 2
                self.assertIn("RR:P1:GATEREADY", ai.step(310))
                self.assertEqual({site[1] for site in ai.duc.sites}, {at(31, -3), at(31, 3)})
                ai.facts["paths"][at(28)] = 36
                ai.step(315)
                self.assertFalse(ai.duc.sites)
                ai.facts["paths"][at(28)] = 8
                ai.facts["paths"][outer] = 34
                ai.step(320)
                self.assertFalse(ai.duc.sites)
                del ai.facts["paths"][outer]
                ai.step(325)
                self.assertFalse(ai.duc.sites)
                ai.facts["paths"][outer] = 14
                ai.facts["objects"].pop()
                ai.step(330)
                self.assertFalse(ai.duc.sites)

    def test_no_gate_across_open_ground_or_an_unseen_bank(self):
        for missing in ("tree", "vision"):
            with self.subTest(missing=missing):
                ai = Snapshot()
                ai.facts.update({"map-type 12": True, "unit-type-count villager": 10, "wood-amount": 120,
                                 "points": {"position-self": (20, 20), "position-center": (60, 20)},
                                 "paths": {(28, 20): 8, (31, 20): 11, (34, 20): 14},
                                 "objects": [obj((21, 20), "villager-class", cmd=3)],
                                 "explored": {(28, 20): 15, (31, 20): 15, (34, 20): 15, (31, 17): 128},
                                 "tiles": {(31, 17): {915}}, "sites": {(796, (31, 20))}})
                if missing == "tree":
                    ai.facts["explored"].update({(31, y): 128 for y in range(23, 28)})
                else:
                    ai.facts["tiles"][(31, 23)] = {915}
                for t in range(180, 221, 5):
                    ai.step(t)
                    self.assertFalse(ai.duc.sites)


class Frontier(unittest.TestCase):
    def test_feudal_second_gold_uses_the_miners_actual_deposit_not_the_stone_camp(self):
        for case in ("safe", "no-miner", "covered", "pending", "foundation", "fog", "enemy", "blocked"):
            with self.subTest(case=case):
                ai = Snapshot()
                gold = obj((30.5, 29.5), 3, 932, "gold", player=0, cmd=1)
                gold.update({19: 3, 32: 4})
                miner = obj((31, 30), "villager-class", cmd=3, gather=3, action=609)
                miner.update({7: 932, 23: id(gold)})
                ai.facts.update({"map-type 9": True, "current-age": 1, "unit-type-count villager": 34,
                                 "gold-amount": 614, "wood-amount": 149, "food-amount": 411, "stone-amount": 215,
                                 "building-type-count mining-camp": 2, "can-build mining-camp": True,
                                 "up-enemy-units-in-town": 3, "attacker": 2, "enemies": {2},
                                 "points": {"position-self": (56, 19)}, "paths": {(32, 28): 3},
                                 "objects": [obj((43, 24), "mining-camp", cmd=2),
                                             obj((45, 13), "mining-camp", cmd=2), miner, gold,
                                             obj((43.5, 29.5), 952, player=2, cmd=10)],
                                 "explored": {(31, 30): 15, (30, 29): 15, (32, 28): 15},
                                 "sites": {("mining-camp", (32, 28))}})
                ai.timers["tm-camp"] = 1189
                if case == "no-miner":
                    miner[23] = -1
                elif case == "covered":
                    ai.facts["objects"].append(obj((29, 27), "mining-camp", cmd=2))
                elif case == "pending":
                    ai.facts["up-pending-objects c: mining-camp"] = 1
                elif case == "foundation":
                    ai.facts["building-type-count-total mining-camp"] = 3
                elif case == "fog":
                    ai.facts["explored"][(30, 29)] = 128
                elif case == "enemy":
                    ai.facts["objects"].append(obj((33, 29), "cavalry-class", player=2))
                elif case == "blocked":
                    ai.facts["paths"].clear()
                ai.step(1166)
                if case != "safe":
                    self.assertFalse(ai.duc.sites)
                    continue
                self.assertEqual(ai.duc.sites, [("mining-camp", (32, 28), (32, 28))])
                ai.step(1172)
                self.assertFalse(ai.duc.sites)
                ai.facts["objects"].append(obj((32, 28), "mining-camp", cmd=2))
                self.assertIn("RR:P1:CAMPREADY", ai.step(1192))
                self.assertFalse(ai.duc.sites or ai.duc.orders)

    def outskirts(self):
        ai = Snapshot()
        gold = obj((50, 50), 3, 932, player=0, cmd=1)
        gold[19] = 3
        ai.facts.update({"map-type 9": True, "current-age": 2, "unit-type-count villager": 43,
                         "soldier-count": 8, "building-type-count town-center": 2, "wood-amount": 250,
                         "building-type-count mining-camp": 1, "building-type-count lumber-camp": 1,
                         "can-build mining-camp": True, "enemies": {2}, "points": {"position-self": (20, 50)},
                         "sites": {("mining-camp", (48, 50))}, "paths": {(48, 50): 27, (50, 50): 2},
                         "explored": {(50, 50): 15, (48, 50): 15, (34, 50): 128},
                         "objects": [obj((21, 50), "villager-class", cmd=3), gold]})
        return ai

    def test_exploration_rotates_even_when_there_is_no_economic_target(self):
        ai = Snapshot()
        ai.facts.update({"map-type 9": True, "soldier-count": 1})
        for t, direction in ((210, "opposite"), (265, "center"), (320, "border")):
            self.assertIn("up-send-scout rr-explorers rr-scout-" + direction, ai.step(t))
            self.assertFalse(any(e.startswith("up-send-scout") for e in ai.step(t + 1)))
        ai.facts.update({"current-age": 2, "soldier-count": 8})
        ai.step(1500)
        self.assertEqual(ai.state["sn-number-explore-groups"], 2)
        ai.facts["up-enemy-units-in-town"] = 4
        self.assertFalse(any(e.startswith("up-send-scout") for e in ai.step(1560)))
        self.assertEqual(ai.state["sn-number-explore-groups"], 1)

    def test_fog_sends_one_scout_then_waits_for_completion_before_using_idle_workers(self):
        ai = self.outskirts()
        scout = obj((22, 50), "scout-cavalry-line", 947)
        ai.facts["objects"].append(scout)
        ai.facts["explored"][(50, 50)] = 128
        self.assertIn("RR:P1:SURVEY", ai.step(1400))
        self.assertEqual(ai.duc.orders, [(1, (48, 50), [scout])])
        self.assertFalse(ai.duc.sites)
        ai.facts["explored"][(50, 50)] = 15
        self.assertIn("RR:P1:OUTCAMP", ai.step(1420))
        self.assertEqual(ai.duc.sites, [("mining-camp", (48, 50), (48, 50))])
        post = obj((48, 50), "mining-camp", 903, cmd=2)
        post[19] = 0
        idle = [obj((47, 50), "villager-class", cmd=3) for _ in range(4)]
        carrying = obj((48, 51), "villager-class", cmd=3)
        carrying[16] = 5
        ai.facts["objects"].extend([post, obj((48, 49), "villager-class", cmd=3, action=602),
                                    carrying, obj((48, 49), "villager-class", cmd=3, gather=0), *idle])
        self.assertNotIn("RR:P1:CAMPREADY", ai.step(1425))
        self.assertFalse(ai.duc.orders)
        post[19] = 2
        events = list(records(ai.step(1440)))
        self.assertEqual([e["RESOURCE"] for e in events if e["EVENT"] in ("CAMPREADY", "HARVEST")], [3, 3])
        self.assertEqual(ai.duc.orders, [("action-default", (50, 50), idle[:3])])
        ai.step(1445)
        self.assertFalse(ai.duc.orders or ai.duc.sites)

    def test_unsafe_unseen_covered_or_unreachable_outcrops_never_get_a_camp(self):
        for cause in ("unseen", "fog", "alert", "pending", "foundation", "covered", "inaccessible",
                      "depleted", "unsafe-road", "enemy-tower", "second-enemy", "forest"):
            with self.subTest(cause=cause):
                ai = self.outskirts()
                if cause == "unseen":
                    ai.facts["explored"][(34, 50)] = 0
                elif cause == "fog":
                    ai.facts["explored"][(48, 50)] = 128
                elif cause == "alert":
                    ai.facts["up-enemy-units-in-town"] = 4
                elif cause == "pending":
                    ai.facts["up-pending-objects c: mining-camp"] = 1
                elif cause == "foundation":
                    ai.facts["building-type-count-total mining-camp"] = 2
                elif cause == "covered":
                    ai.facts["objects"].append(obj((54, 50), "mining-camp", cmd=2))
                elif cause == "inaccessible":
                    ai.facts["paths"][(48, 50)] = 65535
                elif cause == "depleted":
                    ai.facts["objects"][1][19] = 4
                elif cause == "unsafe-road":
                    ai.facts["objects"].append(obj((30, 47), "cavalry-class", player=2))
                elif cause == "enemy-tower":
                    ai.facts["objects"].append(obj((57, 50), 952, player=2, cmd=10))
                elif cause == "second-enemy":
                    ai.facts["enemies"].add(4)
                    ai.facts["objects"].append(obj((49, 52), "infantry-class", player=2))
                elif cause == "forest":
                    ai.facts.update({"map-type 9": False, "map-type 12": True})
                for second in (1400, 1401):
                    self.assertNotIn("RR:P1:OUTCAMP", ai.step(second))
                    self.assertFalse(ai.duc.sites)

    def test_an_enemy_arriving_after_the_foundation_blocks_the_followup(self):
        ai = self.outskirts()
        self.assertIn("RR:P1:OUTCAMP", ai.step(1400))
        ai.facts["objects"].extend([obj((48, 50), "mining-camp", cmd=2),
                                    obj((48, 49), "villager-class", cmd=3),
                                    obj((49, 52), "cavalry-class", player=2)])
        self.assertIn("RR:P1:CAMPREADY", ai.step(1420))
        self.assertFalse(ai.duc.orders)

    def test_a_missing_gold_patch_does_not_starve_wood_or_stone(self):
        for resource, size, camp in ((1, 1, None), (1, 6, "lumber-camp"), (2, 2, "mining-camp")):
            with self.subTest(resource=resource, size=size):
                ai = self.outskirts()
                ai.facts["objects"].pop()
                for i in range(size):
                    node = obj((50, 50 + i), resource, player=0, cmd=1)
                    node[19] = 2 if resource == 1 else 3
                    ai.facts["objects"].append(node)
                ai.facts["can-build lumber-camp"] = True
                ai.facts["sites"].add(("lumber-camp", (48, 50)))
                ai.step(1400)
                self.assertFalse(ai.duc.sites)
                ai.step(1412)
                if resource == 2:
                    self.assertFalse(ai.duc.sites)
                    ai.step(1424)
                self.assertEqual(ai.duc.sites, [(camp, (48, 50), (48, 50))] if camp else [])


class FieldControl(unittest.TestCase):
    def test_home_defenders_break_pursuit_without_recalling_explorers_or_forward_units(self):
        ai = Snapshot()
        chaser, moving, scout, outside = [obj((x, 50), "cavalry-class") for x in (35, 34, 33, 42)]
        scout[6] = 705
        ai.facts.update({"map-type 9": True, "current-age": 1, "up-enemy-units-in-town": 3,
                         "points": {"position-self": (20, 50)}, "objects": [chaser, moving, scout, outside]})
        ai.step(820)
        self.assertFalse(ai.duc.orders)
        for unit in (chaser, moving, scout, outside):
            unit.update({"point": (41, 50), 6: 700})
        moving[6] = 710
        self.assertIn("RR:P1:RECALL", ai.step(823))
        self.assertEqual(len(ai.duc.orders), 1)
        action, point, units = ai.duc.orders[0]
        self.assertEqual((action, point, len(units)), (1, (20, 50), 1))
        self.assertIs(units[0], chaser)

    def early_pair(self):
        ai = Snapshot()
        troops = battlefield(ai, 2)
        for unit in troops:
            unit["types"] = (947, "scout-cavalry-line")
        victim = obj((80, 50), "villager-class", player=2, cmd=3)
        ai.facts["objects"][-1] = victim
        ai.facts.update({"map-type 9": True, "current-age": 1, "unit-type-count scout-cavalry-line": 2})
        ai.facts["explored"][victim["point"]] = 15
        self.assertIn("RR:P1:PROBE", ai.step(780))
        self.assertEqual(ai.duc.orders[0][:2], (1, (64, 50)))
        self.assertIn("RR:P1:RALLY", ai.step(784))
        for unit in troops:
            unit["point"] = (64, 50)
        self.assertIn("RR:P1:ATTACK", ai.step(786))
        for unit in troops:
            unit["point"] = (74, 50)
        event, = (r for r in records(ai.step(788)) if r["EVENT"] == "HARASS")
        self.assertEqual((event["VICTIM"], event["GROUP"]), (id(victim), 2))
        return ai, troops, victim

    def test_worker_chase_is_bounded_not_reissued_and_does_not_revisit_the_ambush(self):
        for risk in ("distance", "timeout", "fog", "tower", "reinforcements"):
            with self.subTest(risk=risk):
                ai, troops, victim = self.early_pair()
                self.assertNotIn("RR:P1:HARASS", ai.step(790))
                self.assertFalse(ai.duc.orders)
                if risk == "distance":
                    victim["point"] = (86, 50)
                    ai.facts["explored"][victim["point"]] = 15
                    for unit in troops:
                        unit["point"] = (80, 50)
                elif risk == "fog":
                    ai.facts["explored"][victim["point"]] = 128
                elif risk == "tower":
                    ai.facts["objects"].append(obj((90, 50), 952, player=2, cmd=10))
                elif risk == "reinforcements":
                    ai.facts["objects"].extend(obj((88, y), "archery-class", player=2) for y in (50, 51))
                now = 796 if risk == "timeout" else 792
                self.assertIn("RR:CAUSE=2" if risk == "reinforcements" else "RR:CAUSE=10", ai.step(now))
                self.assertEqual(ai.duc.orders, [(1, (20, 50), troops)])
                ai.facts["objects"].append(obj((20, 115), "mining-camp", 903, player=2, cmd=10))
                self.assertIn("RR:P1:PROBE", ai.step(now + 18))
                self.assertEqual(ai.duc.point("gl-mark-x"), (20, 115))

    def test_full_wave_releases_only_hunters_then_regroups_if_front_leaves_the_objective(self):
        ai = Snapshot()
        troops = battlefield(ai)
        ai.step(1200)
        ai.step(1212)
        for unit in troops:
            unit["point"] = (64, 50)
        ai.step(1215)
        for unit in troops:
            unit["point"] = (78, 50)
        victim = obj((80, 51), "villager-class", player=2, cmd=3)
        ai.facts["objects"].append(victim)
        ai.facts["explored"][victim["point"]] = 15
        self.assertIn("RR:P1:HARASS", ai.step(1218))
        ai.facts["objects"].remove(victim)
        self.assertIn("RR:P1:BREAK", ai.step(1221))
        self.assertEqual(ai.duc.orders, [(1, (78, 50), troops[:5])])
        for unit in troops:
            unit["point"] = (94, 50)
        self.assertIn("RR:CAUSE=10", ai.step(1224))
        self.assertEqual(ai.duc.orders[0][1], (20, 50))

    def test_feudal_pair_can_leave_a_late_member_and_the_home_counter_behind(self):
        ai = Snapshot()
        troops = battlefield(ai, 6)
        troops[0].update({"types": ("infantry-class", "spearman-line"), 81: 93})
        ai.facts.update({"map-type 9": True, "current-age": 1, "players-unit-type-count any-enemy scout-cavalry-line": 3})
        ai.step(800)
        self.assertIn("RR:RAID=1", ai.step(804))
        self.assertNotIn(troops[0], ai.duc.orders[0][2])
        for unit in troops[1:3]:
            unit["point"] = (64, 50)
        self.assertIn("RR:P1:ATTACK", ai.step(806))

    def test_raiders_take_an_exposed_worker_en_route_and_leave_an_empty_site(self):
        for protected in (False, True):
            ai = Snapshot()
            troops = battlefield(ai, 5)
            ai.facts["map-type 9"] = True
            ai.step(1200)
            ai.step(1212)
            for unit in troops:
                unit["point"] = (42, 50)
            victim = obj((49, 50), "villager-class", player=2, cmd=3, hp=7)
            ai.facts["objects"].extend([victim, obj((44, 51), "villager-class", player=2, cmd=3)])
            ai.facts["explored"].update({victim["point"]: 15, (44, 51): 15})
            if protected:
                ai.facts["objects"].append(obj((60, 50), "town-center", 903, player=2, cmd=10))
            events = ai.step(1215)
            if protected:
                self.assertNotIn("RR:P1:HARASS", events)
                self.assertFalse(ai.duc.orders)
                continue
            self.assertIn("RR:P1:HARASS", events)
            self.assertEqual(ai.duc.orders, [("action-default", victim["point"], troops[:3])])
            ai.facts["objects"] = [o for o in ai.facts["objects"] if "villager-class" not in o["types"]]
            ai.step(1218)
            self.assertIn("RR:CAUSE=9", ai.step(1227))
            self.assertEqual(ai.duc.orders, [(1, (20, 50), troops[:3])])

    def test_ram_screen_leads_against_archers_and_never_sends_the_gun_ahead(self):
        ai = Snapshot()
        troops = battlefield(ai)
        ram = obj((20, 50), "battering-ram-line")
        gun = obj((21, 50), -235, reach=12)
        ai.facts["objects"].extend((ram, gun))
        ai.facts.update({"players-unit-type-count any-enemy archer-line": 9,
                         "unit-type-count battering-ram-line": 1, "unit-type-count -235": 1})
        ai.step(1200)
        self.assertIn("RR:BATTERY=2", ai.step(1212))
        self.assertEqual(ai.duc.orders[0], (1, (64, 50), [ram]))
        for unit in troops:
            unit["point"] = (64, 50)
        self.assertNotIn("RR:P1:ATTACK", ai.step(1215))
        ram["point"] = (64, 50)
        self.assertIn("RR:P1:ATTACK", ai.step(1218))
        self.assertEqual(ai.duc.orders, [(1, (80, 50), [ram])])
        ram["point"] = (69, 50)
        ai.step(1221)
        self.assertEqual(ai.duc.orders[0][:2], (1, (69, 50)))
        for unit in troops:
            unit["point"] = (69, 50)
        ram["point"] = (74, 50)
        ai.step(1224)
        self.assertEqual(ai.duc.orders[0][:2], (19, (80, 50)))
        ai.facts["objects"].remove(ram)
        self.assertIn("RR:CAUSE=3", ai.step(1227))

    def test_five_feudal_soldiers_can_raid_a_worker_and_recall_only_the_raiders(self):
        ai = Snapshot("duo")
        troops = battlefield(ai, 5)
        worker = obj((77, 50), "villager-class", player=2, cmd=3)
        ai.facts["objects"][-1] = worker
        del ai.facts["closest-enemy"]
        ai.facts.update({"map-type 9": True, "current-age": 1, "paths": {(61, 50): 41},
                         "explored": {(61, 50): 128, (77, 50): 15}})
        self.assertIn("RR:P1:PROBE", ai.step(900))
        rally, = (r for r in records(ai.step(912)) if r["EVENT"] == "RALLY")
        self.assertEqual((rally["FILTERED"], rally["STORED"], rally["GROUP"], rally["RAID"]), (3, 3, 3, 1))
        raiders = ai.duc.orders[0][2]
        self.assertEqual(len(raiders), 3)
        for unit in raiders:
            unit["point"] = (61, 50)
        attack, = (r for r in records(ai.step(915)) if r["EVENT"] == "ATTACK")
        self.assertEqual((attack["ECONOMIC"], attack["X"], attack["Y"]), (1, 77, 50))
        self.assertNotEqual(ai.state["gl-message"], ai.value("rr-push"))
        for unit in raiders:
            unit["point"] = (73, 50)
        self.assertIn("RR:P1:HARASS", ai.step(918))
        self.assertEqual(ai.duc.orders, [("action-default", worker["point"], raiders)])
        ai.facts["objects"].remove(raiders[0])
        events = ai.step(921)
        self.assertNotIn("up-retreat-now", events)
        self.assertEqual(ai.duc.orders, [(1, (20, 50), raiders[1:])])
        self.assertEqual(troops[-1]["point"], (20, 50))

    def test_main_army_selects_workers_before_closer_military_buildings(self):
        ai = Snapshot()
        battlefield(ai)
        ai.facts["objects"].extend([obj((38, 50), 903, "barracks", player=2, cmd=10),
                                    obj((88, 50), "villager-class", player=2, cmd=3)])
        ai.step(1200)
        self.assertEqual(ai.duc.point("gl-mark-x"), (88, 50))
        self.assertEqual(ai.duc.orders[0][1], (72, 50))

    def test_raiders_do_not_attack_an_army_a_castle_or_an_unknown_economy(self):
        for case in ("defenders", "castle", "only-barracks", "forest", "alert"):
            with self.subTest(case=case):
                ai = Snapshot()
                battlefield(ai, 4)
                ai.facts.update({"map-type 9": case != "forest", "map-type 12": case == "forest",
                                 "unit-type-count battering-ram-line": 1})
                if case == "defenders":
                    ai.facts["objects"].extend(obj((82, 50), "cavalry-class", player=2) for _ in range(3))
                elif case == "castle":
                    ai.facts["objects"].append(obj((80, 50), "castle", 903, player=2, cmd=10))
                elif case == "only-barracks":
                    ai.facts["objects"][-1]["types"] = ("barracks", 903)
                elif case == "alert":
                    ai.facts["up-enemy-units-in-town"] = 3
                log = ai.step(1200) + ai.step(1212)
                self.assertNotIn("RR:P1:RALLY", log)
                self.assertNotIn("RR:P1:ATTACK", log)
                if case == "defenders":
                    self.assertIn("RR:CAUSE=2", log)

    def test_failed_group_readback_does_not_log_a_phantom_rally(self):
        ai = Snapshot()
        battlefield(ai)
        ai.step(1200)
        with patch.object(ai.duc, "groups", {}):
            original = ai.duc.apply

            def failed_restore(op, args, compare):
                if op == "up-set-group":
                    return True
                return original(op, args, compare)

            with patch.object(ai.duc, "apply", failed_restore):
                events = ai.step(1212)
        self.assertNotIn("RR:P1:RALLY", events)
        self.assertIn("RR:CAUSE=8", events)
        self.assertFalse(ai.duc.orders)

    def test_no_sighted_object_means_scout_not_blind_charge(self):
        ai = Snapshot()
        battlefield(ai)
        ai.facts["objects"].pop()
        ai.facts["points"]["rr-opposite"] = (99, 69)
        for t in (1500, 1512, 1610):
            events = ai.step(t)
            self.assertNotIn("RR:P1:ATTACK", events)
            self.assertTrue(all(len(units) == 1 for _, _, units in ai.duc.orders))

    def test_scout_before_committing_and_ignore_a_distant_wall(self):
        ai = Snapshot()
        troops = battlefield(ai)
        ai.facts.update({"players-building-type-count any-enemy stone-wall-line": 12})
        ai.facts["objects"].extend(obj((5, y), "wall-class", player=2, cmd=10) for y in range(12))
        self.assertIn("RR:P1:PROBE", ai.step(1200))
        self.assertEqual(len(ai.duc.orders[0][2]), 1)
        self.assertNotIn("RR:P1:ATTACK", ai.step(1206))
        self.assertIn("RR:P1:RALLY", ai.step(1212))
        self.assertLess(len(ai.duc.orders[0][2]), len(troops))
        for unit in troops:
            unit["point"] = (64, 50)
        self.assertIn("RR:P1:ATTACK", ai.step(1215))
        self.assertEqual(ai.duc.orders[0][1], (80, 50))
        self.assertNotIn("RR:P1:ATTACK", ai.step(1219))

    def test_closed_or_unexplored_route_cannot_time_out_into_a_charge(self):
        for reason in ("wall", "inactive-wall", "blocked", "unexplored"):
            with self.subTest(reason=reason):
                ai = Snapshot()
                battlefield(ai)
                if reason in ("wall", "inactive-wall"):
                    ai.facts["objects"].extend(dict(obj((80, y), "wall-class", player=2, cmd=10),
                                                    inactive=reason == "inactive-wall") for y in (49, 50, 51))
                elif reason == "blocked":
                    ai.facts["paths"].clear()
                else:
                    ai.facts["explored"].clear()
                ai.step(1200)
                self.assertNotIn("RR:P1:RALLY", ai.step(1215))
                events = ai.step(1281)
                self.assertIn("RR:P1:REGROUP", events)
                self.assertNotIn("RR:P1:ATTACK", events)
                self.assertIn("RR:P1:PROBE", ai.step(1322))

    def test_alternative_economy_has_to_be_seen_and_outside_the_tower(self):
        ai = Snapshot()
        battlefield(ai)
        ai.facts["objects"].extend([obj((80, 50), 952, player=2, cmd=10),
                                     obj((20, 118), "mining-camp", 903, player=2, cmd=10)])
        ai.facts["explored"].update({(20, 118): 128, (20, 102): 15})
        ai.facts["paths"][(20, 102)] = 52
        self.assertIn("RR:P1:FLANK", ai.step(1200))
        self.assertEqual(ai.duc.orders[0][1], (20, 102))
        self.assertIn("RR:P1:RALLY", ai.step(1212))

    def test_do_not_flank_straight_through_the_original_castle(self):
        ai = Snapshot()
        battlefield(ai)
        ai.facts["objects"].extend([obj((80, 50), "castle", 903, player=2, cmd=10),
                                     obj((116, 50), "mining-camp", 903, player=2, cmd=10)])
        ai.facts["explored"][(116, 50)] = 128
        self.assertNotIn("RR:P1:FLANK", ai.step(1200))
        self.assertNotIn("RR:P1:RALLY", ai.step(1212))

    def test_probing_counts_sighted_reinforcements_but_not_allies(self):
        for hostile in (True, False):
            with self.subTest(hostile=hostile):
                ai = Snapshot("flank")
                battlefield(ai)
                ai.facts.update({"attacker": 3, "allies": set() if hostile else {3}})
                if hostile:
                    ai.facts["enemies"].add(3)
                for player in (2, 3):
                    ai.facts["objects"].extend(obj((66, 50), "infantry-class", player=player)
                                               for _ in range(10))
                ai.step(1200)
                orders = ai.step(1212)
                self.assertEqual("RR:P1:RALLY" in orders, not hostile)
                if hostile:
                    self.assertIn("RR:CAUSE=2", orders)
                    self.assertIn("RR:ENEMY=20", orders)

    def test_reinforcements_at_home_cannot_hide_losses_or_local_disadvantage(self):
        for reason in ("losses", "outnumbered"):
            with self.subTest(reason=reason):
                ai = Snapshot()
                troops = battlefield(ai)
                ai.step(1200)
                ai.step(1212)
                for unit in troops:
                    unit["point"] = (64, 50)
                ai.step(1215)
                ai.facts["soldier-count"] = 50
                ai.facts["objects"].extend(obj((20, 50), "infantry-class") for _ in range(40))
                if reason == "losses":
                    del ai.facts["objects"][:5]
                else:
                    ai.facts["objects"].extend(obj((66, 50), "cavalry-class", player=2) for _ in range(19))
                retreat = ai.step(1218)
                self.assertIn("up-retreat-now", retreat)
                self.assertIn("RR:CAUSE=1" if reason == "losses" else "RR:CAUSE=2", retreat)
                self.assertNotIn("RR:P1:PROBE", ai.step(1240))

    def test_fast_units_wait_for_ram_and_withdraw_it_with_the_escort(self):
        ai = Snapshot()
        troops = battlefield(ai)
        ram = obj((20, 50), "battering-ram-line", base=1258)
        ai.facts["objects"].extend([ram, obj((80, 50), "castle", 903, player=2, cmd=10)])
        ai.facts["unit-type-count battering-ram-line"] = 1
        ai.step(1200)
        ai.step(1212)
        for unit in troops:
            unit["point"] = (64, 50)
        self.assertNotIn("RR:P1:ATTACK", ai.step(1215))
        self.assertEqual(ai.duc.orders, [])
        ram["point"] = (63, 50)
        self.assertIn("RR:P1:ATTACK", ai.step(1218))
        self.assertEqual(ai.duc.orders[0][2], [ram])
        ram["point"] = (69, 50)
        ai.step(1221)
        self.assertEqual(ai.duc.orders[0][1], (69, 50))
        for unit in troops:
            unit["point"] = (68, 50)
        ram["point"] = (77, 50)
        troops[0]["point"] = (77, 50)
        retreat = ai.step(1224)
        self.assertIn("RR:CAUSE=4", retreat)
        self.assertIn("up-retreat-now", retreat)
        self.assertIn((1, (20, 50), [ram]), ai.duc.orders)

    def test_long_range_battery_does_not_pull_the_screen_under_a_castle(self):
        ai = Snapshot()
        troops = battlefield(ai)
        gun = obj((20, 50), -235, reach=12, base=36)
        ai.facts["objects"].extend([gun, obj((80, 50), "castle", 903, player=2, cmd=10)])
        ai.facts["unit-type-count -235"] = 1
        ai.step(1200)
        ai.step(1212)
        for unit in troops + [gun]:
            unit["point"] = (64, 50)
        self.assertIn("RR:P1:ATTACK", ai.step(1215))
        self.assertEqual(ai.duc.orders, [("action-default", (80, 50), [gun])])
        gun["point"] = (68, 50)
        ai.step(1218)
        self.assertEqual(ai.duc.orders[0][1], (68, 50))
        ai.facts["objects"].remove(gun)
        self.assertIn("up-retreat-now", ai.step(1221))

    def test_gunners_cover_spears_and_move_only_after_firing(self):
        ai = Snapshot()
        guns = [obj((20, 50), "hand-cannoneer", 944, reach=7) for _ in range(4)]
        screen = obj((21, 50), "spearman-line", "infantry-class")
        threat = obj((22, 50), "cavalry-class", player=2, hp=4)
        ai.facts.update({"current-age": 2, "up-enemy-units-in-town": 3, "attacker": 2,
                         "enemies": {2}, "points": {"position-self": (20, 50)},
                         "unit-type-count hand-cannoneer": 4, "unit-type-count spearman-line": 1,
                         "objects": [*guns, screen, threat], "paths": {(18, 50): 2},
                         "explored": {(18, 50): 15}})
        ai.step(960)
        self.assertEqual(ai.duc.orders[0][2], guns[:2])
        self.assertEqual(ai.duc.orders[1][2], [screen])
        for gun in guns:
            gun[55] = 1900
        ai.step(963)
        self.assertEqual(len(ai.duc.orders), 1)
        self.assertEqual(ai.duc.orders[0][2], [screen])
        for gun in guns:
            gun[55] = 1100
        ai.step(966)
        self.assertIn((1, (18, 50), guns), ai.duc.orders)
        self.assertNotIn(screen, ai.duc.orders[0][2])
        ai.facts["paths"].clear()
        ai.step(969)
        self.assertFalse(any(action == 1 for action, _, _ in ai.duc.orders))
