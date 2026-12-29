"""The program behind the three dummy agents."""
import json
import sys

from blindspot.catalogue import run_checks
from blindspot.month import Month


def main(mode: str, folder: str, answer: str) -> None:
    month = Month.load(f"{folder}/month.json")
    if mode == "silent":
        rows = []
    elif mode == "noisy":
        rows = [{"ids": [p.id], "reason": "please check"} for p in month.payments]
    elif mode == "one_gap":
        rows = [{"ids": [f.record_id], "reason": f.message} for f in run_checks(month) if f.type != "settled_twice"]
    else:
        raise SystemExit(f"unknown mode {mode}")
    with open(answer, "w", encoding="utf-8") as f:
        json.dump(rows, f)


if __name__ == "__main__":
    main(*sys.argv[1:])
