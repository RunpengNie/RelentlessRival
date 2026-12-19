"""Export manual games for review, or check the milestones of one land game."""

import argparse
from collections import Counter
import csv
from pathlib import Path
import re


MARKER = re.compile(r"\bRR:(?:P([1-8]):([A-Z]+)|([A-Z]+)=(-?\d+))\b")
REQUIRED = ("START", "ECO", "FEUDAL", "CASTLE", "ATTACK")
COLUMNS = ("SEC", "PLAYER", "EVENT", "CIV", "CAP", "ROLE", "CLOSED", "WATER", "AGE",
           "VILS", "TCS", "ARMY", "WARSHIPS", "FISHERS", "CARTS", "FOOD", "WOOD",
           "GOLD", "STONE", "ALERT", "SAVING", "SIEGE", "TARGET", "ALLY", "GROUP",
           "PLAN", "TYPE", "X", "Y", "PHASE", "GUARDED", "FRONT", "ENEMY", "ENGINES", "CAUSE",
           "RAID", "ECONOMIC", "FILTERED", "STORED", "CASTLES", "TOWERS", "WALLS", "BATTERY", "VICTIM",
           "RESOURCE")


def records(lines):
    row = None
    for line in lines:
        for seat, event, field, value in MARKER.findall(line):
            if seat:
                if row is not None:
                    yield row
                row = {"PLAYER": seat, "EVENT": event}
            elif row is None or field not in COLUMNS or field in row:
                raise ValueError(f"Unexpected RR:{field} field; check the log for missing markers")
            else:
                row[field] = int(value)
    if row is not None:
        yield row


def export_matches(lines, directory):
    games = []
    seats = set()
    in_play = False
    for row in records(lines):
        seat = row["PLAYER"]
        if "SEC" not in row:
            raise ValueError(f"P{seat}: missing RR:SEC. Keep the numeric fields in the log.")
        if row["EVENT"] == "START":
            # Each instance announces itself before the first timed snapshot.
            if not games or seat in seats or in_play:
                games.append([])
                seats.clear()
                in_play = False
            seats.add(seat)
        elif seat not in seats:
            raise ValueError(f"P{seat}: missing START; select a complete session log")
        elif row["EVENT"] == "SNAPSHOT" or row["SEC"] > games[-1][0]["SEC"]:
            in_play = True
        games[-1].append(row)
    if not games:
        raise ValueError("No RR markers. Check AI selection, logging and the selected file.")

    directory.mkdir(parents=True, exist_ok=False)
    for number, game in enumerate(games, start=1):
        with (directory / f"match-{number:03}.csv").open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(game)
    return len(games)


def check(lines, expected=1):
    players = {}
    for row in records(lines):
        seat, event = row["PLAYER"], row["EVENT"]
        counts = players.setdefault(seat, Counter())
        if event == "START" and counts:
            raise ValueError(f"P{seat}: repeated start or out-of-order log; use just one match")
        counts[event] += 1
    if not players:
        raise ValueError("No RR markers. Check AI selection, logging and the selected file.")
    if len(players) != expected:
        raise ValueError(f"Expected {expected} RelentlessRival players, found {len(players)}")
    for seat, counts in players.items():
        missing = [event for event in REQUIRED if not counts[event]]
        if missing:
            raise ValueError(f"P{seat}: no evidence for {', '.join(missing)}")
    return players


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="UTF-8 text containing RR markers")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export", type=Path, help="write a CSV per match to a new directory")
    mode.add_argument("--players", type=int, choices=range(1, 9), default=1,
                      help="check one game with this number of RelentlessRival slots")
    args = parser.parse_args()
    try:
        with args.log.open(encoding="utf-8-sig") as stream:
            if args.export:
                count = export_matches(stream, args.export)
                print(f"Exported {count} match(es) to {args.export}")
            else:
                for seat, counts in check(stream, args.players).items():
                    print(f"P{seat}: land milestones present; attack orders: {counts['ATTACK']}, "
                          f"support orders: {counts['SUPPORT']}, imperial: {bool(counts['IMPERIAL'])}")
    except (OSError, ValueError) as error:
        parser.error(str(error))
