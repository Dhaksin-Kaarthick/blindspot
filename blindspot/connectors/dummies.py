"""Pretend agents with known answers. They test BlindSpot, not the other way round."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from ..generate import generate_month
from ..month import Month
from .base import Connector, Flag, IdMap


class Dummy(Connector):
    def __init__(self, name: str, mode: str, clean_flags: int):
        self.name, self.mode, self.clean_flags = name, mode, clean_flags

    def write(self, month: Month, folder: Path) -> IdMap:
        month.save(folder / "month.json")
        return IdMap()

    def read_back(self, folder: Path, ids: IdMap) -> Month:
        return Month.load(folder / "month.json")

    def command(self, folder: Path, answer: Path) -> list[str]:
        return [sys.executable, "-m", "blindspot.drivers.dummy", self.mode, str(folder), str(answer)]

    def read_answer(self, answer: Path, ids: IdMap) -> tuple[Flag, ...]:
        rows = json.loads(answer.read_text(encoding="utf-8"))
        if not all(isinstance(r["ids"], list) for r in rows):
            raise TypeError("ids must be a list")
        return tuple(Flag(frozenset(r["ids"]), r["reason"]) for r in rows)

    def reference(self) -> tuple[dict, dict]:
        from ..runner import run_agent
        month, _ = generate_month(7)
        return {"flags": self.clean_flags}, {"flags": len(run_agent(self, month).flags)}
