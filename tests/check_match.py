"""Check one manually started DE land game. Read only RR markers, never infer a winner."""

import argparse
from collections import Counter
from pathlib import Path
import re


MARKER = re.compile(r"\bRR:P([1-8]):([A-Z]+)\b")
REQUIRED = ("START", "ECO", "FEUDAL", "CASTLE", "ATTACK")


def check(lines, expected=1):
    players = {}
    for line in lines:
        for seat, event in MARKER.findall(line):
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
    parser.add_argument("log", type=Path, help="UTF-8 text with RR markers from one game")
    parser.add_argument("--players", type=int, choices=range(1, 9), default=1,
                        help="number of RelentlessRival slots, not total players")
    args = parser.parse_args()
    try:
        with args.log.open(encoding="utf-8-sig") as stream:
            report = check(stream, args.players)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    for seat, counts in report.items():
        print(f"P{seat}: land milestones present; attack orders: {counts['ATTACK']}, "
              f"support orders: {counts['SUPPORT']}, imperial: {bool(counts['IMPERIAL'])}")
