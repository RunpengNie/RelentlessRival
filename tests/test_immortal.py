"""Run the extension rules, not Immortal's compiled C++ state machine."""

from functools import cache
from pathlib import Path
import re
import sys
import unittest

from check_matrix import check_commands
from duc import forest_gap, obj
from test_ai import Snapshot, compile_rules, parse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from RelentlessImmortal import build


@cache
def package():
    return {p.name: data.decode("ascii").replace("\r\n", "\n")
            for p, data in build.package(build.ORIGINAL.read_bytes()).items()}


@cache
def extension(inca, multiplayer=False):
    if build.ORIGINAL.is_file():
        files = package()
        host = files[f"{build.NAME}.per"]
        aliases = host[host.index("(defconst rim-neighbors"):host.index("; Rule #0")]
        modules = [files[name + ".per"] for name in build.MODULES]
    else:
        # No third-party script in a clean checkout. Supply only the host
        # alias used by the extension and still exercise every new rule.
        aliases = build.aliases(dict.fromkeys(build.INCA, 0) | {"mill": 68})
        modules = [(build.FOREST if name == "forest" else build.HERE / f"{name}.per")
                   .read_text("ascii").replace('"RR:', '"RI:') for name in build.MODULES]
    flags = {"INCAN-CIV"} if inca else set()
    if multiplayer:
        flags.add("UP-MULTIPLAYER-GAME")
    return compile_rules(parse("\n".join([aliases, *modules]), flags))


def player(inca=False, role="solo"):
    ai = Snapshot(role, script=extension(inca))
    ai.state.update({"sn-focus-player-number": 7, "vec22_x": 1300, "vec22_y": 2900})
    ai.facts.update({"civ-selected incan": inca, "points": {"position-self": (20, 50)}})
    return ai


@cache
def host_rules():
    header, *parts = build.RULE.split(package()[f"{build.NAME}.per"])
    constants = {name: int(value) for name, value in re.findall(r"\(defconst (\S+) (-?\d+)\)", header)}
    constants.update(extension(True)[0])
    return constants, parts[1::2]


def fragment(*numbers):
    """Execute a straight-line portion of the actual patched host with supplied registers."""
    constants, rules = host_rules()
    selected = compile_rules(parse("\n".join(rules[n] for n in numbers)))[1]
    ai = Snapshot(script=(constants, selected))
    ai.goals.update({constants["vec41"]: "vec41_F", constants["vec41"] + 2: "vec41_S"})
    return ai


class Assembly(unittest.TestCase):
    @unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
    def test_game_entry_stays_stable_but_reports_the_release_in_game(self):
        files = package()
        entry, = [key[:-3] for key in files if key.endswith(".ai")]
        self.assertEqual(entry, "RelentlessImmortal")
        host = files[entry + ".per"]
        self.assertLessEqual(len(build.DISPLAY_NAME), 24)
        self.assertIn(f'(up-change-name "{entry} {build.VERSION}")', host)
        self.assertIn(f'(chat-to-all "{build.NAME} v{build.VERSION}")', host)
        self.assertEqual(re.findall(r'\(load "RelentlessImmortal/(\w+)"\)', host), list(build.MODULES))
        for module in build.MODULES:
            self.assertIn(module + ".per", files)

    def test_reject_other_compiled_versions(self):
        with self.assertRaisesRegex(ValueError, "rule layout"):
            build.package(b"not the expected Immortal")

    @unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
    def test_every_jump_and_return_stays_in_its_rule_and_only_local_capabilities_change(self):
        old = build.ORIGINAL.read_text("ascii")
        host = package()[f"{build.NAME}.per"]
        before = build.RULE.split(old)[2::2]
        after = build.RULE.split(host)[2::2]
        self.assertEqual(len(after), 9736)
        self.assertEqual(len(before), len(after))
        for i, (a, b) in enumerate(zip(before, after)):
            self.assertEqual(build.JUMPS.findall(a), build.JUMPS.findall(b), i)
            self.assertEqual(a.count("(defrule"), b.count("(defrule"), i)
        self.assertEqual(before[15], after[15])  # Opponent's count table.
        self.assertEqual(before[6258], after[6258])  # Obsolete mining camp deletion.
        self.assertEqual(before[9233], after[9233])  # Carcass gathering.
        self.assertIn("rim-lumber-camp", after[3911])
        self.assertIn("rim-mining-camp", after[3911])
        self.assertIn("rim-eagle-scout", after[7206])
        self.assertIn("rim-militia", after[7206])
        self.assertIn("rim-ri-eagle-warrior", after[6917])
        for inca in (True, False):
            values, _ = extension(inca)
            script = compile_rules(parse(after[6423]))[1]
            ai = Snapshot(script=({**values, "building-type-count-total": 29}, script))
            ai.facts.update({"building-type-count 2556": 1, "building-type-count 562": 1,
                             "building-type-count mill": int(not inca)})
            ai.step()
            self.assertEqual(ai.state["var1174"], 1 if inca else 2)

    @unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
    def test_actual_drive_selectors_leave_deer_but_remove_the_three_wild_chickens(self):
        host = package()[f"{build.NAME}.per"]
        rules = build.RULE.split(host)[2::2]
        for i in (3605, 8485, 8503, 8910, 9032):
            with self.subTest(rule=i):
                actions = re.findall(r"\(up-find-resource c: class-prey-animal [^)]+\)|"
                                     r"\(up-remove-objects search-remote object_data-upgrade-type [^)]+\)", rules[i])
                source = "(defconst class-prey-animal 909)\n(defconst object_data-upgrade-type 82)\n"
                ai = Snapshot(script=compile_rules(parse(source + "(defrule (true) => " + " ".join(actions) + ")")))
                herd = [obj((28, 50), 909, kind, base=kind, player=0, cmd=1) for kind in (2084, 2086, 2088, 65)]
                ai.facts["objects"] = herd
                ai.step()
                self.assertEqual(ai.duc.lists["search-remote"], [herd[-1]])

    @unittest.skipUnless((build.RESOURCES / "commands.js").is_file(), "local AIRef required")
    def test_extension_commands(self):
        check_commands(build.RESOURCES / "commands.js", [extension(True), extension(False)])


@unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
class HostDecisions(unittest.TestCase):
    def test_three_dropsite_roles_reserve_one_settlement_per_budget(self):
        ai = fragment(695, 753, 6401, 6765, 532, 6426)
        ai.facts["civ-selected incan"] = True
        ai.state.update({"170": 2556, "171": 2556, "vec412_W": 0, "var789": 2556})
        costs = [order for order in ai.step() if order.startswith("up-add-object-cost")]
        self.assertEqual(len(costs), 1)
        self.assertEqual(ai.state["vec412_W"], 0)
        for count, expected in ((0, 125), (1, 0)):
            ai = fragment(6426)
            ai.facts.update({"civ-selected incan": True, "building-type-count 2556": count})
            ai.step()
            self.assertEqual(ai.state.get("vec412_W", 0), expected)

    def test_host_orders_respect_outstanding_foundations_and_only_actual_orders_lock(self):
        ai = fragment(473)
        ai.state["var672"] = 2556
        ai.facts.update({"up-can-build 0 g: var672": True, "building-type-count 2556": 1})
        self.assertFalse(ai.step())
        ai.facts["building-type-count-total 2556"] = 2
        self.assertIn("up-jump-direct g: ___ra3___", ai.step())
        ai.facts.update({"building-type-count 2556": 2, "wood-amount": 299})
        self.assertIn("up-jump-direct g: ___ra3___", ai.step())
        ai.facts["wood-amount"] = 300
        self.assertFalse(ai.step())
        for building, dry_run, locked in ((2556, 1, 0), (109, 0, 0), (2556, 0, 1)):
            ai = fragment(491)
            ai.state.update({"var672": building, "var675": dry_run})
            ai.duc.store("vec2153", (33, 50))
            ai.step()
            self.assertEqual(ai.state.get("rim-issued", 0), locked)

    def test_placement_prefers_more_resource_types_not_more_trees_and_respects_spacing(self):
        ai = fragment(483, 485)
        ai.state.update({"var672": 2556, "var676": 2147483647, "rim-done": 0})
        gold = obj((39, 50), 3, 932, player=0, cmd=1)
        gold[19] = 3
        ai.facts["objects"] = [gold, *(obj((30, y), 1, 915, player=0, cmd=1) for y in range(46, 55))]
        for point, cost in (((30, 50), 0), ((34, 50), 400)):
            ai.duc.store("vec2156", point)
            ai.state["varTmp1870"] = cost
            ai.step()
        self.assertEqual(ai.duc.point("vec2153"), (34, 50))
        existing = obj((34, 56), 2556, cmd=2)
        ai.facts["objects"].append(existing)
        for status in (0, 2):
            existing[19] = status
            ai.state.update({"varTmp1870": 0, "var676": 2147483647})
            ai.duc.store("vec2153", (-1, -1))
            ai.step()
            self.assertEqual(ai.duc.point("vec2153"), (-1, -1))

    def test_host_rejects_crowding_and_spends_less_freely_on_single_resource_sites(self):
        for building, status, wood, shared, allowed in (
                (70, 2, 400, True, False), (87, 0, 400, True, False),
                (82, 2, 185, True, True), (598, 0, 184, True, False),
                (598, 0, 224, False, False), (598, 0, 225, False, True)):
            with self.subTest(building=building, wood=wood):
                ai = fragment(483, 485)
                ai.state.update({"var672": 2556, "var676": 2147483647, "rim-done": 1, "varTmp1870": 100})
                ai.duc.store("vec2153", (-1, -1))
                ai.duc.store("vec2156", (30, 50))
                neighbor = obj((35, 50), 903, cmd=2, base=building)
                neighbor[19] = status
                ai.facts.update({"wood-amount": wood, "objects": [neighbor, obj((30, 52), 1, 915, player=0)]})
                if shared:
                    gold = obj((29, 53), 3, 932, player=0)
                    gold[19] = 3
                    ai.facts["objects"].append(gold)
                ai.step()
                self.assertEqual(ai.duc.point("vec2153") == (30, 50), allowed)

    def test_later_houses_and_production_cannot_fill_the_gap_but_farms_and_defenses_can(self):
        for kind in (12, 70, 84, 103, 109, 50, 79, 82, 236, 598):
            for status in (0, 2):
                with self.subTest(kind=kind, status=status):
                    ai = fragment(483, 485)
                    ai.state.update({"var672": kind, "var676": 2147483647, "varTmp1870": 120})
                    ai.duc.store("vec2153", (-1, -1))
                    ai.duc.store("vec2156", (63, 38))
                    site = obj((61.5, 42.5), 2556, 903, base=2556, cmd=2)
                    site[19] = status
                    ai.facts.update({"civ-selected incan": True, "building-type-count-total 2556": 1,
                                     "objects": [site, obj((62, 40), 1, 915, player=0)]})
                    ai.step()
                    self.assertEqual(ai.duc.point("vec2153") == (63, 38), kind in (50, 79, 82, 236, 598))
                    ai.duc.store("vec2156", (70, 38))
                    ai.state.update({"varTmp1870": 80, "var676": 100})
                    ai.step()
                    self.assertEqual(ai.duc.point("vec2153"), (70, 38))
                    self.assertEqual(ai.state["var676"], 80)

    def test_a_settlement_can_win_the_farm_anchor_even_before_food_workers_arrive(self):
        ai = fragment(850, 851)
        ai.state.update({"var1662": -2147483648, "sn-focus-player-number": 1})
        settlement = obj((30, 50), 2556, base=2556, cmd=2)
        ai.duc.lists["search-local"] = [obj((20, 50), 109, base=109, cmd=2), settlement]
        for index in range(2):
            ai.state["var1663"] = index
            ai.step()
        self.assertEqual(ai.state["var1659"], id(settlement))
        self.assertGreater(ai.state["var1662"], 0)

    def test_opening_farms_try_close_tc_slots_before_the_settlement_fallback(self):
        for age, farms, first in ((0, 2, True), (1, 5, True), (1, 6, False), (2, 2, False)):
            ai = fragment(854, 861)
            ai.facts.update({"civ-selected incan": True, "current-age": age, "building-type-count 2556": 1,
                             "building-type-count-total farm": farms})
            ai.state["var1659"] = 912
            orders = ai.step()
            self.assertEqual("up-jump-direct c: 860" in orders, first)
            self.assertEqual("up-jump-direct c: _fcn_place_farm_tc_close" in orders, first)
            if first:
                self.assertEqual(ai.state["___ra3___"], 862)

    def test_berry_workers_do_not_delay_close_farms_but_wood_and_opening_buildings_still_matter(self):
        for vils, change, floor in (
                (17, {}, 4), (22, {}, 6), (22, {"wood-amount": 84}, 0),
                (22, {"idle-farm-count": 1}, 0), (22, {"up-pending-objects c: 50": 1}, 0),
                (22, {"building-type-count-total barracks": 0}, 0), (22, {"town-under-attack": True}, 0)):
            ai = fragment(6825, 6826)
            ai.state.update({"71": vils, "var1921": 0})
            ai.facts.update({"civ-selected incan": True, "unit-type-count-total villager-forager": 3,
                             "building-type-count-total farm": 2, "building-type-count-total barracks": 1,
                             "wood-amount": 100, **change})
            ai.step()
            self.assertEqual(ai.state["var1921"], floor)

    def test_host_berry_selector_leaves_the_reserved_pair_alone(self):
        ai = fragment(8983)
        ai.duc.store("vec24", (6400, 13000))
        workers = [obj((64 + n, 130), 904, cmd=3, gather=0) for n in range(3)]
        for unit in workers:
            unit[73] = 1
        ai.facts["objects"] = workers
        ai.state.update({"rim-bird-a": id(workers[0]), "rim-bird-b": id(workers[1])})
        ai.step()
        self.assertEqual(ai.duc.lists["search-local"], workers[2:])

    def test_lure_goes_past_tc_and_never_reshoots_a_chasing_boar(self):
        ai = fragment(9167, 9168, 9169, 9173, 9174, 9181)
        ai.state.update({"timeMilli": 11000, "var3766": 4, "varTmp5211": 19646,
                         "varTmp5218": 19646, "varTmp5216": 25, "varTmp5220": 1,
                         "varTmp5224": 385, "varTmp5225": 481, "rim-prey-hp": 63})
        ai.duc.store("vec2Tmp629", (2300, 8200))
        ai.duc.store("vec2Tmp628", (2603, 8573))
        ai.duc.store("vec2Tmp627", (2500, 8360))
        ai.step()
        self.assertEqual(ai.state["var3766"], 4)
        x, y = ai.duc.point("vec2593")
        self.assertLess(x, 2300)
        self.assertLess(y, 8200)
        ai.state["varTmp5225"] = 230
        ai.step()
        self.assertEqual(ai.state["var3766"], 5)

    def test_first_carcass_blocks_second_lure_even_between_gatherer_orders(self):
        for remaining, engaged in ((160, False), (25, True)):
            ai = fragment(9145, 9155)
            ai.duc.store("vec24", (2300, 8200))
            previous = obj((22.5, 82.1), 910, player=0, cmd=1)
            previous.update({16: remaining, 19: 5})
            live = obj((32.5, 98.5), 910, player=0, cmd=1)
            live[16] = 340
            ai.facts["objects"] = [previous, live]
            ai.state.update({"151": -1, "var3762": id(live)})
            ai.step(183)
            self.assertEqual(ai.state["151"], id(live) if engaged else -1)

    def test_hunter_stops_shooting_without_waiting_for_a_new_destination(self):
        ai = fragment(9182)
        hunter = obj((24, 84), "villager-class", cmd=3)
        ai.duc.lists["search-local"] = [hunter]
        ai.duc.store("vec2593", (2224, 8107))
        ai.state.update({"varTmp5214": 600, "varTmp5234": 0, "varTmp5233": 7000, "msecPerLoop": 546})
        ai.step()
        self.assertEqual(ai.duc.orders, [(ai.value("action-move"), (2224, 8107), [hunter])])

    def test_tc_requires_the_prey_not_just_the_hunter_to_be_under_it(self):
        ai = fragment(9210, 9211)
        tc = obj((23, 82), 109, cmd=10)
        boar = obj((26.03, 85.73), 910, base=2737, player=0, cmd=1)
        ai.facts["objects"] = [tc, boar, obj((23, 82), "villager-class", cmd=3)]
        ai.state.update({"151": id(boar), "472": -1})
        ai.step()
        self.assertEqual(ai.state["472"], -1)
        boar["point"] = (23.41, 82.81)
        ai.step()
        self.assertEqual(ai.state["472"], id(tc))
        ai = fragment(9213, 9214)
        ai.duc.store("vec24", tc["point"])
        ai.facts["objects"] = [tc, boar, obj((23, 83), 910, base=2737, player=0, cmd=1)]
        ai.state.update({"151": id(boar), "472": id(tc)})
        tc.update({23: id(boar), 18: 3, ai.value("object_data-base-attack"): 5})
        boar["point"] = (26.37, 84.17)
        ai.step()
        self.assertEqual(ai.state["472"], -1)
        self.assertEqual(ai.duc.orders, [(ai.value("action-stop"), (23, 82), [tc])])

    def test_safe_lure_restart_only_for_a_healthy_unengaged_target(self):
        hunter = obj((25, 83), "villager-class", cmd=3)
        boar = obj((27, 89), 910, player=0, cmd=1)
        for target, hp, restart in ((-1, 69, True), (-1, 17, False), (id(hunter), 69, False)):
            ai = fragment(9188)
            ai.facts["objects"] = [hunter, boar]
            ai.state.update({"151": id(boar), "varTmp5213": -1, "var3766": 1, "varTmp5225": 800,
                             "varTmp5218": target, "rim-prey-hp": hp})
            ai.duc.lists["search-local"] = [hunter]
            ai.step()
            self.assertEqual(bool(ai.duc.orders), restart)


class Economy(unittest.TestCase):
    def test_settlement_roles_foundations_and_champi_upgrades(self):
        ai = player(True)
        ai.facts.update({"can-build 2556": True, "unit-type-count villager": 7, "wood-amount": 125,
                         "objects": [obj((32, 50), 1, 915, player=0), obj((21, 50), "villager-class", cmd=3)],
                         "paths": {(29, 50): 8}, "sites": {(2556, (29, 50))},
                         "explored": {(32, 50): 15, (29, 50): 15}})
        self.assertIn("RI:PLACEMENT=3", ai.step(120))
        self.assertEqual(ai.duc.sites, [(2556, (29, 50), (29, 50))])
        ai.facts.update({"building-type-count 2556": 1, "unit-type-count villager": 16,
                         "can-build barracks": True, "up-pending-objects c: 2556": 1, "wood-amount": 185})
        ai.facts["explored"][(12, 42)] = 15
        ai.facts["sites"].add(("barracks", (12, 42)))
        ai.facts["paths"][(12, 42)] = 12
        orders = ai.step(180)
        self.assertIn("RI:P1:BARRACKS", orders)
        self.assertEqual(ai.duc.sites, [("barracks", (12, 42), (12, 42))])
        ai.facts["building-type-count barracks"] = 1
        ai.facts["up-pending-objects c: 2556"] = 0
        gold = obj((34, 50), 3, 932, "gold", player=0, cmd=1)
        gold[19] = 3
        ai.facts.update({"objects": [gold, obj((34, 58), "wood", 915, player=0, cmd=1),
                                      obj((21, 50), "villager-class", cmd=3)],
                         "paths": {(34, 54): 15}, "sites": {(2556, (34, 54))},
                         "explored": {(34, 50): 15, (34, 58): 128, (34, 54): 15}})
        self.assertIn("RI:PLACEMENT=4", ai.step(184))
        self.assertEqual(ai.duc.sites, [(2556, (34, 54), (34, 54))])
        ai.facts.update({"building-type-count-total 2556": 2, "current-age": 1,
                         "building-type-count barracks": 1, "food-amount": 400, "gold-amount": 180,
                         "can-train -301": True})
        orders = ai.step(750)
        self.assertNotIn("build rim-settlement", orders)
        self.assertIn("train rim-champi", orders)
        for age, count, tech, name in ((1, 2, 1402, "runner"), (2, 3, 1351, "warrior"), (3, 8, 1352, "elite")):
            ai.facts.update({"current-age": age, "unit-type-count -301": count, f"can-research {tech}": True})
            self.assertIn("research rim-" + name, ai.step(800 * age))
            ai.facts[f"can-research {tech}"] = False

    def test_opening_barracks_skips_the_settlement_and_keeps_trying_home_sites(self):
        ai = player(True)
        ai.facts.update({"can-build barracks": True, "building-type-count 2556": 2,
                         "unit-type-count villager": 17, "can-build 2556": True, "wood-amount": 250,
                         "objects": [obj((13, 46), 2556, 903, cmd=2), obj((20, 49), "villager-class", cmd=3)],
                         "sites": {("barracks", (12, 42)), ("barracks", (20, 46)), ("barracks", (28, 50))},
                         "paths": {(12, 42): 11, (20, 46): 3, (28, 50): 8},
                         "explored": {(12, 42): 15, (20, 46): 15, (28, 50): 15}})
        for now in (500, 502):
            self.assertNotIn("build barracks", ai.step(now))
            self.assertFalse(ai.duc.sites)
        ai.step(504)
        self.assertEqual(ai.duc.sites, [("barracks", (28, 50), (28, 50))])

    def test_settlement_retries_a_different_patch_without_blind_opening_or_duplicate_orders(self):
        ai = player(True)
        house = obj((31, 54), 903, base=70, cmd=2)
        house[19] = 0
        ai.facts.update({"can-build 2556": True, "unit-type-count villager": 7, "wood-amount": 125,
                         "objects": [house, obj((32, 50), 1, 915, player=0), obj((20, 65), 1, 915, player=0),
                                     obj((21, 50), "villager-class", cmd=3)],
                         "paths": {(29, 50): 8, (20, 62): 13}, "sites": {(2556, (29, 50)), (2556, (20, 62))},
                         "explored": {pt: 15 for pt in ((32, 50), (29, 50), (20, 65), (20, 62))}})
        self.assertNotIn("build rim-settlement", ai.step(100))
        self.assertFalse(ai.duc.sites)
        ai.step(112)
        self.assertEqual(ai.duc.sites, [(2556, (20, 62), (20, 62))])
        ai.facts["objects"].remove(house)
        ai.step(130)
        self.assertFalse(ai.duc.sites)
        ai.state["rim-issued"] = 1
        ai.step(160)
        self.assertFalse(ai.duc.sites)
        ai.facts["building-type-count-total 2556"] = 1
        ai.step(220)
        self.assertFalse(ai.duc.sites)

    def test_stationary_food_never_tasks_scouts_builders_or_gold_miners(self):
        for chicken in (2084, 2086, 2088, 2083, 2085, 2087, 65):
            with self.subTest(chicken=chicken):
                ai = player()
                workers = [obj((23, 50), "villager-class", cmd=3, action=609, gather=0) for _ in range(4)]
                ai.facts.update({"unit-type-count villager": 10, "explored": {(27, 50): 15},
                                 "paths": {(27, 50): 6}, "objects": [
                                     obj((20, 50), "town-center", cmd=10),
                                     obj((25, 50), "scout-cavalry-line"),
                                     obj((25, 50), "villager-class", cmd=3, action=602, gather=0),
                                     obj((26, 50), "villager-class", cmd=3, action=609, gather=3),
                                     obj((27, 50), chicken, base=chicken, player=0, cmd=1), *workers]})
                ai.step(240)
                expected = [("action-default", (27, 50), workers[:2])] if chicken in (2084, 2086, 2088) else []
                self.assertEqual(ai.duc.orders, expected)
                self.assertEqual(ai.duc.center, (13, 29))
                ai.step(241)
                self.assertFalse(ai.duc.orders)
                ai.facts["paths"].clear()
                ai.step(280)
                self.assertFalse(ai.duc.orders)

    def test_chicken_takes_a_pair_from_berries_not_farms_or_the_boar_runner(self):
        ai = player(True)
        bird = obj((71.5, 141.5), 2084, 909, base=2084, player=0, cmd=1)
        crew = [obj((63 + i, 131), "villager-class", cmd=3, action=609, gather=0) for i in range(5)]
        for worker, target in zip(crew, (949, 910, 907, 907, 907)):
            worker[7] = target
        crew[2][73] = 5
        idle = obj((70, 140), "villager-class", cmd=3)
        ai.facts.update({"unit-type-count villager": 20, "points": {"position-self": (64, 130)},
                         "objects": [bird, obj((71.5, 136.5), 2556, cmd=2), idle, *crew],
                         "paths": {(71, 141): 14}, "explored": {(71, 141): 15}})
        orders = ai.step(467)
        self.assertIn("RI:GROUP=2", orders)
        self.assertIn(f"RI:BIRD={id(bird)}", orders)
        self.assertEqual(ai.duc.orders, [("action-default", bird["point"], crew[3:])])
        self.assertEqual({ai.state["rim-bird-a"], ai.state["rim-bird-b"]}, {id(w) for w in crew[3:]})
        ai.step(474)
        self.assertFalse(ai.duc.orders)
        ai.facts["town-under-attack"] = True
        ai.step(475)
        self.assertEqual((ai.state["rim-bird-a"], ai.state["rim-bird-b"]), (-1, -1))

    def test_one_existing_hunter_gets_one_partner_and_a_full_pair_is_left_alone(self):
        for attached in (0, 1, 2):
            ai = player()
            bird = obj((25, 50), 2086, 909, base=2086, player=0, cmd=1)
            bird[32] = 2
            hunters = [obj((25, 51), "villager-class", cmd=3, action=613, gather=0) for _ in range(attached)]
            for hunter in hunters:
                hunter[23] = id(bird)
            helper = obj((22, 50), "villager-class", cmd=3)
            ai.facts.update({"objects": [bird, obj((20, 50), "town-center", cmd=10), *hunters, helper],
                             "unit-type-count villager": 12, "paths": {(25, 50): 3},
                             "explored": {(25, 50): 15}})
            ai.step(320)
            self.assertEqual(ai.duc.orders, [("action-default", bird["point"], [helper])] if attached == 1 else [])
            if attached == 1:
                self.assertEqual(ai.state["rim-bird-b"], id(hunters[0]))

    def test_a_lone_worker_finishes_meat_before_starting_a_live_bird(self):
        ai = player()
        fresh = obj((22, 50), 2084, 909, base=2084, player=0, cmd=1)
        meat = obj((26, 50), 2088, 909, base=2088, player=0, cmd=1)
        meat.update({19: 5, 16: 18, "inactive": True})
        worker = obj((23, 50), "villager-class", cmd=3, action=609, gather=0)
        ai.facts.update({"objects": [fresh, obj((20, 50), "town-center", cmd=10), worker],
                         "unit-type-count villager": 12, "paths": {(22, 50): 1, (26, 50): 3},
                         "explored": {(22, 50): 15, (26, 50): 15}})
        ai.step(300)
        self.assertFalse(ai.duc.orders)
        ai.facts["objects"].append(meat)
        ai.step(306)
        self.assertEqual(ai.duc.orders, [("action-default", meat["point"], [worker])])

    def test_only_nearby_carcasses_dispatch_gatherers_not_a_live_or_distant_boar(self):
        for pt, status, gather in (((22.5, 82.1), 5, True), ((31.47, 96.18), 5, False),
                                   ((23.4, 82.8), 2, False)):
            ai = player(True)
            boar = obj(pt, 910, player=0, cmd=1, base=2737)
            boar.update({16: 260, 19: status})
            workers = [obj((23, 82), "villager-class", cmd=3, gather=0) for _ in range(5)]
            workers[0][73] = 5
            ai.facts.update({"unit-type-count villager": 10, "points": {"position-self": (23, 82)},
                             "objects": [boar, *workers], "paths": {tuple(int(x) for x in pt): 1}})
            events = ai.step(155)
            self.assertEqual("RI:P1:BOARFOOD" in events, gather)
            self.assertEqual(ai.duc.orders, [("action-default", pt, workers[1:])] if gather else [])

    def test_distant_flock_gets_a_local_dropsite_only_when_seen_and_reachable(self):
        for incan, site in ((False, 68), (True, 2556)):
            with self.subTest(incan=incan):
                ai = player(incan)
                ai.facts.update({"unit-type-count villager": 10, "wood-amount": 250,
                                 "building-type-count 2556": int(incan), f"can-build {site}": True,
                                 "sites": {(site, (34, 50))}, "paths": {(34, 50): 14},
                                 "explored": {(34, 50): 15}, "objects": [
                                     obj((20, 50), "town-center", cmd=10), obj((21, 50), "villager-class", cmd=3),
                                     *(obj((38 + i, 50), 2086, base=2086, player=0, cmd=1) for i in range(4))]})
                ai.step(280)
                self.assertFalse(ai.duc.sites)
                ai.facts["explored"][(38, 50)] = 15
                if incan:
                    ai.facts["objects"].append(obj((34, 54), 903, cmd=2, base=101))
                    ai.step(300)
                    self.assertFalse(ai.duc.sites)
                    ai.facts["objects"][-1][81] = 82
                self.assertIn("RI:P1:FOODPOST", ai.step(320))
                self.assertEqual(ai.duc.sites, [(site, (34, 50), (34, 50))])


class Handicap(unittest.TestCase):
    def test_single_player_opt_in_limits_cooldown_and_immediate_stop(self):
        ai = player()
        ai.facts.update({"player-human 1": True, "cheats-enabled": True, "food-amount": 400,
                         "wood-amount": 401, "gold-amount": 250, "stone-amount": 176})

        def grants(second, *commands):
            ai.facts.update({f"taunt-detected 1 {n}": True for n in commands})
            return [order for order in ai.step(second) if order.startswith("cc-add-resource")]

        self.assertFalse(grants(0))
        self.assertEqual(grants(1, 241), ["cc-add-resource food 100", "cc-add-resource gold 50"])
        self.assertNotIn("taunt-detected 1 241", ai.facts)
        self.assertFalse(grants(2, 242))
        self.assertFalse(grants(3, 241))
        ai.facts.update({"food-amount": 900, "wood-amount": 400, "gold-amount": 650, "stone-amount": 175})
        self.assertEqual(grants(31), ["cc-add-resource wood 100", "cc-add-resource stone 25"])
        self.assertFalse(grants(61, 242))
        self.assertFalse(grants(91))
        self.assertFalse(grants(92, 241, 242))
        self.assertFalse(grants(93))

    def test_no_automatic_or_unauthorized_resource_grants(self):
        for multiplayer, sender, human, cheats in (
                (True, 1, True, True), (False, 2, True, True),
                (False, 1, False, True), (False, 1, True, False)):
            ai = Snapshot(script=extension(True, multiplayer))
            ai.facts.update({"player-human 1": human, "cheats-enabled": cheats,
                             f"taunt-detected {sender} 241": True})
            events = ai.step()
            if not cheats:
                self.assertIn('chat-to-player 1 "RI:cheats-disabled"', events)
                ai.facts["cheats-enabled"] = True
            events += ai.step(40)
            self.assertFalse(any(e.startswith("cc-add-resource") or e == "RI:MODE=1" for e in events))


class Relics(unittest.TestCase):
    def test_proactive_monastery_one_free_monk_and_delivery_during_an_alert(self):
        ai = player(True)
        relic = obj((42, 67), 285, 942, player=0, cmd=8)
        ai.facts.update({"current-age": 2, "gold-amount": 820, "enemies": {2},
                         "points": {"position-self": (23, 82)}, "can-build monastery": True,
                         "objects": [relic], "explored": {relic["point"]: 128},
                         "paths": {relic["point"]: 24, (25, 80): 25}})
        self.assertIn("build monastery", ai.step(1430))
        ai.facts.update({"building-type-count monastery": 1, "can-train monk": True})
        self.assertIn("train monk", ai.step(1510))
        monk = obj((25, 80), "monk", cmd=6)
        church = obj((25, 80), "monastery", cmd=2)
        ai.facts["objects"].extend([monk, church, obj((40, 65), "monk", cmd=6, action=604)])
        ai.facts["unit-type-count monk"] = 2
        self.assertIn("RI:P1:RELICPICK", ai.step(1570))
        self.assertEqual(ai.duc.orders, [("action-default", relic["point"], [monk])])
        self.assertEqual(ai.state["rim-courier"], id(monk))
        monk[23] = id(relic)
        ai.step(1579)
        self.assertFalse(ai.duc.orders)
        monk.update({"types": (286, 943), "point": (42, 67), "cmd": 8})
        ai.facts["objects"].remove(relic)
        ai.facts["town-under-attack"] = True
        self.assertIn("RI:P1:RELICRETURN", ai.step(1610))
        self.assertEqual(ai.duc.orders, [("action-default", church["point"], [monk])])
        monk.update({"types": ("monk",), "cmd": 6})
        ai.facts["resource-amount 7"] = 1
        self.assertIn("RI:COUNT=1", ai.step(1650))
        self.assertEqual(ai.state["rim-courier"], -1)
        self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_skips_unseen_guarded_and_unreachable_relics(self):
        for case in ("blind", "danger", "no-path"):
            ai = player()
            monk = obj((21, 50), "monk", cmd=6)
            near, far = (32, 50), (20, 79)
            ai.facts.update({"current-age": 2, "unit-type-count monk": 1, "building-type-count monastery": 1,
                             "enemies": {2}, "closest-enemy": 2, "paths": {near: 11, far: 29},
                             "explored": {near: 128, far: 15}, "objects": [monk, obj(near, 285, player=0, cmd=8),
                                                                         obj(far, 285, player=0, cmd=8)]})
            if case == "blind":
                del ai.facts["explored"][near]
            elif case == "danger":
                ai.facts["objects"].append(obj((34, 51), "cavalry-class", player=2))
            else:
                del ai.facts["paths"][near]
            ai.step(1450)
            self.assertFalse(ai.duc.orders)
            ai.step(1460)
            self.assertEqual(ai.duc.orders, [("action-default", far, [monk])])


class BlackForest(unittest.TestCase):
    def test_bent_exit_from_inca_replay_requires_the_diagonal_survey(self):
        ai = player(True)
        mid = (51, 54)
        ai.facts.update({"map-type 12": True, "unit-type-count villager": 18, "wood-amount": 150,
                         "points": {"position-self": (23, 82), "position-center": (84, 84)},
                         "paths": {mid: 39, (49, 56): 36, (53, 52): 43},
                         "explored": {p: 128 for p in [(49, 56), (53, 52), *((x, 54) for x in range(44, 59))]},
                         "objects": [obj((24, 82), "villager-class", cmd=3)],
                         "tiles": {(44, 54): {915}, (58, 54): {915}}, "sites": {(792, mid)}})
        orders = []
        for t in range(200, 390, 5):
            ai.step(t)
            orders.extend(ai.duc.sites)
        self.assertEqual(orders, [(792, mid, mid)])

    def test_trade_checks_every_ally_and_rechecks_after_gate_completion(self):
        for hazard in ("local-cart", "allied-cart", "market", "trade-lane", "clear"):
            with self.subTest(hazard=hazard):
                ai = player(role="flank")
                at = forest_gap(ai)
                ai.facts.update({"allies": {3, 4}, "enemies": {2}})
                if hazard in ("local-cart", "allied-cart"):
                    ai.facts["objects"].append(obj(at(31, 3), "trade-cart", player=1 if hazard == "local-cart" else 3))
                if hazard == "market":
                    ai.facts["objects"].append(obj(at(37), "market", player=4, cmd=2))
                if hazard in ("trade-lane", "clear"):
                    lane = 0 if hazard == "trade-lane" else 18
                    ai.facts["objects"].extend([obj(at(10, lane), "market", cmd=2),
                                                obj(at(65, lane), "market", player=3, cmd=2)])
                sites = []
                for t in (250, 256, 257, 258, 259):
                    ai.step(t)
                    self.assertEqual(ai.state["sn-focus-player-number"], 7)
                    sites.extend(ai.duc.sites)
                if hazard != "clear":
                    self.assertFalse(sites)
                    continue
                self.assertEqual(sites, [(796, at(31), at(31))])
                ai.facts["objects"].extend([obj(at(31), "gate-class", cmd=10),
                                            obj(at(31, -3), "trade-cart", player=3)])
                for t in (280, 281, 282):
                    ai.step(t)
                    self.assertFalse(ai.duc.sites)
                ai.facts["objects"].pop()
                for t in (290, 291, 292):
                    ai.step(t)
                self.assertEqual({s[1] for s in ai.duc.sites}, {at(31, -3), at(31, 3)})

    def test_siege_attacks_only_sighted_hostile_walls_with_a_screen(self):
        for case in ("wall", "inactive", "gate", "ally", "blind", "unreachable", "unguarded", "arabia", "attacked"):
            with self.subTest(case=case):
                ai = player()
                engines = [obj((58, 50), "battering-ram-line"), obj((59, 50), -235)]
                wall = obj((64, 50), "gate-class" if case == "gate" else "wall-class",
                           player=3 if case == "ally" else 2, cmd=10)
                wall["inactive"] = case == "inactive"
                screen = [obj((60, 50), "infantry-class") for _ in range(2 if case == "unguarded" else 4)]
                ai.state["sn-target-player-number"] = 3
                ai.facts.update({"map-type 12": case != "arabia", "current-age": 2, "closest-enemy": 2,
                                 "enemies": {2}, "allies": {3}, "soldier-count": 9,
                                 "explored": {} if case == "blind" else {(64, 50): 128},
                                 "paths": {} if case == "unreachable" else {(64, 50): 6},
                                 "town-under-attack": case == "attacked",
                                 "objects": [obj((51, 50), "gate-class", cmd=10), wall, *screen, *engines]})
                ai.step(1600)
                expected = [("action-default", (64, 50), engines[::-1])] if case in ("wall", "inactive", "gate") else []
                self.assertEqual(ai.duc.orders, expected)
                self.assertEqual(ai.state["sn-focus-player-number"], 7)
                self.assertEqual(ai.state["sn-target-player-number"], 3)

    def test_missing_siege_uses_an_available_line_then_stops(self):
        ai = player()
        ai.facts.update({"map-type 196": True, "current-age": 2, "enemies": {2}, "soldier-count": 10,
                         "objects": [obj((64, 50), "wall-class", player=2, cmd=10)],
                         "explored": {(64, 50): 128}, "can-build siege-workshop": True})
        self.assertIn("build siege-workshop", ai.step(1200))
        ai.facts.update({"building-type-count siege-workshop": 1, "can-train armored-elephant-line": True})
        self.assertNotIn("train armored-elephant-line", ai.step(1209))
        self.assertIn("train armored-elephant-line", ai.step(1232))
        ai.facts["unit-type-count-total armored-elephant-line"] = 1
        self.assertNotIn("train armored-elephant-line", ai.step(1265))

    def test_bypass_a_stray_fence_and_fire_across_an_impassable_gap(self):
        ai = player()
        gun = obj((54, 50), -235, reach=12)
        ai.facts.update({"map-type 12": True, "current-age": 3, "enemies": {2}, "soldier-count": 10,
                         "objects": [obj((27, 50), "wall-class", player=2, cmd=10),
                                     obj((64, 50), "gate-class", player=2, cmd=10),
                                     obj((55, 50), "battering-ram-line"), gun,
                                     *(obj((53, 50), "infantry-class") for _ in range(3))],
                         "explored": {(27, 50): 15, (64, 50): 15}})
        ai.step(1800)
        self.assertFalse(ai.duc.orders)
        ai.step(1808)
        self.assertEqual(ai.duc.orders, [("action-default", (64, 50), [gun])])
