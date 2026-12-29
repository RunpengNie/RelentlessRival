"""Small Direct Unit Control fixture. Sightings, build permissions and blocked paths are inputs."""

from math import dist


def obj(point, *types, player=1, cmd=4, hp=60, base=0, cooldown=0, reach=0, action=-1, gather=-1,
        speed=100, pierce=0, min_range=0, attack=0):
    return {"point": point, "types": types, "player": player, "cmd": cmd,
            "object-data-hitpoints": hp, "object-data-range": reach,
            3: 80 if cmd in (2, 10) else 70, 5: action, 6: -1, 7: -1, 13: speed, 16: 0, 19: 2,
            21: 0, 23: -1, 24: -1, 26: 0, 27: pierce, 28: attack, 32: 0, 35: 0, 49: 0,
            50: -1, 51: -1, 54: 2000, 55: cooldown, 60: -1, 61: 0, 62: min_range,
            71: gather, 72: -1, 73: 0, 81: base, 82: base, 90: 350}


def battlefield(ai, count=16):
    troops = [obj((20, 50), "cavalry-class", "knight-line", base=38) for _ in range(count)]
    ai.facts.update({"current-age": 2, "soldier-count": count, "closest-enemy": 2,
                     "enemies": {2}, "points": {"position-self": (20, 50)},
                     "objects": [*troops, obj((80, 50), "mill", 903, player=2, cmd=10)],
                     "explored": {(64, 50): 15}, "paths": {(64, 50): 44}})
    return troops


def forest_gap(ai, gate=796):
    vertical = gate in (796, 490)

    def at(depth, across=0):
        return (depth, 20 + across) if vertical else (20 + across, depth)

    ai.facts.update({"map-type 12": True, "unit-type-count villager": 12, "wood-amount": 140,
                     "points": {"position-self": at(20), "position-center": at(60)},
                     "paths": {at(28): 8, at(31): 11, at(34): 14},
                     "objects": [obj(at(21), "villager-class", cmd=3)],
                     "explored": {pt: 128 for pt in [at(28), at(34), *(at(31, i) for i in range(-6, 7))]},
                     "tiles": {at(31, -4): {915}, at(31, 4): {915}},
                     "sites": {(gate, at(31)), ("palisade-wall", at(31, -3)), ("palisade-wall", at(31, 3))}})
    return at


class Searches:
    def __init__(self, ai):
        self.ai = ai
        self.groups = {}
        self.target = None
        self.center = (0, 0)
        self.orders = []
        self.sites = []
        self.reset()

    def reset(self):
        self.lists = {"search-local": [], "search-remote": []}
        self.last = dict.fromkeys(self.lists, 0)
        self.near, self.far, self.command, self.action = -1, -1, -1, -1
        self.status, self.inactive = 2, False

    @staticmethod
    def point_keys(key):
        if key.startswith("array"):
            array, index = key.rsplit("_", 1)
            return key, f"{array}_{int(index) + 1}"
        if key.endswith(("_F", "_S")):
            return key, key[:-1] + ("W" if key.endswith("_F") else "G")
        if key.endswith("x"):
            return key, key[:-1] + "y"
        return key + "_x", key + "_y"

    def point(self, key):
        x, y = self.point_keys(key)
        return self.ai.state[x], self.ai.state[y]

    def store(self, key, point):
        x, y = self.point_keys(key)
        self.ai.state[x], self.ai.state[y] = point

    def arg(self, kind, value):
        return self.ai.value(value) if kind == "c:" else self.ai.state[value]

    def field(self, item, name):
        if name == 0:
            return id(item)
        if name == 1:
            return item[81]
        if name == 2:
            return next((t for t in item["types"] if isinstance(t, int) and 900 <= t < 970), -1)
        if name == 4:
            return item["cmd"]
        if name in (8, 9):
            return int(item["point"][name - 8])
        if name == 10:
            return item["object-data-hitpoints"]
        if name == 12:
            return item["object-data-range"]
        if name in (38, 39):
            return round(item["point"][name - 38] * 100)
        if name == 20:
            return item["player"]
        if name == 44:
            return round(dist(item["point"], self.center))
        if name in (45, 46, 80):
            return round(dist(item["point"], self.center) * 100)
        if name in (17, "object-data-garrisoned"):
            return item.get("garrisoned", 0)
        return item[name]

    def select(self, source, kind, index):
        i = self.arg(kind, index)
        if 0 <= i < len(self.lists[source]):
            self.target = self.lists[source][i]
            return True
        return False

    def find(self, source, unit, limit, resource=False, filtered=False):
        player = self.ai.facts["player-number"] if source == "search-local" else self.ai.state["sn-focus-player-number"]
        found = self.lists[source]
        previous = len(found)
        for obj in self.ai.facts.get("objects", []):
            if (not resource and obj["player"] != player) or (unit != -1 and unit not in obj["types"]):
                continue
            if obj.get("inactive", False) != (self.inactive if filtered else False):
                continue
            if obj.get(19, 2) != (self.status if filtered else 2):
                continue
            if self.command != -1 and obj["cmd"] != self.command:
                continue
            if self.action != -1 and obj[5] != self.action:
                continue
            distance = dist(obj["point"], self.center)
            if distance < self.near or (self.far >= 0 and distance > self.far):
                continue
            found.append(obj)
            limit -= 1
            if not limit:
                break
        self.last[source] = len(found) - previous

    def apply(self, op, a, compare):
        ai, facts = self.ai, self.ai.facts
        if op == "up-full-reset-search":
            self.reset()
        elif op == "up-reset-filters":
            self.near, self.far, self.command, self.action = -1, -1, -1, -1
            self.status, self.inactive = 2, False
        elif op == "up-reset-search":
            for source, flag in zip(self.lists, (a[1], a[3])):
                if ai.value(flag):
                    self.lists[source].clear()
                    self.last[source] = 0
        elif op == "up-find-player-flare":
            self.store(a[1], facts.get("flares", {}).get(ai.state["sn-focus-player-number"], (-1, -1)))
        elif op == "up-get-point":
            if a[0] in ("position-object", "position-curr-object") and self.target is not None:
                pt = tuple(int(v) for v in self.target["point"])
            else:
                pt = facts.get("points", {}).get(a[0], facts.get("point", (-1, -1)))
            self.store(a[1], pt)
        elif op in ("up-copy-point", "up-bound-point"):
            pt = self.point(a[1])
            if op == "up-bound-point":
                edge = facts.get("map-size", 120) - 1
                pt = tuple(max(0, min(v, edge)) for v in pt)
            self.store(a[0], pt)
        elif op == "up-bound-precise-point":
            edge = facts.get("map-size", 120) * 100 - 1
            self.store(a[0], tuple(max(0, min(v, edge)) for v in self.point(a[0])))
        elif op in ("up-add-point", "up-lerp-tiles", "up-cross-tiles", "up-lerp-percent"):
            p, q = self.point(a[0]), self.point(a[1])
            amount = self.arg(*a[2:])
            if op == "up-add-point":
                self.store(a[0], tuple(x + y * amount for x, y in zip(p, q)))
            elif op == "up-lerp-percent":
                self.store(a[0], tuple(round(x + (y - x) * amount / 100) for x, y in zip(p, q)))
            elif p != q:
                dx, dy = (y - x for x, y in zip(p, q))
                if op == "up-cross-tiles":
                    dx, dy = -dy, dx
                self.store(a[0], tuple(round(x + d * amount / dist(p, q)) for x, d in zip(p, (dx, dy))))
        elif op == "up-get-point-distance":
            ai.state[a[2]] = round(dist(self.point(a[0]), self.point(a[1])))
        elif op == "up-get-path-distance":
            ai.state[a[2]] = facts.get("paths", {}).get(self.point(a[0]), 65535)
        elif op == "up-set-target-point":
            self.center = self.point(a[0])
        elif op == "up-set-precise-target-point":
            self.center = tuple(ai.state[a[0] + axis] / 100 for axis in ("_x", "_y"))
        elif op == "up-filter-distance":
            self.near, self.far = self.arg(*a[:2]), self.arg(*a[2:])
        elif op == "up-filter-include":
            self.command = ai.value(a[0])
            self.action = ai.value(a[1])
        elif op == "up-filter-status":
            self.status, self.inactive = self.arg(*a[:2]), bool(self.arg(*a[2:]))
        elif op in ("up-find-local", "up-find-remote"):
            self.find(op.replace("up-find", "search"), self.arg(*a[:2]), self.arg(*a[2:]))
        elif op in ("up-find-status-local", "up-find-status-remote"):
            self.find(op.replace("up-find-status", "search"), self.arg(*a[:2]), self.arg(*a[2:]), filtered=True)
        elif op == "up-find-resource":
            self.find("search-remote", self.arg(*a[:2]), self.arg(*a[2:]), resource=True, filtered=True)
        elif op == "up-add-object-by-id":
            for o in facts.get("objects", ()):
                if id(o) == self.arg(*a[1:]):
                    self.lists[a[0]].append(o)
                    return True
            return False
        elif op == "up-set-target-by-id":
            for o in facts.get("objects", ()):
                if id(o) == self.arg(*a):
                    self.target = o
                    return True
            return False
        elif op == "up-set-target-object":
            self.select(*a)
        elif op == "up-get-object-data":
            ai.state[a[1]] = self.field(self.target, ai.value(a[0]))
        elif op == "up-clean-search":
            group, field = self.lists[a[0]], ai.value(a[1])
            if field == -1:
                group[:] = {id(o): o for o in group}.values()
            else:
                group.sort(key=lambda o: self.field(o, field), reverse=ai.value(a[2]) == 2)
        elif op == "up-remove-objects":
            group, field = self.lists[a[0]], ai.value(a[1])
            group[:] = [o for i, o in enumerate(group)
                        if not compare(i if field == -1 else self.field(o, field), *a[2:])]
        elif op == "up-get-search-state":
            counts = facts.get("search", (len(self.lists["search-local"]), len(self.lists["search-remote"])))
            first = ai.value(a[0])
            values = counts[0], self.last["search-local"], counts[1], self.last["search-remote"]
            for offset, value in enumerate(values):
                name = ai.goals.get(first + offset)
                if name:
                    ai.state[name] = value
        elif op == "up-create-group":
            start = 0 if a[0] == "0" else ai.state[a[0]]
            size = 40 if a[1] == "0" else ai.state[a[1]]
            self.groups[self.arg(*a[2:])] = self.lists["search-local"][start:start+size]
        elif op == "up-get-group-size":
            group = self.arg(*a[:2])
            ai.state[a[2]] = facts.get("reported-group-size", {}).get(group, len(self.groups.get(group, [])))
        elif op == "up-set-group":
            group = self.groups.get(self.arg(*a[1:]), [])
            live = {id(o) for o in facts.get("objects", [])}
            self.lists[a[0]] = [o for o in group if id(o) in live]
        elif op == "up-modify-group-flag":
            group = self.arg(*a[1:])
            for unit in self.groups.get(group, []):
                if unit["player"] != facts["player-number"]:
                    raise ValueError("Cannot change another player's group flag")
                unit[73] = group if ai.value(a[0]) else -2
        elif op == "up-reset-group":
            self.groups.pop(self.arg(*a), None)
        elif op in ("up-target-point", "up-target-objects"):
            if op == "up-target-objects" and a[0] == "0":
                targets = self.lists["search-remote"]
                for index, enemy in enumerate(targets):
                    group = self.lists["search-local"][index::len(targets)]
                    if group:
                        self.orders.append((ai.value(a[1]), enemy["point"], group))
                return False
            target = self.target["point"] if op == "up-target-objects" else (
                self.center if a[0] == "0" else self.point(a[0]))
            self.orders.append((ai.value(a[1]), target, self.lists["search-local"].copy()))
            return False
        elif op == "up-build-line":
            self.sites.append((self.arg(*a[2:]), self.point(a[0]), self.point(a[1])))
            return False
        else:
            return False
        return True
