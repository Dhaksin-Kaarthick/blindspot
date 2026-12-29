"""Shared parts for agents we did not write: where they live, how to start them, how to read ids back."""
from __future__ import annotations

import csv
import json
import re
import sys
import tempfile
from pathlib import Path

from .base import Connector, Flag, IdMap

ROOT = Path(__file__).resolve().parents[2]


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class External(Connector):
    """The driver runs inside the agent's own environment: driver.py <repo> <folder|reference> <answer>"""
    expected: dict  # the agent's own published or measured numbers on its own sample
    token: re.Pattern[str]  # what one of its ids looks like inside free text

    @property
    def home(self) -> Path:
        return ROOT / "agents" / self.name

    def _program(self, what: str, answer: Path) -> list[str]:
        python = self.home / "venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        return [str(python), str(ROOT / "private" / f"driver_{self.name}.py"), str(self.home / "repo"), what, str(answer)]

    def command(self, folder: Path, answer: Path) -> list[str]:
        return self._program(str(folder), answer)

    def reference(self) -> tuple[dict, dict]:
        from ..runner import start
        with tempfile.TemporaryDirectory(prefix="blindspot_") as tmp:
            answer = Path(tmp) / "answer.json"
            if why := start(self._program("reference", answer), Path(tmp), 60):
                raise RuntimeError(why)
            return self.expected, json.loads(answer.read_text(encoding="utf-8"))

    def ids_in(self, text: str, ids: IdMap) -> frozenset[str]:
        """Month ids for every agent id mentioned, ignoring any that do not exist."""
        return frozenset(i for native in self.token.findall(text) for i in ids.month_ids(native))

    def read_answer(self, answer: Path, ids: IdMap) -> tuple[Flag, ...]:
        rows = json.loads(answer.read_text(encoding="utf-8"))
        return tuple(Flag(self.ids_in(json.dumps(r["about"]), ids), r["reason"]) for r in rows if r["flagged"])

    def read_notes(self, answer: Path, ids: IdMap) -> dict[str, str]:
        rows = json.loads(answer.read_text(encoding="utf-8"))
        return {i: r["reason"] for r in rows if not r["flagged"] for i in self.ids_in(json.dumps(r["about"]), ids)}
