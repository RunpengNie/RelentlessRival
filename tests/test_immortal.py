"""Run the extension rules, not Immortal's compiled C++ state machine."""

from functools import cache
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import unittest
from zipfile import ZipFile

from check_matrix import check_commands, inputs
from duc import forest_gap, obj
from test_ai import Snapshot, active_lines, compile_rules, parse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from RelentlessImmortal import build, civs, orders


@cache
def package():
    return {p.name: data.decode("ascii").replace("\r\n", "\n")
            for p, data in build.package(build.ORIGINAL.read_bytes()).items()}


@cache
def extension(inca=False, multiplayer=False, *, civ=None):
    if build.ORIGINAL.is_file():
        files = package()
        host = files[f"{build.NAME}.per"]
        aliases = host[host.index("(defconst rim-neighbors"):host.index("; Rule #0")]
        modules = [files[name + ".per"] for name in build.MODULES]
    else:
        # No third-party script in a clean checkout. Supply only the host
        # alias used by the extension and still exercise every new rule.
        defaults = dict.fromkeys(civs.REPLACEMENTS, 0) | {"mill": 68}
        defaults.update({name: 0 for _, name in civs.TECH_RULES.values()})
        aliases = build.aliases(defaults)
        modules = [(build.FOREST if name == "forest" else build.HERE / f"{name}.per")
                   .read_text("ascii").replace('"RR:', '"RI:') for name in build.MODULES]
    if inca:
        civ = "INCAN"
    flags = {f"{civ}-CIV"} if civ else set()
    if multiplayer:
        flags.add("UP-MULTIPLAYER-GAME")
    return compile_rules(parse("\n".join([aliases, *modules]), flags))


def player(inca=False, role="solo", *, civ=None):
    ai = Snapshot(role, script=extension(inca, civ=civ))
    ai.state.update({"sn-focus-player-number": 7, "sn-maximum-town-size": 12, "vec22_x": 1300, "vec22_y": 2900,
                     "vec26_x": 20, "vec26_y": 50})
    ai.facts.update({"civ-selected incan": inca, "points": {"position-self": (20, 50)}})
    return ai


@cache
def _host():
    header, *parts = build.RULE.split(package()[f"{build.NAME}.per"])
    header = header[:header.index("(defconst rim-neighbors")]
    constants = {name: int(value) for name, value in re.findall(r"\(defconst (\S+) (-?\d+)\)", header)}
    return constants, parts[1::2]


@cache
def host_rules(civ=None):
    constants, rules = _host()
    flags = {f"{civ}-CIV"} if civ else set()
    loaded = ["\n".join(active_lines(t, flags)) + "\n" if "#load-if-" in t else t for t in rules]
    return constants | extension(civ=civ)[0], loaded


def fragment(*numbers, civ=None):
    """Follow jumps inside the chosen fragment; expose calls outside it as orders."""
    constants, rules = host_rules(civ)
    selected = compile_rules(parse("\n".join(rules[n] for n in numbers)))[1]
    ai = Snapshot(script=(constants, selected))
    if civ in civs.PROFILES:
        ai.facts[f"civ-selected {civs.PROFILES[civ].number}"] = True
    ai.jump_targets = {number: index for index, number in enumerate(numbers)}
    ai.goals.update({constants["vec41"]: "vec41_F", constants["vec41"] + 2: "vec41_S"})
    return ai


class Rulebook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        book = (build.HERE.parent / "docs" / "RI-rulebook.md").read_text("utf-8")
        cls.versions = set(re.findall(r"(?m)^\| (\d+\.\d+\.\d+) \|", book.split('<a id="scope">')[0]))
        history, retired = book.split('<a id="history">', 1)[1].split('<a id="retired">', 1)
        cls.entries = [line[2:-2].split(" | ") for line in history.splitlines()
                       if re.match(r"^\| `(?:K|DEV)?#\d+`", line)]
        cls.retired = [line[2:-2].split(" | ") for line in retired.splitlines() if line.startswith("| `#")]

    def test_rulebook_records_versions_and_reasons(self):
        self.assertIn(build.VERSION, self.versions)
        self.assertTrue(self.entries and self.retired)
        self.assertEqual(len(self.entries), len({row[0] for row in self.entries}))
        for key, title, notes in self.entries:
            self.assertTrue(title, key)
            for note in notes.split("<br>"):
                version, _, detail = note.partition(" ")
                self.assertIn(version, self.versions, key)
                self.assertRegex(detail, r".+\N{FULLWIDTH COLON}.*\w", key)
        for key, title, purpose, version, reason in self.retired:
            self.assertIn(version, self.versions, key)
            self.assertTrue(title and purpose and any(c.isalnum() for c in reason), key)

    @unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
    def test_rulebook_covers_rule_addresses(self):
        def normalized(rules):
            return [" ".join(" ".join(active_lines(rule, ())).split()) for rule in rules]

        original = normalized(build.RULE.split(build.ORIGINAL.read_text("ascii"))[2::2])
        ordinary = normalized(host_rules()[1])
        khitans = normalized(host_rules("KHITANS")[1])
        changed = {i for i, rule in enumerate(ordinary) if rule != original[i]}
        changed.update(range(len(ordinary), len(ordinary) + len(extension()[1])))
        variants = {i for i, rule in enumerate(khitans) if rule != ordinary[i]}
        documented = {"": set(), "K": set(), "DEV": set()}
        for key, *_ in self.entries:
            branch, address = key.strip("`").split("#")
            documented[branch].add(int(address))
        self.assertSetEqual(changed, documented[""] | documented["DEV"])
        self.assertSetEqual(variants, documented["K"])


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
        with self.assertRaisesRegex(ValueError, "RI mod 1.3"):
            build.recall_control(b"not the released archive")

    @unittest.skipUnless(build.RELEASE_13.is_file(), "local RI 1.3 archive required")
    def test_recall_control_keeps_release_and_cooldowns_without_issuing_the_order(self):
        data = build.RELEASE_13.read_bytes()
        with ZipFile(BytesIO(data)) as base, ZipFile(BytesIO(build.recall_control(data))) as control:
            self.assertEqual(control.namelist(), base.namelist())
            entry = f"resources/_common/ai/{build.NAME}.per"
            for name in base.namelist():
                if name != entry:
                    self.assertEqual(control.read(name), base.read(name), name)
            original, changed = base.read(entry), control.read(entry)
            order, = [line for line in original.splitlines(keepends=True) if b"(up-target-point rim-danger-x " in line]
            self.assertEqual(changed, original.replace(order, b"", 1))

        header, *parts = build.RULE.split(changed.decode("ascii").replace("\r\n", "\n"))
        rules = dict(zip(parts[::2], parts[1::2]))
        ai = Snapshot(script=compile_rules(parse(header + rules["9133"], {"UP-MULTIPLAYER-GAME"})))
        ai.facts.update({"soldier-count": 4, "objects": [
            obj((90, 40), 947, action=610), obj((70, 45), 906),
            obj((22, 30), 900), obj((70, 40), 906, action=600),
        ]})
        ai.duc.store("rim-danger-x", (20, 30))
        ai.timers["rim-defend-timer"] = 124
        for now in (100, 111, 112, 124):
            ai.state["timeSec"] = now
            events = [e for e in ai.step(now) if e.startswith("RI:")]
            expected = ["RI:P1:RECALL", f"RI:SEC={now}", "RI:GROUP=2", "RI:X=20", "RI:Y=30"]
            self.assertEqual(events, expected if now in (100, 112) else [])
            self.assertFalse(ai.duc.orders)

    @unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
    def test_only_repacked_paths_change_jumps_and_no_addresses_shift(self):
        old = build.ORIGINAL.read_text("ascii")
        before = build.RULE.split(old)[2::2]
        after = host_rules()[1]
        pastures = host_rules("KHITANS")[1]
        self.assertEqual(len(after), 9736)
        self.assertEqual(len(before), len(after))
        self.assertLessEqual(len(after) + len(extension(True)[1]), 10000)
        redirects = {0: 32, 31: 210, 32: "_fcn_script_body_", 209: "_fcn_script_body_",
                     4861: 4953, 4910: 4953, 6046: 6096, 9139: 9736, 9735: build.RAID_ENTRY}
        field = build.embedded_rules(build.RAID)
        for i, (a, b) in enumerate(zip(before, after)):
            expected = [] if 31 <= i <= 260 or 4861 <= i < 4953 or 9133 <= i <= 9139 else build.JUMPS.findall(a)
            if build.RAID_ENTRY <= i < build.RAID_ENTRY + len(field):
                expected = build.JUMPS.findall(field[i - build.RAID_ENTRY])
                self.assertNotRegex(b, r"up-jump-direct (?!c: 9133\))")
            if i in redirects:
                expected = [f"(up-jump-direct c: {redirects[i]})"]
            if i in (2397, 2403, 2406, 2408, 2615, 2619):
                expected = ["(up-jump-direct g: ___ra2___)"]
            if i == 2405:
                expected = []
            if i in (202, 9138):
                expected = ["(up-jump-rule -4)"]
            self.assertEqual(build.JUMPS.findall(b), expected, i)
            self.assertEqual(a.count("(defrule"), b.count("(defrule"), i)
            if pastures[i] != b:
                self.assertEqual(build.JUMPS.findall(pastures[i]), expected, i)
                self.assertEqual(pastures[i].count("(defrule"), 1, i)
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
    def test_repacked_weights_match_every_civilization_and_age_including_unknown(self):
        values, new = host_rules()
        old = build.RULE.split(build.ORIGINAL.read_text("ascii"))[2::2]

        def table(rules, first, stop):
            section = "".join(rules[first:stop]) + "(defrule (true) => (do-nothing))"
            ai = Snapshot(script=(values, compile_rules(parse(section))[1]))
            ai.jump_targets = {n: n - first for n in range(first, stop + 1)}
            return ai

        for first, stop, array in ((30, 261, "array23"), (4861, 4999, "array7")):
            legacy = set(re.findall(r"players-civ target ([\w-]+)", "".join(old[first:stop])))
            self.assertEqual(len(legacy), 45)
            cases = [(name, name) for name in sorted(legacy) + ["unknown"]]
            cases.extend((p.weights, str(p.number)) for p in civs.PROFILES.values())
            original, packed = table(old, first, stop), table(new, first, stop)
            for stage in range(6):
                for reference, target in cases:
                    rows = []
                    for ai, civ in ((original, reference), (packed, target)):
                        ai.facts = {f"players-civ target {civ}": True}
                        ai.state.update({"349": stage, **{f"{array}_{n}": n - 8 for n in range(16)}})
                        events = ai.step()
                        self.assertNotIn("attack-now", events)
                        self.assertNotIn("up-jump-direct c: 9133", events)
                        rows.append([ai.state[f"{array}_{n}"] for n in range(16)])
                    self.assertEqual(*rows, (array, stage, target))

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
        if build.ORIGINAL.is_file():
            files = package()
            source = re.sub(r'\(load "RelentlessImmortal/(\w+)"\)', lambda m: files[m[1] + ".per"],
                            files[build.NAME + ".per"])
            used = set(re.findall(r"\brim-[\w-]+", source))
            for civ in (None, "INCAN", "KHITANS"):
                for multi in (False, True):
                    flags = {f"{civ}-CIV"} if civ else set()
                    if multi:
                        flags.add("UP-MULTIPLAYER-GAME")
                    with self.subTest(civ=civ, multiplayer=multi):
                        symbols, rules = compile_rules(parse(source, flags))
                        self.assertFalse(used - symbols.keys())
                        self.assertLessEqual(len(rules), 10000)
                        self.assertEqual(any(a[0] == "cc-add-resource" for _, acts in rules for a in acts), not multi)
                        check_commands(build.RESOURCES / "commands.js", [(symbols, rules)])
            return
        chat = compile_rules(parse("".join(orders.command_rules())))
        guard = compile_rules(parse("".join(build.guard_rules())))
        raid = compile_rules(parse(build.RAID.read_text("ascii")))
        check_commands(build.RESOURCES / "commands.js", [extension(True), extension(False), chat, guard, raid])


@unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
class Civilizations(unittest.TestCase):
    def test_openings_cover_all_four_roles_without_replacing_a_selected_plan(self):
        values, _ = _host()
        old = build.RULE.split(build.ORIGINAL.read_text("ascii"))[2::2]
        original = Snapshot(script=(values, compile_rules(parse("".join(old[4211:4264])))[1]))
        original.jump_targets = {n: n - 4211 for n in range(4211, 4264)}
        legacy = {values[name] for name in re.findall(r"players-civ target (\w+)", "".join(old[31:261]))}

        def openings(ai, number):
            result = []
            for walls, pocket in ((0, 0), (0, 512), (32768, 0), (32768, 512)):
                ai.state.update({"54": number, "155": -1, "161": -1, "337": 2})
                ai.facts.update({"up-compare-flag boolvar46": walls, "up-compare-flag boolvar72": pocket})
                ai.step()
                result.append(ai.state["161"])
            ai.state.update({"155": -1, "161": 21})
            ai.step()
            self.assertEqual(ai.state["161"], 21)
            return tuple(result)

        self.assertEqual(len(legacy), 45)
        ordinary = fragment(*range(4211, 4264))
        for number in legacy | {999}:
            self.assertEqual(openings(ordinary, number), openings(original, number), number)
        for name, profile in civs.PROFILES.items():
            ai = fragment(*range(4211, 4264), civ=name)
            self.assertEqual(openings(ai, profile.number), profile.openings, name)
            self.assertNotIn(0, profile.openings)

    @unittest.skipUnless(all((build.RESOURCES / f).is_file() for f in ("data.json", "commands.js")),
                         "local AoE2TechTree and AIRef required")
    def test_each_new_army_and_research_path_exists_in_the_installed_tech_tree(self):
        tree, reference = build.RESOURCES / "data.json", build.RESOURCES / "commands.js"
        roster, _ = inputs(tree, reference)
        raw = reference.read_text("utf8")
        upgrades = json.loads(tree.read_text("utf8"))["data"]["unit_upgrades"]
        values, host = _host()
        legacy = {values[key] for key in re.findall(r"players-civ target ([a-z]+)", "".join(host[210:261]))}
        new = {name.upper(): (int(number), data) for (name, number), data in roster.items()
               if int(number) not in legacy}
        self.assertEqual(new.keys(), civs.PROFILES.keys())
        for name, (number, data) in new.items():
            with self.subTest(civ=name):
                self.assertIn(f'name: "{name}-CIV"', raw)
                self.assertEqual(number, civs.PROFILES[name].number)
                units, buildings = data["Unit"], data["Building"]
                ai = fragment(*range(7206, 7226), civ=name)
                ai.state.update({"75": 200, "77": 3})
                mounted = ai.value("rim-cavalry-archer")
                ai.facts[f"unit-available {mounted}"] = mounted in units
                ai.step()
                for slot in (0, 2, 3, 4, 11, 12, 13):
                    self.assertIn(ai.state[f"array9_{slot}"], units)
                self.assertIn(ai.value("rim-trebuchet"), units)
                self.assertIn(ai.value("rim-treb-site"), buildings)
                for site in ("mill", "lumber-camp", "mining-camp"):
                    self.assertIn(ai.value("rim-" + site), buildings)
                if 101 in buildings:
                    self.assertIn(ai.state["array9_8"], units)
                else:
                    self.assertIn(ai.state["array9_1"], units)
                    self.assertTrue(set(civs.PROFILES[name].openings).isdisjoint({1, 2, 3, 4, 15}))
                ai.facts["building-type-count castle"] = 1
                slot = f"array9_{civs.PROFILES[name].slot}"
                self.assertNotEqual(ai.state[slot], "my-unique-unit")
                ai.facts["up-train-site-ready c: my-unique-unit"] = True
                ai.step()
                self.assertEqual(ai.state[slot], "my-unique-unit")
                self.assertIn(ai.value("rim-elite-tech"),
                              {upgrades[str(n)]["ID"] for n in units if str(n) in upgrades})
                for tech in ("rim-castle-tech", "rim-imperial-tech"):
                    self.assertIn(ai.value(tech), data["Tech"])

    def test_age_and_production_availability_control_the_preferred_ranged_unit(self):
        for name, unit in (("SAXONS", 2700), ("DANES", 2700), ("VARANGIANS", 2700),
                           ("MAPUCHE", 2569), ("KHITANS", 39), ("JURCHENS", 39), ("WEI", 1952)):
            ai = fragment(*range(7206, 7227), civ=name)
            for age, unlocked in ((100, True), (200, False), (200, True)):
                ai.state.update({"75": age, "77": 3})
                ai.facts[f"unit-available {unit}"] = unlocked
                ai.step()
                self.assertEqual(ai.state["array9_3"], unit if age >= 200 and unlocked else 4, name)

    def test_enemy_composition_is_not_reinterpreted_as_the_observers_unit_lines(self):
        for name in ("WEI", "MAPUCHE", "KHITANS", None):
            ai = fragment(*range(15, 29), civ=name)
            ai.state["sn-target-player"] = 2
            for unit, count in ((-287, 3), (-211, 4), (-301, 5), (-315, 3), (-302, 2),
                                (-206, 2), (1942, 1), (-311, 2), (-209, 1), (-210, 2)):
                ai.facts[f"players-unit-type-count target {unit}"] = count
            ai.step()
            self.assertEqual(ai.state["var388"], 25, name)
            self.assertEqual([ai.state[f"array3_{i}"] for i in (0, 1, 3, 8, 11)], [3, 5, 7, 9, 3], name)

    def test_replacements_count_once_and_no_stable_means_no_stable_demand(self):
        for name, line, slot in (("SHU", -211, 8), ("SHU", 1962, 12), ("SHU", 1980, 12), ("WEI", 1952, 3),
                                 ("JURCHENS", -241, 8), ("KHITANS", -206, 11),
                                 ("TUPI", -301, 1), ("MAPUCHE", -302, 3), ("DANES", -315, 3)):
            ai = fragment(*range(7226, 7231), 7263, civ=name)
            ai.facts[f"unit-type-count-total {line}"] = 7
            ai.state.update({f"array10_{i}": 60 for i in range(6, 10)})
            ai.step()
            self.assertEqual(ai.state[f"array11_{slot}"], 7, name)
            self.assertEqual(sum(ai.state.get(f"array11_{i}", 0) for i in range(16)), 7, name)
            limit = 0 if name in ("TUPI", "MAPUCHE") else 60
            self.assertEqual([ai.state[f"array10_{i}"] for i in range(6, 10)], [limit] * 4)

    def test_research_still_goes_through_the_host_score_and_permission_checks(self):
        for name, rule, tech in (("WEI", 6858, 1033), ("WU", 6867, 1074), ("JURCHENS", 6861, 715),
                                 ("KHITANS", 6937, 980), ("MAPUCHE", 6854, 1378), ("DANES", 6854, 1451),
                                 ("MUISCA", 7090, 1365), ("SAXONS", 7156, 1464),
                                 ("KHITANS", 6953, 1014), ("KHITANS", 6954, 1013), ("KHITANS", 6955, 1012)):
            ai = fragment(rule, 553, 554, 555, 561, civ=name)
            ai.state.update({"varTmp2366": 54, "varTmp2628": 48, "var44": 20 if rule == 6867 else 0,
                             "var46": 25, "var38": 80, "var39": 80, "var41": 120, "varTmp2549": 60,
                             "71": 98, "75": 300, "150": 95, "81": 700, "21": 18, "10": 24,
                             "vec48_F": 500, "vec48_W": 450})
            ai.facts.update({"current-age-time": 400, "unit-type-count-total steppe-lancer-line": 12,
                             f"unit-type-count-total {ai.value('rim-core-line')}": 21})
            for available, affordable in ((False, True), (True, False), (True, True)):
                ai.facts.update({"up-research-status g: var47": int(available), f"can-research {tech}": affordable})
                self.assertEqual("up-research 0 g: var47" in ai.step(), available and affordable, (name, rule))
                self.assertEqual(ai.state["var47"], tech)

    def test_traction_trebuchets_need_a_workshop_and_share_the_siege_quota(self):
        for name in ("SHU", "WEI", "WU"):
            ai = fragment(7575, 7576, 7577, civ=name)
            ai.jump_targets[7578] = len(ai.rules)
            ai.state.update({"75": 300, "368": 2})
            ai.facts.update({"building-type-count castle": 1, "up-train-site-ready c: 1942": True,
                             "can-train 1942": True})
            self.assertFalse(ai.step())
            ai.facts["building-type-count 49"] = 1
            self.assertEqual(ai.step(), ["train 1942"])
            ai.facts["unit-type-count-total 1942"] = 2
            self.assertFalse(ai.step())

    def test_pasture_uses_real_plots_for_research_but_two_food_jobs_per_plot(self):
        ai = fragment(6207, 6833, 6834, civ="KHITANS")
        ai.jump_targets[6836] = len(ai.rules)
        ai.state.update({"71": 40, "vec410_F": 8, "var1921": 6})
        ai.facts.update({"building-type-count-total 1897": 1, "building-type-count-total 1893": 1,
                         "building-type-count-total 1889": 0, "unit-type-count-total class-farm": 12})
        self.assertIn("up-jump-direct c: _fcn_buildFarmIf", ai.step())
        self.assertEqual((ai.state["392"], ai.state["393"]), (4, 4))
        ai.facts["building-type-count-total 1897"] = 2
        self.assertNotIn("up-jump-direct c: _fcn_buildFarmIf", ai.step())
        tech = fragment(6950, civ="KHITANS")
        tech.state.update({"71": 44, "75": 200})
        tech.facts.update({"up-compare-flag boolvar110": 32768, "building-type-count-total 1893": 2})
        for land in (5, 6):
            tech.facts["building-type-count-total 1897"] = land
            self.assertEqual("up-jump-direct c: _fcn_getTech" in tech.step(), land == 6)

    def test_pasture_orders_share_a_cooldown_and_do_not_build_over_idle_or_pending_plots(self):
        ai = fragment(839, 841, 842, civ="KHITANS")
        ai.jump_targets[844] = len(ai.rules)
        ai.state.update({"timeSec": 100, "rim-pasture-after": 0, "vec44_W": 250, "130": 160})
        ai.facts["evaluate-both-operands"] = True
        for key in ("fe-idle-pasture-count", "up-pending-objects c: 1897", "up-pending-objects c: 1889"):
            ai.facts[key] = 1
            self.assertFalse(ai.step(), key)
            ai.facts[key] = 0
        self.assertIn("up-add-object-cost c: 1889 c: 1", ai.step())
        site = fragment(893, civ="KHITANS")
        site.duc.store("vec2Tmp242", (25, 53))
        site.state.update({"var1657": 0, "timeSec": 100})
        site.step()
        self.assertEqual(site.duc.sites, [(1889, (25, 53), (25, 53))])
        ai.state["rim-pasture-after"] = site.state["rim-pasture-after"]
        self.assertFalse(ai.step())
        ai.state["timeSec"] = 105
        self.assertIn("up-jump-direct c: _fcn_placeFarm", ai.step())

    def test_pasture_dispatch_can_fill_a_second_job_and_never_targets_animals_or_full_plots(self):
        ai = fragment(*range(9012, 9018), civ="KHITANS")
        ai.jump_targets[9024] = len(ai.rules)
        ai.state.update({"timeMilli": 20000, "msecPerLoop": 20, "71": 40, "loopCounter": 3,
                         "sn-focus-player-number": 1, "rim-bird-a": -1, "rim-bird-b": -1})
        wet, land, animal = [obj((30, 50), 949, n, cmd=2, base=n) for n in (1893, 1897, 1899)]
        wet[32], land[32] = 1, 2
        worker, busy, distant = [obj(p, 904, cmd=3) for p in ((33, 53), (31, 50), (1, 1))]
        worker[73] = busy[73] = distant[73] = 1
        busy[7] = 949
        ai.facts.update({"unit-type-count-total villager-food": 8, "building-type-count 1897": 1,
                         "building-type-count 1893": 1, "unit-type-count 1891": 1, "unit-type-count 1892": 2,
                         "fe-idle-pasture-count": 0, "objects": [animal, land, wet, worker, busy, distant],
                         "evaluate-both-operands": True})
        ai.step()
        self.assertEqual(ai.duc.lists["search-remote"], [wet])
        self.assertEqual(ai.duc.lists["search-local"], [worker])
        wet[32] = 2
        ai.step()
        self.assertFalse(ai.duc.lists["search-remote"])

    def test_pasture_reseed_requires_a_depleted_plot_and_a_nearby_free_herder(self):
        ai = fragment(9265, 9266, 9267, 9268, civ="KHITANS")
        ai.jump_targets[9269] = len(ai.rules)
        ai.state.update({"timeSec": 990, "loopCounter": 7, "rim-pasture-after": 0, "sn-focus-player-number": 1})
        plot, worker = obj((41, 55), 1894, cmd=2), obj((41, 54), 1892, cmd=3)
        plot[19] = 5
        ai.facts.update({"objects": [worker], "can-build 1889": True})
        ai.step()
        self.assertFalse(ai.duc.sites)
        ai.facts["objects"].append(plot)
        worker[32] = 1
        ai.step()
        self.assertFalse(ai.duc.sites)
        worker[32] = 0
        ai.step()
        self.assertEqual(ai.duc.sites, [(1889, (41, 55), (41, 55))])


@unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
class Chat(unittest.TestCase):
    def player(self, civ=None):
        ai = fragment(0, *range(orders.ENTRY, orders.TABLE), 3573, 4077, 4175, civ=civ)
        ai.duc.store("vec21", (0, 0))
        ai.state.update({"loopCounter": 0, "timeSec": 0, "339": 2, "161": 7, "boolvar79": 0,
                         "boolvar503": 0, "sn-focus-player-number": 7, "rim-courier": -1})
        ai.facts.update({"humans": {2, 3, 4}, "enemies": {2, 6}, "allies": {3, 4, 5}, "taunts": set(),
                         "points": {"position-self": (20, 20), "position-focus-player": (50, 50)}})
        ai.step()
        ai.state["loopCounter"] = 1
        ai.duc.store("vec26", (30, 30))
        return ai

    def say(self, ai, number, sender=3, now=100):
        ai.facts["taunts"].add((sender, number))
        ai.state["timeSec"] = now
        events = ai.step(now)
        self.assertEqual(ai.state["sn-focus-player-number"], 7)
        return events

    def test_production_requests_use_the_local_equivalent_only_when_trainable(self):
        for name, command, line in (("WEI", 87, -211), ("WEI", 85, 1952), ("SHU", 89, 1962),
                                    ("KHITANS", 87, -241), ("JURCHENS", 19, -206),
                                    ("MAPUCHE", 85, -302), ("SAXONS", 85, -315), ("TUPI", 92, -301)):
            ai = self.player(name)
            self.assertFalse(any(e.startswith("train ") for e in self.say(ai, command)))
            ai.facts[f"can-train {line}"] = True
            self.assertIn(f"train {line}", ai.step(108), name)

    def test_entire_panel_acknowledges_once_and_public_taunts_do_not_grant_control(self):
        ai = self.player()
        for n in range(1, 104):  # 104/105 have a dedicated priority path through the GG decision.
            with self.subTest(number=n):
                self.assertIn(f"RI:COMMAND={n}", self.say(ai, n, now=90 * n))
                self.assertFalse(ai.facts["taunts"])
                self.assertFalse(any(e.startswith("RI:COMMAND=") for e in ai.step(90 * n + 1)))
        ai = self.player()
        ai.facts["taunts"] = {(p, n) for p in (2, 5) for n in (3, 31, 45, 58, 69, 87)}
        self.assertFalse(ai.step(99))
        self.assertIn('chat-to-player focus-player "RI:P1 Ha!"', self.say(ai, 11, sender=2))
        self.assertIn("RI:FROM=2", self.say(ai, 12, sender=2))
        self.assertEqual(ai.state["rim-move"], 0)
        self.assertEqual(ai.state["rim-force"], 0)
        self.assertEqual(ai.state["rim-donor"], 0)

    def test_requests_bind_to_the_sender_and_respect_market_tax_and_cancellation(self):
        ai = self.player()
        ai.facts.update({"food-amount": 130, "wood-amount": 129, "gold-amount": 500, "stone-amount": 130})
        self.assertTrue(any("need-market" in e for e in self.say(ai, 3)))
        ai.facts["building-type-count market"] = 1
        self.assertFalse(any(e.startswith("tribute ") for e in self.say(ai, 4)))
        ai.facts["wood-amount"] = 130
        for n, name in enumerate(("food", "wood", "gold", "stone"), 3):
            self.assertIn(f"tribute 3 {name} 100", self.say(ai, n))
        self.assertEqual([e for e in self.say(ai, 38) if e.startswith("tribute ")], ["tribute 3 gold 150"])
        self.assertIn("tribute 3 gold 375", self.say(ai, 58))
        self.assertNotIn("tribute 3 gold 375", ai.step(129))
        self.assertIn("tribute 4 food 100", self.say(ai, 3, sender=4, now=130))
        self.assertIn("tribute 3 gold 375", ai.step(131))
        self.say(ai, 59, now=161)
        self.assertFalse(any(e.startswith("tribute ") for e in ai.step(200)))
        self.say(ai, 58, now=201)
        ai.facts["resigned"] = {3}
        self.assertFalse(any(e.startswith("tribute ") for e in ai.step(240)))
        self.assertEqual(ai.state["rim-donor"], 0)

    def test_simultaneous_tributes_do_not_acknowledge_another_human_or_pay_an_opponent(self):
        ai = self.player()
        ai.facts.update({"taunts": {(2, 3), (3, 3), (4, 3)}, "food-amount": 400,
                         "building-type-count market": 1})
        for t, expected in ((100, "tribute 3 food 100"), (101, "tribute 4 food 100")):
            self.assertEqual([e for e in ai.step(t) if e.startswith("tribute ")], [expected])
        self.assertEqual(ai.facts["taunts"], {(2, 3)})
        self.assertFalse(any(e.startswith("tribute ") for e in ai.step(102)))

    def test_information_replies_and_army_flare_use_live_facts(self):
        ai = self.player()
        ai.facts.update({"current-age": 2, "stone-amount": 219, "objects": [obj((34, 34), 906)]})
        self.assertIn('chat-to-player focus-player "RI:age=2"', self.say(ai, 42))
        self.assertIn('chat-to-player focus-player "RI:target=P2"', self.say(ai, 43))
        self.assertIn('chat-to-player focus-player "RI:stone=219"', self.say(ai, 44))
        self.assertIn("up-send-flare rim-army-x", self.say(ai, 46))
        self.assertEqual(ai.duc.point("rim-army-x"), (34, 34))

    def test_wait_retreat_and_attack_control_the_host_bit_and_only_living_enemies(self):
        ai = self.player()
        ai.state["boolvar503"] = 8388608
        ai.facts["objects"] = [obj((51, 54), 906)]
        self.say(ai, 36)
        self.assertEqual(ai.duc.orders[0][:2], (1, (20, 20)))
        ai.step(400)
        self.assertFalse(ai.state["boolvar79"] & 65536)
        ai.state["boolvar503"] = 0
        self.assertIn("attack-now", self.say(ai, 31, now=401))
        self.assertTrue(ai.state["boolvar79"] & 65536)
        self.assertIn("attack-now", self.say(ai, 66, now=402))
        ai.state["339"] = 2
        self.assertNotIn("attack-now", self.say(ai, 63, now=403))
        self.assertEqual(ai.state["339"], 6)
        ai.facts["resigned"] = {6}
        self.assertNotIn("attack-now", self.say(ai, 66, now=404))
        self.assertEqual(ai.state["rim-enemy"], 0)
        self.assertFalse(ai.state["boolvar79"] & 65536)
        self.say(ai, 45, now=405)
        self.assertEqual(ai.duc.orders[0][:2], (1, (20, 20)))
        ai.step(436)
        self.assertEqual(ai.state["rim-hold"], 0)

    def test_help_follow_and_attack_move_distinguish_ally_base_army_and_flare(self):
        ai = self.player()
        army = obj((21, 20), 906)
        tc = obj((50, 40), 109, player=3, cmd=10)
        ally = obj((70, 60), 912, player=3)
        ai.facts["objects"] = [army, tc, ally, obj((30, 20), 904, cmd=3)]
        self.say(ai, 48)
        self.assertEqual(ai.duc.orders, [(19, tc["point"], [army])])
        self.say(ai, 51, now=101)
        self.assertEqual(ai.duc.orders, [(19, ally["point"], [army])])
        self.say(ai, 47, now=102)
        ai.facts["flares"] = {4: (55, 55)}
        ai.step(103)
        self.assertFalse(ai.duc.orders)
        ai.facts["flares"][3] = (82, 76)
        ai.step(104)
        self.assertEqual(ai.duc.orders, [(19, (82, 76), [army])])
        ai.facts["resigned"] = {3}
        ai.step(120)
        self.assertFalse(ai.duc.orders)

    def test_flares_expire_and_walls_require_two_different_points_from_one_ally(self):
        ai = self.player()
        a, b = (51, 42), (54, 42)
        ai.facts.update({"explored": {a: 15, b: 15}, "sites": {(72, a), (72, b), (84, b)}})
        self.say(ai, 54)
        ai.facts["flares"] = {3: a, 4: b}
        ai.step(101)
        ai.step(102)
        self.assertFalse(ai.duc.sites)
        ai.facts["flares"][3] = b
        ai.step(103)
        self.assertEqual(ai.duc.sites, [(72, a, b)])
        ai.step(104)
        self.assertFalse(ai.duc.sites)
        self.say(ai, 52, now=105)
        self.assertFalse(ai.duc.sites)
        ai.facts["flares"].clear()
        ai.step(106)
        ai.facts["flares"][3] = b
        self.assertTrue(any("expired-52" in e for e in ai.step(151)))
        self.assertFalse(ai.duc.sites)

    def test_marked_deletion_checks_ownership_and_last_tc_and_tree_cut_needs_onager(self):
        tile = (50, 50)
        for candidate, n, outcome in ((obj(tile, 84, player=3, base=84), 69, None),
                                      (obj(tile, 109, base=109), 69, None),
                                      (obj(tile, 84, base=84), 69, 8),
                                      (obj((44, 50), -290, base=280), 103, None),
                                      (obj((44, 50), -290, base=550), 103, 6)):
            with self.subTest(command=n, unit=candidate[81]):
                ai = self.player()
                ai.facts.update({"objects": [candidate], "explored": {tile: 15}, "tiles": {tile: {915}}})
                self.say(ai, n)
                ai.facts["flares"] = {3: tile}
                ai.step(101)
                self.assertEqual(ai.duc.orders, [] if outcome is None else [(outcome, tile, [candidate])])

    def test_production_plans_expire_and_counter_training_can_be_stopped(self):
        ai = self.player()
        ai.facts.update({"can-train -299": True, "can-train -297": True, "can-train -295": True,
                         "can-train spearman-line": True, "can-research 237": True,
                         "players-unit-type-count focus-player class-cavalry": 4})
        events = self.say(ai, 79)
        self.assertIn("train -299", events)
        self.assertIn("train -297", events)
        self.assertIn("up-research 0 g: rim-upgrade", self.say(ai, 95, now=101))
        self.assertEqual(ai.state["rim-upgrade"], 237)
        self.assertIn("train -295", self.say(ai, 56, now=102))
        self.say(ai, 57, now=103)
        self.assertIn("train -299", ai.step(110))
        self.assertNotIn("train -299", ai.step(401))
        self.assertEqual(ai.state["rim-plan"], 0)
        ai.facts["can-train -257"] = True
        self.assertIn("train -257", self.say(ai, 102, now=402))

    def test_worker_and_navy_switches_gate_the_host_without_blocking_fishing_ships(self):
        ai = self.player()
        ai.facts.update({"can-train villager": True, "can-train -292": True})
        self.say(ai, 32)
        workers = fragment(6346)
        workers.state.update({"rim-vils": ai.state["rim-vils"], "vec24_x": 42, "364": 2, "75": 100})
        self.assertIn("up-jump-direct c: 6351", workers.step())
        self.assertIn("train villager", self.say(ai, 33))
        workers.state["rim-vils"] = ai.state["rim-vils"]
        self.assertNotIn("up-jump-direct c: 6351", workers.step())
        self.assertIn("train -292", self.say(ai, 34))
        self.say(ai, 35)
        self.assertNotIn("train -292", ai.step(110))
        for site, unit, allowed in ((45, 539, False), (1189, 529, False), (45, 13, True), (101, 38, True)):
            train = fragment(589)
            train.state.update({"rim-navy": ai.state["rim-navy"], "varTmp2038": site, "var832": unit})
            train.step()
            self.assertEqual(bool(train.duc.orders), allowed)


@unittest.skipUnless(build.ORIGINAL.is_file(), "local Immortal v0.10f required")
class HostDecisions(unittest.TestCase):
    def test_empty_chat_override_preserves_the_enemy_and_a_missing_target_recovers(self):
        ai = fragment(4045, 4046, 4047, 4048, 4077)
        ai.facts["evaluate-both-operands"] = True
        ai.state.update({"rim-enemy": 0, "321": 2, "322": -1, "323": -1, "324": -1,
                         "boolvar66": 8, "339": 0})
        ai.duc.store("vec214", (26, 94))
        ai.duc.store("vec29", (-1, -1))
        ai.step()
        self.assertEqual((ai.state["339"], ai.state["340"]), (2, 2))
        self.assertEqual(ai.duc.point("vec29"), (26, 94))
        ai.state["339"] = 6
        ai.step()
        self.assertEqual(ai.state["339"], 6)
        ai.state["rim-enemy"] = 2
        ai.step()
        self.assertEqual(ai.state["339"], 2)

    def test_scout_search_never_rolls_random_destinations_around_the_origin_or_during_recall(self):
        ai = fragment(2408)
        ai.state.update({"var122": 2, "var93": 6})
        for point, recall, skip in (((0, 0), False, True), ((-1, -1), False, True),
                                    ((26, 94), False, False), ((26, 94), True, True)):
            ai.duc.store("vec228", point)
            if recall:
                ai.timers["rim-defend-timer"] = 25
            self.assertEqual("up-jump-direct g: ___ra2___" in ai.step(1), skip)
        ai.state["var93"] = 5
        self.assertNotIn("up-jump-direct g: ___ra2___", ai.step(2))

    def guard(self, *units):
        ai = fragment(*range(9133, 9140))
        ai.duc.store("vec22", (1300, 2900))
        ai.state.update({"timeSec": 1847, "sn-focus-player-number": 7})
        ai.facts.update({"objects": list(units), "explored": {(12, 15): 15}})
        return ai

    def test_visible_predator_targets_marching_archer_or_infantry_not_an_entire_formation(self):
        for animal, unit in ((2592, 900), (126, 906)):
            with self.subTest(animal=animal):
                victim = obj((11, 16), unit, action=610)
                predator = obj((12, 15), 910, base=animal, player=0, hp=25, cmd=1)
                predator[23] = id(victim)
                allies = [obj((14, 15), 900) for _ in range(12)]
                busy = obj((11, 15), 906, action=600)
                dedicated = obj((11, 15), 900)
                dedicated[73] = 10
                ai = self.guard(predator, busy, dedicated, victim, *allies)
                self.assertIn("RI:P1:WILDLIFE", ai.step(1847))
                self.assertEqual(ai.duc.orders, [(0, predator["point"], [victim, *allies[:3]])])
                self.assertEqual(ai.state["sn-focus-player-number"], 7)
                for troop in (victim, *allies):
                    troop[23] = id(predator)
                    troop[7] = 910
                ai.step(1848)
                self.assertFalse(ai.duc.orders)
                march = fragment(1562)
                march.state.update({"var103": 0, "rim-wild-victim": ai.state["rim-wild-victim"]})
                victim[7] = -1  # The formation may hide the targeting class.
                march.duc.lists["search-local"] = [victim, busy]
                march.step()
                self.assertEqual(march.duc.lists["search-local"], [busy])

    def test_no_predator_orders_for_hunts_fog_other_players_or_distant_targets(self):
        for case in ("boar", "fog", "other", "far", "no-target", "worker"):
            victim = obj((11, 15), 900)
            animal = obj((12, 15), 910, player=0, cmd=1, base=2592)
            animal[23] = id(victim)
            ai = self.guard(animal, victim)
            if case == "boar":
                animal[16] = 340
            elif case == "fog":
                ai.facts["explored"][animal["point"]] = 128
            elif case == "other":
                victim["player"] = 2
            elif case == "far":
                victim["point"] = (70, 70)
            elif case == "no-target":
                animal[23] = -1
            elif case == "worker":
                victim["cmd"] = 3
            ai.step()
            self.assertFalse(ai.duc.orders, case)

    def test_two_predators_do_not_share_a_victim_or_an_old_search(self):
        troops = [obj((x, 15), 906, action=610) for x in (11, 71)]
        predators = [obj((x, 15), 910, player=0, base=2592, cmd=1) for x in (12, 72)]
        for animal, victim in zip(predators, troops):
            animal[23] = id(victim)
        ai = self.guard(*predators, *troops)
        ai.facts["explored"][(72, 15)] = 15
        ai.step(100)
        self.assertEqual(ai.duc.orders, [(0, (72, 15), [troops[1]]), (0, (12, 15), [troops[0]])])
        ai.facts["objects"].remove(predators[1])
        troops[0]["player"] = 2
        ai.step(101)
        self.assertFalse(ai.duc.orders)

    def test_confirmed_home_hit_recalls_distant_free_troops_not_a_false_alarm(self):
        base = player()
        base.state.update({"sn-maximum-town-size": 999, "vec26_x": 20, "vec26_y": 18})
        victim = obj((89, 50), 903, cmd=10)
        base.facts.update({"objects": [victim], "current-age": 2, "soldier-count": 60,
                           "town-under-attack": True, "enemies": {2}, "points": {"position-self": (87, 52)}})
        base.step(2104)
        self.assertNotIn("rim-defend-timer", base.timers)
        victim[35] = 1
        base.step(2106)
        self.assertEqual(base.duc.point("rim-danger-x"), victim["point"])
        archers = [obj((12, 18), 900, action=610) for _ in range(22)]
        siege, busy = obj((12, 18), 913), obj((12, 18), 906, action=600)
        reserve = obj((12, 18), 906)
        reserve[73] = 19
        ai = self.guard(*archers, siege, busy, reserve, obj((88, 49), 906))
        ai.duc.store("rim-danger-x", base.duc.point("rim-danger-x"))
        ai.timers["rim-defend-timer"] = base.timers["rim-defend-timer"]
        ai.facts["soldier-count"] = 60
        self.assertIn("RI:P1:RECALL", ai.step(2107))
        self.assertEqual(ai.duc.orders, [(19, victim["point"], archers)])
        for t in (2109, 2131):
            ai.step(t)
            self.assertFalse(ai.duc.orders)

    def test_forest_regroup_does_not_shuffle_in_place_or_walk_into_trees(self):
        for near, blocked, retreat, skip in ((True, False, False, True), (False, True, False, True),
                                             (False, False, False, False), (True, False, True, False)):
            with self.subTest(near=near, blocked=blocked, retreat=retreat):
                ai = fragment(2409, 2498, 2615)
                ai.state["var93"] = 5 if retreat else 7
                ai.duc.store("vec225", (6484, 10068) if near else (6268, 9724))
                ai.duc.store("vec231", (6590, 10170) if near else (6989, 9898))
                ai.duc.lists["search-local"] = [obj((64, 101), "infantry-class")]
                ai.facts.update({"map-size": 200, "map-type 12": True, "random-number": 201,
                                 "paths": {} if blocked else {(65, 101): 2, (69, 98): 8}})
                self.assertEqual("up-jump-direct g: ___ra2___" in ai.step(), skip)

    def test_regroup_sends_once_for_archers_only_and_skips_an_already_targeted_group(self):
        for role, stance, count in ((1, "stand-ground", 1), (0, "stand-ground", 2), (3, "ignore", 2)):
            ai = fragment(*range(2403, 2408))
            ai.state.update({"var121": role, "var104": 2, "varTmp4332": 0, "msecPerLoop": 100, "___ra2___": 2712})
            ai.jump_targets[2712] = len(ai.rules)
            ai.duc.store("vec225", (13400, 7100))
            ai.duc.lists["search-local"] = [obj((133, 70), 900), obj((134, 70), 900, cooldown=1400)]
            orders = [s for s in ai.step() if s.startswith("up-target-point")]
            self.assertEqual(orders, [f"up-target-point vec225 action-move formation-line stance-{stance}"] * count)
            self.assertEqual(ai.state["sn-target-point-adjustment"], 5)
            ai.state["varTmp4332"] = 2
            ai.step()
            self.assertFalse(ai.duc.orders)

    def test_archer_dispatch_returns_from_regroup_and_march_with_the_same_group(self):
        # Supply the tactical state, but run selection, setup and both actual calls.
        ai = fragment(*range(2624, 2628), 2711, 2712, *range(1562, 1566), *range(2397, 2622))
        ai.jump_targets[2713] = len(ai.rules)
        ai.state.update({"var103": 2, "var122": 1, "var93": 2, "var123": 0, "var98": 0,
                         "timeMilli": 3000, "msecPerLoop": 100, "130": 50, "137": 20, "rim-wild-victim": -1})
        ai.duc.store("vec225", (5000, 6000))
        ai.duc.store("vec226", (5000, 6000))
        archers = [obj((65, 60), 900), *(obj((55, 60), 900) for _ in range(8))]
        for unit in archers:
            unit.update({73: 2, 52: -100, 53: -100})
        ai.facts["objects"] = [*archers, obj((55, 60), 900), obj((55, 60), 906)]

        ai.step()
        self.assertEqual(ai.duc.orders, [(1, (5000, 6000), archers)])
        self.assertEqual(ai.state["___ra2___"], 2713)
        for unit in archers:
            unit[52], unit[53] = (5000, 6000)
        ai.step()
        self.assertFalse(ai.duc.orders)

        ai.state.update({"var122": 2, "var93": 10})
        for x in (7000, 7100):
            ai.duc.store("vec230", (x, 6000))
            events = ai.step()
            self.assertFalse([e for e in events if e.startswith("up-jump-")])
            self.assertEqual(ai.duc.orders, [(1, (5000, 6000), archers[:1]), (1, (x, 6000), archers[1:])])
            self.assertEqual(ai.state["___ra2___"], 2713)
            self.assertEqual(ai.state["sn-target-point-adjustment"], 5)

    def test_march_keeps_near_and_far_orders_separate_on_both_sides_of_the_cutoffs(self):
        for role, repeats in ((1, 1), (0, 2), (4, 2)):
            for size, formation, sn in ((8, "box", 49), (9, "line", 50), (22, "line", 49)):
                with self.subTest(role=role, size=size, sn=sn):
                    ai = fragment(*range(2609, 2622))
                    ai.state.update({"var121": role, "var104": size, "130": sn, "137": 0,
                                     "timeMilli": 3000, "msecPerLoop": 80, "___ra2___": 2713})
                    ai.jump_targets[2713] = len(ai.rules)
                    ai.duc.store("vec225", (5000, 6000))
                    ai.duc.store("vec229", (7000, 6000))
                    near, middle = obj((65, 60), 900), obj((58, 60), 900)
                    far = [obj((55, 60), 900) for _ in range(size - 4)]
                    units = [near, middle, *far, obj((52, 60), 900, cooldown=1500), obj((53, 60), 900, player=2)]
                    ai.facts["objects"] = units
                    ai.duc.lists["search-local"] = units.copy()
                    moves = [s for s in ai.step() if s.startswith("up-target-point")]
                    self.assertEqual(moves, ["up-target-point vec225 action-move formation-ignore stance-stand-ground"] * repeats
                                     + [f"up-target-point vec229 action-move formation-{formation} stance-no-attack"] * repeats)
                    self.assertEqual(ai.duc.orders, [(1, (5000, 6000), [near, middle] if sn < 50 else [near])] * repeats
                                     + [(1, (7000, 6000), far if sn < 50 else [middle, *far])] * repeats)
                    self.assertEqual(ai.state["sn-target-point-adjustment"], 5)

    def test_archer_maneuvers_keep_the_flare_and_allow_a_later_move(self):
        for rules in ((2720,), (2757, 2758)):
            ai = fragment(*rules)
            ai.state.update({"var93": 16, "varTmp4791": 20, "var143": 1})
            ai.duc.lists["search-local"] = [obj((145, 67), 900)]
            for x in (14518, 14519):
                ai.duc.store("vec229", (x, 6697))
                events = ai.step()
                self.assertEqual(events.count("up-send-flare vec2Tmp541"), int(rules == (2720,)))
                self.assertEqual(ai.duc.orders, [(1, (x, 6697), ai.duc.lists["search-local"])])
                self.assertEqual(ai.state["sn-target-point-adjustment"], 5)

    def test_archer_patrol_returns_without_falling_through_to_move(self):
        ai = fragment(2757, 2758)
        ai.jump_targets[2759] = len(ai.rules)
        ai.state.update({"var143": 0, "var138": 4, "var150": 200})
        ai.duc.store("vec229", (14518, 6697))
        units = [obj((145, 67), 900)]
        ai.duc.lists["search-local"] = units
        ai.step()
        self.assertEqual(ai.duc.orders, [(2, (14518, 6697), units)] * 2)
        self.assertEqual(ai.state["sn-target-point-adjustment"], 5)

    def test_broadcast_104_stops_gg_tribute_and_resignation_until_105(self):
        for seat in (3, 5, 6):
            with self.subTest(seat=seat):
                ai = self.losing_player(seat)
                ai.state["320"] = 700
                ai.facts["taunt-detected any-human 104"] = True
                self.assertIn(f'chat-to-player this-any-human "RI:P{seat}:no-resign"', ai.step(4485))
                self.assertNotIn("taunt-detected any-human 104", ai.facts)
                ai.state["320"] = 40
                for t in (10142, 10149):
                    events = ai.step(t)
                    self.assertFalse(any(e.startswith(("chat-", "up-tribute", "resign")) for e in events))
                    self.assertNotIn("47", ai.timers)
                ai.state["320"] = 700
                ai.facts["taunt-detected any-human 105"] = True
                events = ai.step(10150)
                self.assertIn(f'chat-to-player this-any-human "RI:P{seat}:resign-auto"', events)
                self.assertNotIn("resign", events)
                self.assertNotIn("47", ai.timers)
                ai.state["320"] = 40
                self.assertIn('chat-to-all "GG"', ai.step(10151))
                self.assertIn("resign", ai.step(10157))

    def losing_player(self, seat):
        ai = fragment(3573, *range(9720, 9730))
        ai.duc.store("vec21", (0, 0))
        ai.state.update({"222": 2, "223": 4, "224": 350, "320": 40, "123": 15, "timeSec": 4485})
        ai.facts.update({"player-number": seat, "closest-ally": 3 if seat != 3 else 5})
        return ai

    def test_104_works_on_the_deciding_pass_and_during_the_gg_countdown(self):
        for delay in (0, 5, 6):
            with self.subTest(delay=delay):
                ai = self.losing_player(5)
                if delay:
                    self.assertIn('chat-to-all "GG"', ai.step(100))
                    self.assertIn("47", ai.timers)
                ai.facts["taunt-detected any-human 104"] = True
                events = ai.step(100 + delay)
                self.assertFalse(any(e.startswith(("chat-to-all", "up-tribute", "resign")) for e in events))
                self.assertNotIn("47", ai.timers)
                self.assertNotIn("resign", ai.step(120))

    def test_104_wins_over_a_simultaneous_105_and_repeated_locks_are_acknowledged(self):
        ai = self.losing_player(3)
        ai.facts.update({"humans": {1, 2}, "allies": {1}, "enemies": {2},
                         "taunts": {(1, 104), (2, 105)}})
        for t in (10142, 10143):
            events = ai.step(t)
            self.assertIn('chat-to-player this-any-human "RI:P3:no-resign"', events)
            self.assertFalse(any(e.startswith(("chat-to-all", "tribute ", "resign")) for e in events))
            self.assertFalse(ai.facts["taunts"])
            self.assertNotIn("47", ai.timers)
            if t == 10142:
                ai.facts["taunts"].add((2, 104))
        ai.facts["taunts"].add((1, 105))
        self.assertIn('chat-to-all "GG"', ai.step(10144))
        self.assertIn("resign", ai.step(10150))

    def test_position_scan_skips_empty_seats_and_a_resigned_ally_with_buildings(self):
        scan = fragment(3947)
        scan.state["var297"] = 2
        scan.facts["player-valid focus"] = False
        self.assertNotIn("up-jump-direct c: 3953", scan.step())
        scan.state["var297"] = 8
        self.assertIn("up-jump-direct c: 3953", scan.step())

        select = fragment(3949)
        for valid, active, ally in ((False, False, False), (True, False, True),
                                    (True, True, False), (True, True, True)):
            select.facts.update({"player-valid focus": valid, "player-in-game focus": active,
                                 "stance-toward focus diplomacy_stance-ally": ally})
            self.assertEqual("up-jump-direct c: 3952" in select.step(), not (valid and active and ally))

    def test_incomplete_survey_still_has_room_for_distinct_known_positions(self):
        ai = fragment(3954)
        ai.state.update({"vec41_F": 3, "223": 4, "var296": 0})
        orders = ai.step()
        self.assertIn("up-jump-direct c: 3965", orders)
        self.assertGreaterEqual(ai.state["var296"], ai.state["vec41_F"])
        self.assertIn("up-reset-cost-data array13_0", orders)
        self.assertIn("up-reset-cost-data array13_4", orders)
        ai.state["vec41_F"] = 4
        self.assertFalse(ai.step())

    def test_only_active_players_with_positions_enter_either_march_table(self):
        for rule, count in ((4017, "var347"), (4018, "var348")):
            for active, point in ((False, 75616), (True, 0), (True, 75616)):
                with self.subTest(rule=rule, active=active, point=point):
                    ai = fragment(rule)
                    ai.facts.update({"player-valid target": True, "player-in-game target": active,
                                     "players-stance target diplomacy_stance-ally": rule == 4017})
                    ai.state.update({"varTmp220": 7, "varTmp221": point, "var347": 0, "var348": 0,
                                     "var349": 0, "var350": 0})
                    ai.step()
                    self.assertEqual(ai.state[count], int(active and point > 0))

    def test_host_cleanup_and_clustering_leave_committed_troops_alone(self):
        for cleanup in [(3617, 3618), (3619, 3620)]:
            with self.subTest(rules=cleanup):
                flags = [1, 9, 10, 11, 12, 13, 18, 19]
                units = [obj((57, 50), 913) for _ in flags]
                for unit, flag in zip(units, flags):
                    unit[73] = flag
                ai = fragment(*cleanup)
                ai.facts["objects"] = units
                ai.step()
                self.assertEqual([u[73] for u in units], [1, -2, *flags[2:]])
                cluster = fragment(1115)
                cluster.duc.lists["search-local"] = units.copy()
                cluster.step()
                self.assertEqual(cluster.duc.groups[8], units[:2])
        ai = fragment(8835)
        ai.state["rim-courier"] = -1
        monks = [obj((15, 34), 918, cmd=6) for _ in range(2)]
        monks[1][73] = ai.value("rim-reserve")
        ai.facts["objects"] = monks
        ai.step()
        self.assertEqual(ai.duc.lists["search-local"], monks[:1])

    def test_three_dropsite_roles_reserve_one_settlement_per_budget(self):
        ai = fragment(695, 753, 6401, 6765, 532, 6426, civ="INCAN")
        ai.facts["civ-selected incan"] = True
        ai.state.update({"170": 2556, "171": 2556, "vec412_W": 0, "var789": 2556})
        costs = [order for order in ai.step() if order.startswith("up-add-object-cost")]
        self.assertEqual(len(costs), 1)
        self.assertEqual(ai.state["vec412_W"], 0)
        for count, expected in ((0, 125), (1, 0)):
            ai = fragment(6426, civ="INCAN")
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
            ai = fragment(490, 491)
            ai.facts["evaluate-both-operands"] = True
            ai.state.update({"var672": building, "var675": dry_run})
            ai.duc.store("vec2153", (33, 50))
            ai.step()
            self.assertEqual(ai.state.get("rim-issued", 0), locked)

    def test_forest_retries_avoid_a_just_vacated_site_but_not_a_standing_neighbor(self):
        for kind, map_id, vacated, avoid in ((70, 12, True, True), (82, 196, True, True),
                                             (70, 12, False, False), (70, 9, True, False),
                                             (584, 77, True, True), (584, 77, False, False),
                                             (12, 12, True, False)):
            with self.subTest(building=kind, map_id=map_id, vacated=vacated):
                ai = fragment(491, 482)
                site, nearby, other = (73, 119), (76, 123), (58, 103)
                ai.state.update({"_true_": 1, "var675": 0, "var672": kind, "varTmp1870": 200,
                                 "var676": 2147483647})
                ai.duc.store("vec2153", site)
                ai.duc.store("vec2156", nearby)
                ai.facts.update({f"map-type {map_id}": True, "sites": {(kind, nearby), (kind, other)}})
                if vacated:
                    ai.facts["sites"].add((kind, site))
                self.assertEqual("up-jump-direct c: 486" in ai.step(2950), avoid)
                ai.state["var675"] = 1
                ai.duc.store("vec2156", other)
                self.assertNotIn("up-jump-direct c: 486", ai.step(2951))
                ai.duc.store("vec2156", nearby)
                self.assertNotIn("up-jump-direct c: 486", ai.step(2960))

    def test_tc_checks_the_foundation_then_waits_for_the_order_or_builders(self):
        site = (46, 39)
        ai = fragment(474, 481, 482, 484, 485, 489, 490, 491, 492)
        ai.state.update({"_true_": 1, "var672": 109, "var674": 0, "var675": 0, "timeSec": 1681,
                         "rim-expand-until": 0, "rim-older-until": 0})
        ai.duc.store("vec2152", site)
        ai.duc.store("vec2156", site)
        ai.facts["sites"] = {(621, site)}
        self.assertFalse(any(e.startswith("up-jump") and not e.endswith(" 494") for e in ai.step(1681)))
        self.assertEqual(ai.duc.sites, [(621, site, site)])
        self.assertEqual(ai.state["var671"], 19546)
        for completed, total, pending, wait in ((0, 0, 0, False), (0, 1, 0, True), (1, 1, 0, False),
                                                 (1, 1, 109, True), (1, 1, 621, True)):
            ai = fragment(6682)
            ai.state["var1692"] = total
            ai.facts.update({"up-can-build 0 c: town-center": True, "building-type-count town-center": completed,
                             f"up-pending-objects c: {pending}": 1})
            self.assertEqual("up-jump-direct c: 6744" in ai.step(), wait)

    def test_tc_alternating_sites_expire_separately_and_never_block_the_first_tc(self):
        ai = fragment(6742, 6743)
        ai.duc.store("rim-expand-x", (0, 0))
        ai.state["rim-expand-until"] = 0
        for t, (x, y) in ((1681, (46, 39)), (1692, (78, 65))):
            ai.state.update({"timeSec": t, "var1694": 500 * y + x})
            ai.step(t)
            self.assertEqual(ai.timers["25"], t + 10)
        check = fragment(484)
        check.state.update(ai.state, _true_=1, var672=621)
        for t, site, towns, avoid in ((1693, (46, 39), 1, True), (1693, (78, 66), 1, True),
                                      (1693, (46, 39), 0, False), (1693, (52, 39), 1, False),
                                      (1716, (46, 39), 1, False), (1716, (78, 66), 1, True),
                                      (1727, (78, 65), 1, False)):
            check.state["timeSec"] = t
            check.facts.update({"sites": {(621, site)}, "building-type-count town-center": towns})
            for i in range(2156, 2161):
                check.duc.store(f"vec{i}", site)
            self.assertEqual("up-jump-direct c: 479" in check.step(t), avoid, (t, site, towns))

    def test_nomad_retries_early_but_keeps_the_longer_expansion_backoff(self):
        for towns, delay in ((0, 2), (2, 20)):
            ai = fragment(6742, 6743)
            ai.state.update({"var1694": -111, "timeSec": 10})
            ai.facts["building-type-count town-center"] = towns
            events = ai.step(10)
            self.assertEqual(ai.timers["25"], 10 + delay)
            self.assertIn("RI:REJECT=-111", events)
            self.assertNotIn("rim-expand-x", ai.state)
            fallback = fragment(6734)
            fallback.state.update(ai.state)
            fallback.facts["building-type-count town-center"] = towns
            self.assertEqual("up-jump-direct c: 6738" in fallback.step(10), bool(towns))

    def test_market_bridges_the_last_lot_or_a_late_food_crisis_without_spending_age_up_gold(self):
        for age, tech in ((100, "ri-castle-age"), (200, "ri-imperial-age")):
            ai = fragment(8060, 8061)
            ai.facts.update({"unit-type-count villager": 50, "wood-amount": 800, "gold-amount": 1100,
                             "can-buy-commodity food": True, f"up-research-status c: {tech}": 1})
            ai.state.update({"75": age, "var2611": 130, "varTmp3299": 100, "vec4108_F": 101, "timeSec": 1200})
            buy = "up-buy-commodity c: food c: 100"
            self.assertNotIn(buy, ai.step(1200))
            ai.state["vec4108_F"] = 100
            self.assertIn(buy, ai.step(1201))
            ai.state.update({"timeSec": 1800, "varTmp3299": 99, "vec4108_F": 480})
            self.assertNotIn(buy, ai.step(1800))
            ai.state["varTmp3299"] = 100
            self.assertIn(buy, ai.step(1801))
            self.assertNotIn(buy, ai.step(1830))
            self.assertIn(buy, ai.step(1831))
            ai.state["var2611"] = 177
            self.assertNotIn(buy, ai.step(1861))

    def test_market_waits_for_incoming_food_and_shares_one_lock_across_the_host_flag_reset(self):
        ai = fragment(8036, 8051, 8060, 8062)
        ai.facts.update({"building-type-count town-center": 3, "gold-amount": 450,
                         "commodity-buying-price food": 130, "can-buy-commodity food": True,
                         "commodity-selling-price wood": 65, "can-sell-commodity wood": True})
        ai.state.update({"75": 100, "352": 3, "vec47_F": 15, "vec47_W": 150, "vec44_F": 30, "vec45_F": 65,
                         "vec4108_F": 95, "varTmp3299": 120, "vec44_W": 500, "vec425_W": 300})
        self.assertFalse(ai.step(900))
        ai.state["vec45_F"] = 35
        ai.facts["up-research-status c: ri-castle-age"] = 1
        self.assertEqual(ai.step(901), ["up-buy-commodity c: food c: 100"])
        ai.state.update({"352": 0, "vec4108_F": 0, "vec4107_F": 0, "vec4108_G": 60, "varTmp3299": -50})
        self.assertFalse(ai.step(990))
        ai.state["vec4108_G"] = 66
        self.assertFalse(ai.step(991))
        ai.state["vec4108_G"] = 65
        self.assertEqual(ai.step(992), ["up-sell-commodity c: wood c: 100"])

    def test_no_mine_cannot_trigger_blind_stone_purchases_or_starve_a_tc_rebuild(self):
        ai = fragment(8067, 8068)
        ai.facts.update({"dropsite-min-distance stone": -1, "building-type-count town-center": 0})
        ai.state.update({"vec45_S": 0, "vec414_S": 100, "vec45_W": 150, "vec414_W": 275,
                         "vec425_G": 500, "var2612": 130})
        self.assertFalse(ai.step(850))
        ai.facts.update({"can-buy-commodity stone": True, "can-buy-commodity wood": True})
        self.assertEqual(ai.step(851), ["up-buy-commodity c: stone c: 100"])
        ai.state["vec45_S"] = 100
        self.assertFalse(ai.step(858))
        self.assertEqual(ai.step(859), ["up-buy-commodity c: wood c: 100"])
        ai.state["vec45_W"] = 275
        self.assertFalse(ai.step(880))

        castle = fragment(8070, 8071)
        castle.state.update({"352": 4, "vec414_S": 650, "var2613": 165, "vec45_S": 549})
        castle.facts.update({"gold-amount": 600, "can-buy-commodity stone": True})
        self.assertFalse(castle.step(1700))
        castle.state["vec45_S"] = 550
        self.assertEqual(castle.step(1701), ["up-buy-commodity c: stone c: 100"])
        castle.facts["building-type-count castle"] = 1
        self.assertFalse(castle.step(1750))

    def test_guilds_requires_recurring_recent_demand_and_an_affordable_legal_tech_even_in_teams(self):
        ai = fragment(8049, 8050)
        ai.state.update({"vec44_G": 40, "vec45_G": 100, "vec425_G": -100, "vec425_F": 500, "vec425_W": 500,
                         "var2608": 70, "var2609": 70, "varTmp3279": 55, "varTmp3281": 55})
        ai.facts.update({"current-age": 3, "can-sell-commodity food": True, "can-sell-commodity wood": True})
        self.assertFalse(ai.step(2000))
        ai.state["vec45_G"] = 40
        tech = fragment(7201)
        tech.state.update({"223": 3, "var35": 0, "var41": 0, "var32": 110, "379": 10, "71": 110})
        tech.facts.update({"current-age": 3, "food-amount": 650, "gold-amount": 500, "can-research 15": True})
        for n in range(6):
            now = 2001 + 30 * n
            self.assertEqual(ai.step(now), ["up-sell-commodity c: food c: 100"])
            tech.timers.update(ai.timers)
            tech.state.update(ai.state)
            self.assertEqual("up-jump-direct c: _fcn_getTech" in tech.step(now), n == 5)
        research = fragment(553, 554, 555, 561)
        research.state.update(tech.state)
        research.facts.update({"up-research-status g: var47": 1, "can-research 15": True})
        self.assertIn("up-research 0 g: var47", research.step(now))
        self.assertEqual(research.state["var47"], 15)
        for key, value in (("current-age", 2), ("can-research 15", False), ("gold-amount", 220)):
            original = tech.facts[key]
            tech.facts[key] = value
            self.assertFalse(tech.step(now + 1))
            tech.facts[key] = original
        self.assertFalse(tech.step(now + 90))

    def test_wall_survey_uses_own_active_and_inactive_neighbors_before_dividing(self):
        wall = obj((102, 95), 927, cmd=10)
        gate = obj((103, 96), 939, cmd=10)
        gate["inactive"] = True
        enemy = obj((101, 96), 939, cmd=10, player=2)
        ai = fragment(6043, 6044, 6045, 6046)
        for objects in ([enemy], [wall, enemy], [wall, gate, enemy]):
            ai.facts["objects"] = objects
            self.assertEqual("up-jump-direct c: 6096" in ai.step(), len(objects) < 3)
        probe = fragment(6056, 6060, 6062)
        probe.duc.lists["search-local"] = ai.duc.lists["search-local"]
        probe.duc.store("vec25", (97, 82))
        probe.state.update({"timeSec": 10, "timeMilli": 10000})
        probe.step(10)
        self.assertEqual(probe.duc.point("vec2Tmp169"), (-1, -1))
        self.assertEqual(probe.duc.lists["search-local"], [gate])

    def test_wall_probes_stop_at_the_map_edge_instead_of_reading_an_invalid_tile(self):
        class Terrain(dict):
            def get(self, point, default):
                if not all(0 <= n < 120 for n in point):
                    raise AssertionError(f"Out-of-bounds query at {point}")
                return super().get(point, default)

        ai = fragment(6068, 6069)
        ai.facts.update({"evaluate-both-operands": True, "tiles": Terrain(),
                         "explored": {(0, 0): 15, (119, 119): 15}})
        for name, pt in (("vec2141", (0, 0)), ("vec2142", (119, 119)), ("vec2Tmp169", (-1, -1)),
                         ("vec2Tmp166", (120, 120))):
            ai.duc.store(name, pt)
        ai.step()
        self.assertEqual(ai.duc.point("vec2141"), (-1, -1))
        self.assertEqual(ai.duc.point("vec2142"), (120, 120))

    def test_quick_wall_skips_the_edge_and_workers_and_does_not_repeat_every_pass(self):
        ai = fragment(*range(5670, 5677))
        ai.jump_targets[5677] = len(ai.rules)
        ai.duc.target = obj((119, 0), 904, cmd=3)
        ai.duc.store("vec2Tmp108", (119, 0))
        ai.duc.store("vec2Tmp113", (118, 1))
        ai.state.update({"_true_": 1, "varTmp1596": 20})
        ai.facts.update({"up-object-target-data object_data-hitpoints": 2,
                         "points": {"position-map-size": (120, 120)}, "tiles": {(119, 1): {904}},
                         "sites": {(72, p) for p in ((120, 0), (118, 0), (119, 1), (119, -1))}})
        for now, allowed in ((100, True), (102, False), (108, True)):
            ai.state["varTmp1589"] = 0
            ai.step(now)
            self.assertEqual(ai.duc.sites, [(72, (118, 0), (118, 0))] if allowed else [])

    def test_placement_prefers_more_resource_types_not_more_trees_and_respects_spacing(self):
        ai = fragment(483, 485, civ="INCAN")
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
                    ai = fragment(483, 485, civ="INCAN")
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
        ai = fragment(850, 851, civ="INCAN")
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
            ai = fragment(854, 861, civ="INCAN")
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
            ai = fragment(6825, 6826, civ="INCAN")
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
        for civ in ("INCAN", "MUISCA", "MAPUCHE", "TUPI"):
            with self.subTest(civ=civ):
                self.check_settlement(player(civ=civ))

    def check_settlement(self, ai):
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
    def test_multiplayer_resolves_references_even_in_skipped_handicap_rules(self):
        # DE checks identifiers in skipped rules against the active symbol table.
        source = (build.HERE / "handicap.per").read_text("ascii")
        used = {name for line in source.splitlines() if not line.lstrip().startswith("(defconst ")
                for name in re.findall(r"\brim-[\w-]+", line.partition(";")[0])}
        for inca in (False, True):
            with self.subTest(inca=inca):
                symbols, _ = extension(inca, multiplayer=True)
                self.assertFalse(used - symbols.keys())
        _, active = compile_rules(parse(source, {"UP-MULTIPLAYER-GAME"}))
        self.assertFalse(active)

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
    def test_map_wide_alarm_needs_a_clear_home_and_an_unguarded_relic_across_all_enemies(self):
        for danger in ("none", "home", "second-army", "inactive-tower"):
            ai = player()
            monk = obj((21, 50), "monk", cmd=6)
            relic = obj((49, 50), 285, player=0, cmd=8)
            ai.state["sn-maximum-town-size"] = 999
            ai.facts.update({"current-age": 2, "unit-type-count monk": 1, "building-type-count monastery": 1,
                             "enemies": {2, 4}, "closest-enemy": 2, "paths": {relic["point"]: 28},
                             "explored": {relic["point"]: 15}, "objects": [monk, relic], "soldier-count": 6,
                             "town-under-attack": True, "up-enemy-units-in-town": 17})
            if danger == "inactive-tower":
                tower = obj((52, 51), 952, player=4, cmd=10)
                tower["inactive"] = True
                ai.facts["objects"].append(tower)
            elif danger != "none":
                ai.facts["objects"].append(obj((22 if danger == "home" else 50, 50), 906, player=4))
            ai.step(1450)
            self.assertEqual("RI:P1:RELICPICK" in ai.step(1458), danger == "none", danger)
            self.assertEqual(ai.state["sn-focus-player-number"], 7)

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


class Relief(unittest.TestCase):
    def reserve(self):
        ai = player(role="flank")
        ai.state.update({"vec26_x": 13, "vec26_y": 32, "sn-target-player-number": 4})
        center = obj((40, 40), "town-center", cmd=2, hp=880, player=3)
        center[35] = 1
        pikes = [obj((14, 34), "infantry-class", "spearman-line", player=5, base=93, action=610)
                 for _ in range(50)]
        monks = [obj((15, 34), "monk", 918, player=5, cmd=6, base=125, action=610)
                 for _ in range(14)]
        ai.facts.update({"player-number": 5, "map-type 12": True, "map-size": 200, "current-age": 3,
                         "enemies": {1, 4}, "allies": {2, 3, 6, 7}, "resigned": {7}, "soldier-count": 91,
                         "points": {"position-self": (39, 105)}, "objects": [center, *pikes, *monks],
                         "paths": {(40, 40): 31, (34, 38): 23}, "explored": {(40, 40): 15, (34, 38): 15}})
        return ai, center, pikes, monks

    def test_teal_sends_a_screen_and_only_available_monks_behind_it(self):
        ai, center, pikes, monks = self.reserve()
        pikes[0][5], pikes[1][73] = 600, 10
        monks[0][5], monks[1][5], monks[2][5], monks[3][35] = 603, 604, 631, 1
        for t in (5897, 5899):
            ai.step(t)
        self.assertIn("RI:P5:RELIEF", ai.step(5901))
        self.assertEqual(ai.duc.orders, [(19, center["point"], pikes[2:14]), (1, (34, 38), monks[4:6])])
        self.assertEqual([u[73] for u in (*pikes, *monks)].count(ai.value("rim-reserve")), 14)
        self.assertEqual(ai.state["sn-target-player-number"], 4)
        self.assertEqual(ai.state["sn-focus-player-number"], 7)
        ai.step(5903)
        self.assertFalse(ai.duc.orders)
        pikes[2]["player"] = 1
        ai.facts["town-under-attack"] = True
        ai.step(5905)
        self.assertEqual(ai.duc.orders, [(1, (39, 105), [*pikes[3:14], *monks[4:6]])])
        self.assertTrue(all(u[73] < 10 for u in (*pikes[3:], *monks)))
        self.assertEqual(pikes[1][73], 10)

    def test_no_blind_or_unprotected_relief_and_no_monk_detour(self):
        for case in ("safe", "fog", "resigned", "home", "small", "blocked", "no-rear", "timeout"):
            with self.subTest(case=case):
                ai, center, pikes, monks = self.reserve()
                if case == "safe":
                    center[35] = 0
                elif case == "fog":
                    ai.facts["explored"][center["point"]] = 128
                elif case == "resigned":
                    ai.facts["resigned"].add(3)
                elif case == "home":
                    ai.facts["town-under-attack"] = True
                elif case == "small":
                    ai.facts["soldier-count"] = 12
                elif case == "blocked":
                    ai.facts["paths"].pop(center["point"])
                elif case == "no-rear":
                    ai.facts["paths"].pop((34, 38))
                for t in (5897, 5899, 5901):
                    ai.step(t)
                if case == "timeout":
                    self.assertEqual(len(ai.duc.orders), 2)
                    ai.step(5961)
                elif case == "no-rear":
                    self.assertEqual(ai.duc.orders, [(19, center["point"], pikes[:12])])
                    self.assertTrue(all(u[73] < 10 for u in monks))
                    continue
                self.assertFalse(ai.duc.orders)
                self.assertTrue(all(u[73] < 10 for u in (*pikes, *monks)))


class Breach(unittest.TestCase):
    def front(self, *units, role="solo"):
        ai = player(role=role)
        gate = obj((64, 50), "gate-class", player=2, cmd=10, hp=800)
        guards = [obj((57, 50), "infantry-class") for _ in range(4)]
        ai.facts.update({"current-age": 3, "enemies": {2}, "soldier-count": 14,
                         "map-type 9": True, "explored": {(64, 50): 15, (57, 50): 15},
                         "paths": {(62, 50): 5}, "objects": [gate, *guards, *units]})
        return ai, gate, guards

    def assert_attacks(self, ai, *assignments):
        self.assertCountEqual(
            [(action, point, id(unit)) for action, point, group in ai.duc.orders for unit in group],
            [("action-default", target["point"], id(unit)) for target, army in assignments for unit in army],
        )

    def test_a_second_soldier_with_a_route_vetoes_the_full_assault(self):
        ai, _, guards = self.front(obj((50, 50), "battering-ram-line"))
        guards[1]["paths"] = {(70, 50): 16}
        ai.step(1540)
        self.assertFalse(ai.duc.orders)
        self.assertFalse(ai.duc.groups)

    def test_a_reachable_visible_gate_face_is_enough_when_the_second_tile_is_blocked(self):
        ram = obj((59, 50), "battering-ram-line")
        ai, gate, guards = self.front(ram)
        ai.facts["paths"] = {(63, 50): 4}
        ai.facts["explored"][(63, 50)] = 15
        ai.step(1540)
        self.assert_attacks(ai, (gate, [ram, *guards]))

    def test_siege_attacks_only_sighted_hostile_walls_with_a_screen(self):
        for case in ("wall", "inactive", "gate", "ally", "blind", "unreachable", "unguarded", "bypass", "attacked"):
            with self.subTest(case=case):
                ai = player()
                engines = [obj((58, 50), "battering-ram-line"), obj((47, 50), -235, base=36, reach=12)]
                wall = obj((64, 50), "gate-class" if case == "gate" else "wall-class",
                           player=3 if case == "ally" else 2, cmd=10)
                wall["inactive"] = case == "inactive"
                screen = [obj((60, 50), "infantry-class") for _ in range(2 if case == "unguarded" else 4)]
                ai.state["sn-target-player-number"] = 3
                ai.facts.update({"map-type 12": True, "current-age": 2, "closest-enemy": 2,
                                 "enemies": {2}, "allies": {3}, "soldier-count": 9,
                                 "explored": {} if case == "blind" else {(64, 50): 128},
                                 "paths": {} if case == "unreachable" else {(64, 50): 6},
                                 "town-under-attack": case == "attacked",
                                 "objects": [obj((51, 50), "gate-class", cmd=10), wall, *screen, *engines]})
                if case == "bypass":
                    ai.facts["paths"][(70, 50)] = 14
                ai.step(1600)
                expected = [*engines, *screen] if case in ("wall", "inactive", "gate") else []
                self.assert_attacks(ai, (wall, expected))
                self.assertEqual(ai.state["sn-focus-player-number"], 7)
                self.assertEqual(ai.state["sn-target-player-number"], 3)

    def test_blocked_gate_calls_building_bonus_troops_but_releases_them_when_a_gap_opens(self):
        ram = obj((56, 50), "battering-ram-line", action=600)
        sword = obj((61, 50), "infantry-class", -296, base=74)
        sword[82] = 77
        militia = obj((59, 50), "infantry-class", -296, base=74)
        tarkan = obj((60, 50), "cavalry-class", 985)
        ai, gate, guards = self.front(ram, sword, militia, tarkan)
        gate["inactive"] = True
        ai.step(1200)
        self.assert_attacks(ai, (gate, [sword, tarkan, ram, militia, *guards]))
        ram[23] = id(gate)
        ai.step(1202)
        self.assertFalse(ai.duc.orders)
        ai.facts["paths"][(70, 50)] = 18
        ai.step(1204)
        self.assertEqual(ai.duc.orders, [(5, gate["point"], [ram])])
        self.assertTrue(all(unit[73] < 10 for unit in [ram, sword, militia, tarkan, *guards]))

    def test_interceptors_do_not_steal_riders_committed_to_the_wall(self):
        ram = obj((59, 50), "battering-ram-line")
        riders = [obj((53, 50), "cavalry-class", speed=150, pierce=4) for _ in range(2)]
        shooter = obj((53, 62), "archery-class", player=2, speed=130, reach=12)
        ai, gate, guards = self.front(ram, *riders, shooter)
        ai.facts["explored"][shooter["point"]] = 15
        ai.facts["paths"][shooter["point"]] = 12
        ai.step(1300)
        self.assert_attacks(ai, (gate, [ram, *guards, *riders]))
        ai.step(1302)
        self.assertFalse(ai.duc.orders)

    def test_guarded_gate_sends_melee_to_gate_and_all_artillery_to_fort(self):
        for defense in ("castle", 952, "town-center", 1665):
            with self.subTest(defense=defense):
                guns = [obj((53, 50), -235, base=36, reach=12), obj((50, 50), "trebuchet-set", reach=16),
                        obj((62, 50), 1923, "cavalry-class", base=1923, reach=10, min_range=3),
                        obj((52, 50), 1942, base=1942, reach=14)]
                fort = obj((67, 50), defense, player=2, cmd=10)
                melee = [obj((63, 50), "battering-ram-line"), obj((61, 50), "cavalry-class", 985)]
                ai, gate, guards = self.front(*guns, *melee, fort)
                ai.step(1400)
                self.assert_attacks(ai, (fort, guns), (gate, [*melee, *guards]))

    def test_full_army_batches_attack_once_per_unit_and_release_on_a_gap(self):
        pikes = [obj((42, 50), "infantry-class", "spearman-line", base=93, action=610) for _ in range(151)]
        bows = [obj((35, 52), "archery-class", base=4 if i % 2 else 7, reach=7) for i in range(41)]
        guns = [obj((45, 50), -235, base=36, reach=12) for _ in range(3)]
        ram = obj((56, 50), "battering-ram-line")
        tower = obj((67, 50), 952, player=4, cmd=10)
        defender = obj((65, 50), "cavalry-class", player=2)
        excluded = [obj((61, 50), "villager-class", cmd=3), obj((61, 50), "monk", cmd=6),
                    obj((61, 50), 922), obj((61, 50), "infantry-class", player=3),
                    obj((61, 50), "cavalry-class", action=605), obj((61, 50), "infantry-class")]
        excluded[-1]["garrisoned"] = 1
        ai, gate, guards = self.front(*pikes, *bows, *guns, ram, tower, defender, *excluded)
        ai.facts.update({"enemies": {2, 4}, "allies": {3}, "soldier-count": 200})
        ai.facts["explored"][defender["point"]] = 15
        self.assertIn("RI:GROUP=200", ai.step(7008))
        self.assert_attacks(ai, (gate, [*guards, *pikes, ram]), (tower, guns), (defender, bows))
        ai.step(7010)
        self.assertFalse(ai.duc.orders)
        ai.facts["paths"][(70, 50)] = 16
        self.assertIn("RI:P1:SIEGEPATH", ai.step(7012))
        self.assertTrue(all(u[73] < 10 for u in [*guards, *pikes, *bows, *guns, ram, *excluded]))

    def test_shooters_and_guns_retarget_without_restarting_the_wall_attack(self):
        gun = obj((52, 50), -235, base=36, reach=12)
        shooters = [obj((55, 50), "archery-class", base=unit, reach=7) for unit in (4, 7)]
        tower = obj((67, 50), 952, player=4, cmd=10)
        enemy = obj((65, 51), "infantry-class", player=4)
        repairer = obj((66, 52), "villager-class", player=2, cmd=3)
        ally = obj((64, 51), "infantry-class", player=3)
        ai, gate, guards = self.front(gun, *shooters, ally)
        ai.facts.update({"enemies": {2, 4}, "allies": {3}})
        ai.step(1500)
        self.assert_attacks(ai, (gate, [gun, *shooters, *guards]))
        ai.facts["objects"].extend([tower, enemy, repairer])
        ai.facts["explored"].update({u["point"]: 15 for u in (tower, enemy, repairer, ally)})
        ai.step(1502)
        self.assert_attacks(ai, (tower, [gun]), (enemy, shooters))
        ai.facts["resigned"] = {4}
        ai.step(1504)
        self.assert_attacks(ai, (gate, [gun]), (repairer, shooters))
        ai.facts["explored"][repairer["point"]] = 128
        ai.step(1506)
        self.assert_attacks(ai, (gate, shooters))
        guards[-1][49] = 1
        ai.step(1508)
        self.assert_attacks(ai, (gate, [guards[-1]]))

    def test_second_enemy_can_guard_the_gate_without_resetting_the_search(self):
        gun = obj((52, 50), -235, reach=12)
        ram = obj((60, 50), "battering-ram-line")
        tower = obj((67, 50), 952, player=4, cmd=10)
        ai, gate, guards = self.front(gun, ram, obj((23, 50), "wall-class", player=2, cmd=10), tower)
        ai.state["sn-target-player-number"] = 2
        ai.facts["enemies"].add(4)
        ai.facts["up-find-next-player enemy bf-ordered"] = -1
        ai.facts["explored"][(23, 50)] = 15
        for t in (1000, 1002):
            ai.step(t)
            self.assertFalse(ai.duc.orders)
        ai.step(1004)
        self.assert_attacks(ai, (tower, [gun]), (gate, [ram, *guards]))
        self.assertEqual(ai.state["sn-target-player-number"], 2)
        self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_wall_owner_is_not_the_strategic_target_in_a_two_vs_five_choke(self):
        for returned in (-1, 4):
            with self.subTest(ordered_search=returned):
                ai = player(role="flank")
                ai.state.update({"sn-target-player-number": 4, "vec26_x": 147, "vec26_y": 75})
                wall = dict(obj((153.5, 63.5), "wall-class", player=1, cmd=10, hp=4200), inactive=True)
                guards = [obj((150, 71), "cavalry-class", player=5) for _ in range(8)]
                engines = [obj((167, 62), "armored-elephant-line", base=1744, player=5) for _ in range(3)]
                ai.facts.update({"player-number": 5, "current-age": 3, "map-type 12": True, "map-size": 200,
                                 "points": {"position-self": (103, 155)}, "soldier-count": 85,
                                 "enemies": {1, 4}, "allies": {2, 3, 6, 7},
                                 "up-find-next-player enemy bf-ordered": returned,
                                 "objects": [obj((152, 40), "town-center", player=4, cmd=10),
                                             wall, *guards, *engines],
                                 "explored": {(153, 63): 15}, "paths": {(153, 63): 18}})
                self.assertIn("RI:WALLID=-1", ai.step(2958))
                self.assertFalse(ai.duc.orders)
                self.assertIn("RI:P5:BREACH", ai.step(2960))
                self.assert_attacks(ai, (wall, [*engines, *guards]))
                self.assertEqual(ai.state["sn-target-player-number"], 4)
                self.assertEqual(ai.state["sn-focus-player-number"], 7)
                ai.step(2962)
                self.assertFalse(ai.duc.orders)
                self.assertEqual(ai.state["rim-wall-id"], id(wall))
                ai.facts["paths"][(155, 57)] = 19
                ai.step(2964)
                self.assertTrue(all(engine[73] < 10 for engine in engines))

    def test_map_wide_town_alarm_does_not_block_a_sortie_but_a_real_home_threat_does(self):
        for danger in ("army", "tower", "hit"):
            with self.subTest(danger=danger):
                ram = obj((58, 50), "battering-ram-line")
                ai, gate, guards = self.front(ram, obj((36, 50), "wall-class", player=2, cmd=10))
                ai.state.update({"sn-maximum-town-size": 999, "sn-disable-defend-groups": 0,
                                 "vec26_x": 57, "vec26_y": 50})
                ai.facts.update({"enemy-buildings-in-town": True, "up-enemy-units-in-town": 80,
                                 "town-under-attack": True})
                ai.facts["enemies"].add(4)
                ai.step(1500)
                self.assert_attacks(ai, (gate, [ram, *guards]))
                self.assertEqual(ai.state["sn-maximum-town-size"], 999)
                self.assertEqual(ai.state["sn-disable-defend-groups"], 0)
                if danger == "hit":
                    tc = obj((20, 50), "town-center", 903, cmd=2)
                    tc[35] = 1
                    ai.facts["objects"].append(tc)
                elif danger == "tower":
                    ai.facts["objects"].append(obj((34, 50), 952, player=4, cmd=10))
                else:
                    ai.facts["objects"].append(obj((22, 50), "cavalry-class", player=4))
                self.assertIn("RI:CAUSE=2", ai.step(1502))
                self.assertEqual(ai.duc.orders, [(1, (20, 50), [*guards, ram])])
                self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_front_wall_is_not_truncated_by_the_first_forty_distant_sections(self):
        ram = obj((58, 50), "battering-ram-line")
        ai, gate, guards = self.front(ram)
        ai.state.update({"vec26_x": 56, "vec26_y": 50})
        gate["types"] = ("wall-class",)
        gate["inactive"] = True
        ai.facts["objects"][:0] = [dict(obj((9, y), "wall-class", player=2, cmd=10), inactive=True)
                                   for y in range(40)]
        ai.step(1300)
        self.assert_attacks(ai, (gate, [ram, *guards]))

    def test_burmese_arambai_can_screen_a_ram_but_petards_are_not_guards(self):
        for count in (2, 10):
            with self.subTest(arambai=count):
                ai = player(role="flank")
                ai.state.update({"vec26_x": 76, "vec26_y": 162, "sn-target-player-number": 1})
                wall = obj((87.5, 174.5), "wall-class", 927, player=1, cmd=10, hp=2340)
                ram = obj((61.3, 166), "battering-ram-line", player=6, base=1258)
                riders = [obj((77, 163), 923, player=6, base=1126, reach=5) for _ in range(count)]
                petards = [obj((79, 166), 935, player=6, base=440) for _ in range(2)]
                ai.facts.update({"player-number": 6, "map-type 12": True, "map-size": 200,
                                 "points": {"position-self": (58, 178)}, "current-age": 2,
                                 "soldier-count": count + 3, "enemies": {1, 4}, "allies": {2, 3, 5, 7},
                                 "objects": [wall, ram, *riders, *petards], "explored": {(87, 174): 15},
                                 "paths": {(87, 174): 32}})
                ai.step(1494)
                expected = [ram, *riders, *petards] if count >= 3 else []
                self.assert_attacks(ai, (wall, expected))

    def test_inner_stone_wall_resolves_to_the_near_face_and_stays_locked(self):
        ai = player()
        ai.state.update({"vec26_x": 104, "vec26_y": 57})
        outer = obj((116.5, 45.5), "wall-class", 927, player=2, cmd=10, hp=2324)
        inner = obj((117.5, 45.5), "wall-class", 927, player=2, cmd=10, hp=2340)
        ram = obj((101, 43), "battering-ram-line")
        guards = [obj((111, 45), "cavalry-class") for _ in range(4)]
        ai.step()
        ai.state["rim-round"] = 1
        ai.facts.update({"current-age": 2, "map-size": 200, "soldier-count": 5,
                         "enemies": {2}, "objects": [inner, outer, ram, *guards],
                         "explored": {(117, 45): 15, (116, 45): 15, (115, 45): 15},
                         "tiles": {(116, 45): {"wall-class"}, (117, 45): {"wall-class"}},
                         "paths": {(116, 45): 14, (117, 45): 14}})
        self.assertIn(f"RI:WALLID={id(outer)}", ai.step(1620))
        self.assert_attacks(ai, (outer, [ram, *guards]))
        ai.state.update({"vec26_x": 128, "vec26_y": 43})
        ai.step(1622)
        self.assertEqual(ai.state["rim-wall-id"], id(outer))
        self.assertFalse(ai.duc.orders)

    def test_blocked_contact_tile_rejects_melee_but_not_an_in_range_gun(self):
        for obstacle in ("wall-class", 915):
            with self.subTest(obstacle=obstacle):
                ram = obj((60, 50), "battering-ram-line")
                gun = obj((54, 50), -235, reach=12)
                ai, wall, _ = self.front(ram, gun)
                wall["types"] = ("wall-class", 927)
                ai.facts["explored"][(63, 50)] = 15
                ai.facts["tiles"] = {(63, 50): {obstacle}}
                ai.step(1400)
                self.assertEqual(ai.duc.orders[0], ("action-default", wall["point"], [gun]))
                self.assertLess(ram[73], 10)

    def test_three_nearby_rams_do_not_crowd_out_a_ready_trebuchet(self):
        for distance in (2, 14, 30):
            with self.subTest(distance=distance):
                rams = [obj((64 - n, 50), "battering-ram-line") for n in (1, 3, 6)]
                treb = obj((64 - distance, 50), "trebuchet-set", 951, reach=16, min_range=4)
                ai, gate, guards = self.front(*rams, treb)
                ai.step(2900)
                expected = [*rams, *guards] if distance == 2 else [*rams, *guards, treb]
                self.assert_attacks(ai, (gate, expected))

    def test_each_gun_needs_its_own_firing_window_across_a_blocked_approach(self):
        cannons = [obj((64 - n, 50), -235, reach=12, min_range=5) for n in (1, 2, 3, 13)]
        treb = obj((50, 50), "trebuchet-set", 954, reach=16, min_range=4, speed=0)
        ai, gate, _ = self.front(*cannons, treb)
        ai.facts["paths"] = {}
        ai.step(2900)
        self.assertEqual(ai.duc.orders[0], ("action-default", gate["point"], [treb]))
        self.assertTrue(all(unit[73] < 10 for unit in cannons))

    def test_distant_rams_keep_marching_until_the_battery_has_a_local_route_through(self):
        rams = [obj((12, 50), "battering-ram-line") for _ in range(2)]
        ai, wall, _ = self.front(*rams)
        self.assertIn("RI:P1:BREACH", ai.step(5300))
        for ram in rams:
            ram[23] = id(wall)
        ai.facts["paths"][(70, 50)] = 14
        ai.step(5302)
        self.assertFalse(ai.duc.orders)
        for ram in rams:
            ram["point"] = (55, 50)
        ai.facts["paths"][(70, 50)] = 97
        ai.step(5332)
        self.assertFalse(ai.duc.orders)
        ai.facts["paths"][(70, 50)] = 17
        self.assertIn("RI:P1:SIEGEPATH", ai.step(5334))
        self.assertEqual(ai.duc.orders, [(5, wall["point"], rams)])

    def test_an_open_route_quiets_only_the_same_choke_not_a_fallen_walls_next_layer(self):
        for x, opened in ((64, True), (66, True), (74, True), (66, False)):
            with self.subTest(next_wall=x, opened=opened):
                rams = [obj((48, 50), "battering-ram-line") for _ in range(3)]
                ai, wall, _ = self.front(*rams, role="duo")
                self.assertIn("RI:P1:BREACH", ai.step(4032))
                for ram in rams:
                    ram[23] = id(wall)
                if opened:
                    ai.facts["paths"][(70, 50)] = 14
                else:
                    ai.facts["objects"].remove(wall)
                events = ai.step(4034)
                self.assertEqual("RI:P1:SIEGEPATH" in events, opened)
                self.assertTrue(all(ram[73] < 10 for ram in rams))
                if opened:
                    ai.facts["objects"].remove(wall)
                ai.facts["objects"].append(obj((x, 50), "wall-class", 927, player=2, cmd=10))
                ai.facts["paths"] = {(x - 2, 50): 12}
                ai.facts["explored"][(x, 50)] = 15
                if not opened or x == 74:
                    self.assertIn("RI:P1:BREACH", ai.step(4036))
                    continue
                for now in (4036, 4046, 4068):
                    ai.step(now)
                    self.assertFalse(ai.duc.orders)
                self.assertIn("RI:P1:BREACH", ai.step(4070))

    def test_the_wall_assault_replaces_previous_march_orders_only_once(self):
        ram = obj((54, 50), "battering-ram-line")
        ai, gate, guards = self.front(ram)
        for unit in guards[:3]:
            unit[5] = 610
            unit[50], unit[51] = 156, 164
        guards[3][5] = 600
        ai.step(1648)
        self.assert_attacks(ai, (gate, [ram, *guards]))
        ai.step(1650)
        self.assertFalse(ai.duc.orders)

    def test_a_known_second_wall_is_not_a_walkable_exit(self):
        for seen, bypass in ((True, False), (True, True), (False, False)):
            with self.subTest(seen=seen, bypass=bypass):
                ram = obj((58, 50), "battering-ram-line")
                ai, gate, guards = self.front(ram)
                ai.facts["paths"][(70, 50)] = 11
                ai.facts["tiles"] = {(70, 50): {"wall-class"}}
                if seen:
                    ai.facts["explored"][(70, 50)] = 15
                if bypass:
                    ai.facts["paths"][(74, 50)] = 20
                ai.step(1250)
                expected = [ram, *guards] if seen and not bypass else []
                self.assert_attacks(ai, (gate, expected))

    def test_skip_resigned_owner_and_stop_after_all_enemies_leave(self):
        ram = obj((58, 50), "battering-ram-line")
        ai, _, _ = self.front(ram)
        ai.facts.update({"enemies": {2, 8}, "resigned": {2}, "allies": {3, 5}})
        ai.state["sn-target-player-number"] = 2
        ai.step(1450)
        self.assertFalse(ai.duc.orders)
        self.assertEqual(ai.state["rim-watch"], 8)
        ai.facts["resigned"].add(8)
        ai.step(1452)
        self.assertFalse(ai.duc.orders)
        self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_home_alarm_packs_a_deployed_trebuchet_before_moving_it(self):
        treb = obj((50, 50), "trebuchet-set", 954, reach=16, speed=0)
        ai, _, guards = self.front(treb)
        ai.step(1400)
        ai.facts["town-under-attack"] = True
        self.assertIn("RI:CAUSE=2", ai.step(1402))
        self.assertEqual(ai.duc.orders, [(16, (20, 50), [treb]), (1, (20, 50), guards)])
        treb["types"], treb[13] = ("trebuchet-set", 951), 80
        ai.step(1408)
        self.assertEqual(ai.duc.orders, [(1, (20, 50), [treb])])

    def test_an_existing_ram_does_not_suppress_a_missing_battery_at_a_castle(self):
        for line, order in (("-235", "rim-guns"), ("trebuchet", "trebuchet"),
                            ("1942", "rim-traction"), ("1923", "rim-mounted-treb")):
            with self.subTest(line=line):
                ram = obj((62, 50), "battering-ram-line")
                rider = obj((57, 50), "cavalry-class", 985)
                ai, gate, guards = self.front(obj((66, 50), "castle", player=2, cmd=10), ram, rider)
                ai.facts.update({"unit-type-count-total battering-ram-line": 1, f"can-train {line}": True})
                self.assertIn(f"train {order}", ai.step(1600))
                self.assert_attacks(ai, (gate, [*guards, rider, ram]))
                self.assertNotIn(f"train {order}", ai.step(1602))

    def test_melee_does_not_wait_for_a_queued_trebuchet_or_a_second_ram(self):
        for count in (0, 1, 2):
            with self.subTest(rams=count):
                rams = [obj((56, 50), "battering-ram-line") for _ in range(count)]
                ai, gate, guards = self.front(*rams, obj((67, 50), "castle", player=2, cmd=10))
                ai.facts["unit-type-count-total trebuchet-set"] = 1
                ai.step(1600)
                self.assert_attacks(ai, (gate, [*rams, *guards]))

    def test_stalled_attack_recalls_only_survivors_then_waits_for_a_stronger_front(self):
        ram = obj((46, 50), "battering-ram-line")
        ai, gate, guards = self.front(ram)
        ai.step(1200)
        ram["point"] = (61, 50)
        ai.step(1230)
        gate["object-data-hitpoints"] -= 150
        ai.step(1260)
        self.assertFalse(ai.duc.orders)
        guards[0]["player"] = 2
        ai.facts["objects"].append(obj((20, 50), "infantry-class"))
        self.assertIn("RI:CAUSE=3", ai.step(1296))
        self.assertEqual(ai.duc.orders, [(1, (20, 50), [*guards[1:], ram])])
        ai.step(1306)
        self.assertFalse(ai.duc.orders)
        ai.step(1342)
        self.assertFalse(ai.duc.orders)
        ai.facts["objects"].extend(obj((58, 50), "infantry-class") for _ in range(2))
        self.assertIn("RI:P1:BREACH", ai.step(1344))

    def test_long_approach_allows_one_extension_only_for_a_productive_attack(self):
        for damage in (0, 1900):
            with self.subTest(damage=damage):
                ram = obj((20, 50), "battering-ram-line")
                ai, gate, guards = self.front(ram)
                gate["object-data-hitpoints"] = 3900
                ai.step(2195)
                for elapsed, x in ((30, 28), (60, 36), (90, 44), (120, 52), (150, 63)):
                    ram["point"] = (x, 50)
                    ai.step(2195 + elapsed)
                    self.assertFalse(ai.duc.orders)
                gate["object-data-hitpoints"] -= damage
                events = ai.step(2361)
                if not damage:
                    self.assertIn("RI:CAUSE=3", events)
                    continue
                self.assertIn("RI:P1:SIEGEEXTEND", events)
                self.assertFalse(ai.duc.orders)
                for elapsed in (30, 60, 90):
                    gate["object-data-hitpoints"] -= 300
                    events = ai.step(2361 + elapsed)
                self.assertIn("RI:CAUSE=3", events)
                self.assertEqual(ai.duc.orders, [(1, (20, 50), [*guards, ram])])

    def test_only_a_sustained_siege_calls_an_ally_and_lost_cover_recalls_both(self):
        leader, gate, guards = self.front(obj((54, 50), -235, reach=12), role="duo")
        team = [obj((37, 50), "cavalry-class", player=3) for _ in range(4)]
        leader.facts.update({"allies": {3}, "paths": {(62, 50): 5, (57, 50): 20}})
        leader.facts["objects"].extend(team)
        ally = player(role="duo")
        ally.facts.update(leader.facts | {"player-number": 3, "allies": {1},
                                          "allied-goals": {1: leader.state}})
        for now in (1200, 1216):
            self.assertNotIn("up-send-flare rim-wall-x", leader.step(now))
            self.assertNotIn("RI:P3:SIEGEJOIN", ally.step(now))
            self.assertFalse(ally.duc.orders)
        self.assertIn("up-send-flare rim-wall-x", leader.step(1218))
        self.assertIn("RI:P3:SIEGEJOIN", ally.step(1218))
        self.assert_attacks(ally, (gate, team))
        self.assertNotIn("up-send-flare rim-wall-x", leader.step(1220))
        for guard in guards[:3]:
            guard["point"] = (20, 50)
        leader.facts["soldier-count"] = 60
        self.assertIn("RI:CAUSE=4", leader.step(1222))
        self.assertIn("RI:CAUSE=5", ally.step(1222))
        self.assertEqual(ally.duc.orders, [(1, (20, 50), team)])
        self.assertEqual(ally.state["sn-focus-player-number"], 7)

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


class Raids(unittest.TestCase):
    def battle(self, civ=None):
        if build.ORIGINAL.is_file():
            ai = fragment(*range(build.RAID_ENTRY, build.RAID_END), civ=civ)
        else:
            constants = dict(extension(civ=civ)[0], **{
                "class-villager": 904, "class-cavalry": 912, "class-scout": 947, "class-infantry": 906,
                "class-cavalry-raider": 957, "class-tower": 952, "castle": 82, "town-center": 109,
                "class-cavalry-archer": 936, "cavalry-archer-line": -298, "plumed-archer-line": -265,
                "knight-line": -287, "scout-cavalry-line": -286, "mangudai-line": -274, "camel-archer-line": -285,
                "position-curr-object": 12, "action-move": 1, "action-default": 0, "research-complete": 3,
            })
            ai = Snapshot(script=(constants, compile_rules(parse(build.RAID.read_text("ascii")))[1]))
        ai.jump_targets[9133] = len(ai.rules)
        ai.state.update({"rim-raid-state": 0, "rim-line-foe": 0, "rim-alert": 0, "rim-quarry": -1,
                         "rim-move": 0, "rim-hold": 0, "339": 2, "sn-focus-player-number": 7,
                         "sn-maximum-town-size": 20, "timeSec": 1000})
        for key, pt in (("vec25", (20, 50)), ("vec26", (60, 50)), ("vec22", (1300, 2900)),
                        ("rim-line-x", (-1, -1))):
            ai.duc.store(key, pt)
        front = [obj((60, 50), 906, action=600, speed=125) for _ in range(14)]
        enemy = [obj((66, 50), 906, player=2, action=600) for _ in range(4)]
        squad = [obj((60, 58), 912, speed=140 + i, hp=70) for i in range(5)]
        worker = obj((60, 86), 904, player=2, cmd=3)
        ai.facts.update({"current-age": 2, "soldier-count": 36, "enemies": {2, 4}, "allies": {3},
                         "objects": [*front, *enemy, *squad, worker], "points": {"position-self": (20, 50)},
                         "explored": {(66, 50): 15, (60, 72): 128, worker["point"]: 15},
                         "paths": {worker["point"]: 30}, "evaluate-both-operands": True})
        return ai, squad, worker

    def stall(self, ai, start=1000):
        for now in range(start, start + 50, 2):
            ai.state["timeSec"] = now
            ai.step(now)
            self.assertFalse(ai.duc.orders)
        ai.state["timeSec"] = start + 50
        return ai.step(start + 50)

    def test_civ_preference_beats_faster_alternatives_and_includes_upgrades(self):
        for civ, line, kind, base, upgrade, speed, reach in (
                ("mayan", -265, 900, 763, 765, 120, 5), ("turkish", -298, 936, 39, 474, 140, 4),
                ("italian", -286, 947, 448, 441, 150, 0), ("frankish", -287, 912, 38, 283, 135, 0),
                ("mongol", -274, 936, 11, 561, 140, 4), ("berbers", -285, 936, 1007, 1009, 140, 4)):
            with self.subTest(civ=civ):
                ai, others, worker = self.battle()
                ai.facts.update({f"civ-selected {civ}": True, "building-type-count castle": 1})
                for other in others:
                    other[13] = 170
                preferred = [obj((60, 58), line, kind, speed=speed, base=base, reach=reach) for _ in range(3)]
                preferred[0][82] = upgrade
                ai.facts["objects"].extend(preferred)
                self.assertIn("RI:P1:RAID", self.stall(ai))
                self.assertEqual(ai.duc.orders, [(0, worker["point"], preferred)])
                self.assertTrue(all(u[73] == 0 for u in others))
                self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_expansion_raiders_win_the_first_search_but_slow_champi_are_not_recruited(self):
        for name, line, kind, speed, reach in (
                ("WU", -211, 912, 135, 0), ("KHITANS", -298, 936, 140, 4), ("MAPUCHE", -302, 936, 145, 4),
                ("MUISCA", -301, 906, 121, 0), ("VARANGIANS", -315, 936, 125, 4)):
            ai, _, worker = self.battle(name)
            squad = [obj((60, 58), line, kind, speed=speed, reach=reach) for _ in range(3)]
            ai.facts["objects"].extend(squad)
            self.stall(ai)
            self.assertEqual(ai.duc.orders, [(0, worker["point"], squad)], name)

        ai, others, worker = self.battle("TUPI")
        for unit in others:
            ai.facts["objects"].remove(unit)
        ai.facts["can-train -301"] = True
        ai.facts["explored"][(60, 68)] = 15
        ai.facts["paths"][worker["point"]] = 36
        self.assertNotIn("train -301", self.stall(ai))
        ai.facts["up-research-status c: 1351"] = 3
        self.assertNotIn("train -301", ai.step(1052))
        ai.facts["up-research-status c: ri-squires"] = 3
        self.assertIn("train -301", ai.step(1054))

    def test_only_muster_a_missing_preferred_line_for_an_exposed_reachable_worker(self):
        for civ, line in (("mayan", -265), ("turkish", -298), ("frankish", -287), ("italian", -286)):
            with self.subTest(civ=civ):
                ai, others, worker = self.battle()
                for unit in others:
                    ai.facts["objects"].remove(unit)
                ai.facts.update({f"civ-selected {civ}": True, f"can-train {line}": True})
                ai.facts["explored"][(60, 68)] = 15
                ai.facts["paths"][worker["point"]] = 36
                self.assertIn(f"train {line}", self.stall(ai))
                self.assertFalse(ai.duc.orders)
                self.assertNotIn(18, ai.duc.groups)
                self.assertNotIn(f"train {line}", ai.step(1068))
                ai.facts[f"up-pending-objects c: {line}"] = 1
                self.assertNotIn(f"train {line}", ai.step(1070))
                ai.facts[f"up-pending-objects c: {line}"] = 0
                ai.facts[f"unit-type-count-total {line}"] = 3
                self.assertNotIn(f"train {line}", ai.step(1072))
                ai.facts[f"unit-type-count-total {line}"] = 1
                ai.state["rim-plan"] = 93
                self.assertNotIn(f"train {line}", ai.step(1074))
                ai.state["rim-plan"] = 0
                ai.facts["objects"].append(obj((62, 85), 906, player=4))
                self.assertNotIn(f"train {line}", ai.step(1076))
                self.assertFalse(ai.duc.orders)

    def test_blocked_horse_archers_fall_back_to_free_melee_not_ordinary_archers(self):
        ai, squad, worker = self.battle()
        ai.facts["civ-selected turkish"] = True
        archers = [obj((60, 58), -298, 936, speed=150, reach=5) for _ in range(3)]
        archers[0]["paths"] = {}
        ai.facts["objects"].extend(archers + [obj((60, 58), 900, -299, speed=160, reach=6) for _ in range(4)])
        self.assertIn("RI:P1:RAID", self.stall(ai))
        self.assertEqual(ai.duc.orders, [(0, worker["point"], squad[:0:-1])])

    def test_only_fast_free_units_leave_a_stalled_open_field_battle(self):
        ai, squad, target = self.battle()
        for attr, val in ((5, 605), (5, 600), (5, 601), (23, 765), (73, 10), (73, 19),
                          ("garrisoned", 1), (35, 1), (13, 110)):
            unavailable = obj((60, 58), 912, speed=190)
            unavailable[attr] = val
            ai.facts["objects"].append(unavailable)
        ai.facts["objects"].append(obj((60, 58), 912, speed=190, reach=5))
        squad[-1]["paths"] = {}
        self.assertIn("RI:P1:RAID", self.stall(ai))
        self.assertEqual(ai.duc.orders, [(0, target["point"], squad[-2::-1])])
        self.assertEqual([x[73] for x in squad], [18, 18, 18, 18, 0])
        self.assertEqual(ai.state["sn-focus-player-number"], 7)
        ai.step(1052)
        self.assertFalse(ai.duc.orders)
        squad[0][49] = 1
        ai.step(1054)
        self.assertEqual(ai.duc.orders, [(0, target["point"], [squad[0]])])

    def test_rotate_past_another_players_inactive_tower_to_a_different_worker(self):
        ai, squad, worker = self.battle()
        nearer = obj((34, 64), 904, player=2, cmd=3)
        tower = obj((32, 65), 952, player=4, cmd=10)
        tower["inactive"] = True
        ai.facts["objects"].extend((nearer, tower))
        ai.facts["paths"][nearer["point"]] = 27
        ai.facts["explored"].update({nearer["point"]: 15, (47, 61): 128})
        self.stall(ai)
        self.assertFalse(ai.duc.orders)
        ai.step(1051)
        self.assertFalse(ai.duc.orders)
        self.assertIn("RI:P1:RAID", ai.step(1052))
        self.assertEqual(ai.duc.orders, [(0, worker["point"], squad[:0:-1])])
        self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_moving_front_or_broken_contact_resets_the_wait(self):
        for gap in (False, True):
            ai, _, _ = self.battle()
            for t in range(1000, 1048, 2):
                ai.step(t)
            if gap:
                ai.step(1060)
            else:
                ai.duc.store("vec26", (69, 50))
                ai.step(1048)
            ai.step(1062 if gap else 1050)
            self.assertFalse(ai.duc.orders)
            self.assertEqual(ai.state["rim-raid-state"], 0)

    def test_no_raid_into_fog_guards_or_a_blocked_route_or_from_a_busy_base(self):
        for case in ("fresh", "fog", "spear", "other-tower", "tc", "midpoint", "blocked", "detour", "too-few",
                     "charge", "disengaging", "held", "alert", "home-guard", "small", "resigned", "garrisoned"):
            with self.subTest(case=case):
                ai, team, target = self.battle()
                if case == "fresh":
                    for unit in ai.facts["objects"]:
                        unit[5] = 610
                elif case == "fog":
                    ai.facts["explored"][target["point"]] = 128
                elif case in ("spear", "other-tower", "tc", "midpoint"):
                    guard = {"spear": obj((60, 83), 906, player=2), "other-tower": obj((54, 90), 952, player=4, cmd=10),
                             "tc": obj((62, 93), 109, player=2, cmd=2), "midpoint": obj((61, 72), 912, player=4)}
                    ai.facts["objects"].append(guard[case])
                elif case in ("blocked", "detour"):
                    ai.facts["paths"][target["point"]] = 65535 if case == "blocked" else 51
                elif case == "too-few":
                    for unit in team[2:]:
                        unit["paths"] = {}
                elif case == "charge":
                    ai.state["rim-quarry"] = 3432
                elif case == "disengaging":
                    ai.timers["rim-rest-timer"] = 1058
                elif case == "held":
                    ai.state["rim-hold"] = 65536
                elif case == "alert":
                    ai.timers["rim-defend-timer"] = 1070
                elif case == "home-guard":
                    ai.duc.store("vec25", (60, 74))
                elif case == "small":
                    ai.facts["soldier-count"] = 12
                elif case == "resigned":
                    ai.facts["resigned"] = {2}
                elif case == "garrisoned":
                    target["garrisoned"] = 1
                self.stall(ai)
                self.assertFalse(ai.duc.orders)
                self.assertTrue(all(u[73] == 0 for u in team))
                self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_recheck_worker_and_return_only_owned_survivors_then_release_group(self):
        for cause in ("home", "town", "guard", "vanished", "leash", "timeout", "fog", "under-fire",
                      "retreat", "changed-foe", "blocked"):
            with self.subTest(cause=cause):
                ai, squad, target = self.battle()
                self.stall(ai)
                squad[-1]["player"] = 4
                if cause == "home":
                    ai.state["rim-alert"] = 1
                elif cause == "town":
                    ai.facts["town-under-attack"] = True
                elif cause == "changed-foe":
                    ai.state["339"] = 4
                elif cause == "blocked":
                    ai.facts["paths"].clear()
                elif cause == "guard":
                    ai.facts["objects"].append(obj((61, 87), 906, player=4))
                elif cause == "vanished":
                    ai.facts["objects"].remove(target)
                elif cause == "leash":
                    target["point"] = (60, 93)
                    ai.facts["explored"][target["point"]] = 15
                elif cause == "fog":
                    ai.facts["explored"][target["point"]] = 128
                elif cause == "under-fire":
                    squad[1][35] = 1
                elif cause == "retreat":
                    ai.state["rim-hold"] = 65536
                now = 1088 if cause == "timeout" else 1052
                self.assertIn("RI:P1:RAIDBACK", ai.step(now))
                point = (20, 50) if cause in ("home", "town", "retreat") else (60, 58)
                self.assertEqual(ai.duc.orders, [(1, point, squad[-2:0:-1])])
                self.assertEqual(ai.state["rim-raid-state"], 2)
                ai.step(now + 8)
                self.assertEqual(ai.state["rim-raid-state"], 0)
                self.assertNotIn(18, ai.duc.groups)
                self.assertEqual([u[73] for u in squad], [0, -2, -2, -2, 18])
                self.assertFalse(ai.duc.orders)
                self.assertEqual(ai.state["sn-focus-player-number"], 7)


class Charge(unittest.TestCase):
    def contact(self):
        ai = player()
        target = obj((65, 50), "cavalry-archer-class", reach=12, speed=145, player=2)
        pair = [obj((53, 50), "cavalry-class", speed=150, pierce=4),
                obj((52, 50), "infantry-class", speed=130, pierce=6)]
        ai.facts.update({"current-age": 3, "soldier-count": 10, "enemies": {2}, "allies": {3},
                         "explored": {target["point"]: 15}, "paths": {target["point"]: 12},
                         "objects": [target, *pair]})
        return ai, target, pair

    def test_interceptors_do_not_take_the_raid_group_on_attack_or_return(self):
        for state in (1, 2):
            ai, _, _ = self.contact()
            riders = [obj((67, 60), "cavalry-class", speed=150) for _ in range(3)]
            ai.facts["objects"].extend(riders)
            ai.duc.groups[18] = riders
            ai.state["rim-raid-state"] = state
            ai.step(1200)
            self.assertFalse(ai.duc.orders)
            self.assertEqual(ai.duc.groups[18], riders)

    def test_do_not_feed_six_riders_into_a_mass_or_another_enemys_screen(self):
        for shooters, guards, attack in ((1, 0, True), (27, 0, False), (1, 5, True), (1, 6, False)):
            with self.subTest(shooters=shooters, guards=guards):
                ai, target, pair = self.contact()
                ai.state["sn-target-player-number"] = 2
                ai.facts["enemies"].add(4)
                ai.facts["objects"].extend(obj((53, 50), "cavalry-class", speed=150, pierce=5)
                                           for _ in range(4))
                ai.facts["objects"].extend(obj((68, 51), "cavalry-class", player=2, reach=12, speed=130)
                                           for _ in range(shooters - 1))
                ai.facts["objects"].extend(obj((63, 50), "infantry-class", player=4) for _ in range(guards))
                ai.facts["objects"].extend(obj((61, 50), "infantry-class", player=3) for _ in range(8))
                events = ai.step(3126)
                self.assertEqual("RI:P1:CHARGE" in events, attack)
                if attack:
                    self.assertEqual(len(ai.duc.orders[0][2]), 6)
                    self.assertEqual(ai.duc.orders[0][1], target["point"])
                else:
                    self.assertFalse(ai.duc.orders)
                    self.assertTrue(all(u[73] < 10 for u in pair))
                    self.assertIn("RI:P1:CHARGEHOLD", events)
                    self.assertNotIn("RI:P1:CHARGEHOLD", ai.step(3130))

    def test_reinforcements_end_a_charge_and_use_a_visible_reachable_fallback(self):
        for case in ("clear", "fog", "blocked"):
            with self.subTest(case=case):
                ai, target, pair = self.contact()
                ai.state.update({"vec26_x": 40, "vec26_y": 50})
                pair[0]["point"] = (63, 50)
                pair[1]["point"] = (62, 50)
                ai.facts["paths"][target["point"]] = 2
                ai.facts["explored"][(50, 50)] = 128 if case == "fog" else 15
                if case != "blocked":
                    ai.facts["paths"][(50, 50)] = 13
                self.assertIn("RI:P1:CHARGE", ai.step(3200))
                ai.facts["objects"].extend(obj((64, 50), "infantry-class", player=2) for _ in range(4))
                self.assertIn("RI:P1:CHARGEBACK", ai.step(3202))
                expected = (50, 50) if case == "clear" else (63, 50)
                self.assertEqual(ai.duc.orders, [(1, expected, pair)])
                ai.step(3204)
                self.assertFalse(ai.duc.orders)

    def test_fast_armored_melee_commit_to_the_mobile_unit_not_its_last_tile(self):
        ai, target, pair = self.contact()
        ai.facts["objects"].extend([
            obj((59, 50), "cavalry-class", speed=180, pierce=1),
            obj((58, 50), "infantry-class", speed=80, pierce=9),
            obj((54, 50), "cavalry-class", speed=155, pierce=5, reach=5),
            obj((56, 50), "cavalry-class", speed=155, pierce=5, hp=12),
            obj((56, 50), 947, speed=155, pierce=5, action=605),
            obj((57, 50), "cavalry-class", player=3, speed=155, pierce=5)])
        self.assertIn("RI:P1:CHARGE", ai.step(1300))
        self.assertEqual(ai.duc.orders, [("action-default", target["point"], pair)])
        target["point"] = (67, 50)
        ai.facts["explored"][target["point"]] = 15
        ai.facts["paths"][target["point"]] = 14
        ai.step(1302)
        self.assertFalse(ai.duc.orders)
        pair[1][49] = 1
        ai.step(1304)
        self.assertEqual(ai.duc.orders, [("action-default", target["point"], [pair[1]])])
        self.assertEqual(ai.state["sn-focus-player-number"], 7)

    def test_decline_unsuitable_targets_and_routes(self):
        for case in ("slow-static", "short", "ally", "ship", "fog", "wall", "detour", "pikes", "alone"):
            with self.subTest(case=case):
                ai, target, pair = self.contact()
                if case == "slow-static":
                    target[13] = 0
                elif case == "short":
                    target["object-data-range"] = 7
                elif case == "ally":
                    target["player"] = 3
                elif case == "ship":
                    target["types"] = (922,)
                elif case == "fog":
                    ai.facts["explored"][target["point"]] = 128
                elif case in ("wall", "detour"):
                    ai.facts["paths"][target["point"]] = 65535 if case == "wall" else 35
                elif case == "pikes":
                    ai.facts["objects"].extend(obj((64, 50), "spearman-line", player=2) for _ in range(3))
                elif case == "alone":
                    pair[0]["garrisoned"] = 1
                ai.step(1300)
                self.assertFalse(ai.duc.orders)

    def test_break_off_on_lost_sight_fortification_leash_or_timeout(self):
        for case in ("fog", "castle", "bait", "timeout"):
            with self.subTest(case=case):
                ai, target, pair = self.contact()
                ai.step(1300)
                if case == "castle":
                    ai.facts["enemies"].add(4)
                    ai.facts["up-find-next-player enemy bf-ordered"] = -1
                    ai.facts["objects"].append(obj((70, 50), "castle", player=4, cmd=10))
                elif case == "fog":
                    ai.facts["explored"][target["point"]] = 128
                elif case == "bait":
                    target["point"] = (78, 50)
                    ai.facts["explored"][target["point"]] = 15
                    ai.facts["paths"][target["point"]] = 7
                    for unit in pair:
                        unit["point"] = (71, 50)
                self.assertIn("RI:P1:CHARGEBACK", ai.step(1318 if case == "timeout" else 1302))
                self.assertEqual(ai.duc.orders, [(1, (53, 50), pair)])
                self.assertTrue(all(unit[73] < 10 for unit in pair))
