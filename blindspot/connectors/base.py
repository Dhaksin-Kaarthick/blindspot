"""What BlindSpot needs from the thin layer around each agent it tests."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from ..generate import DEFAULT_RATES
from ..month import Month, RateCard


@dataclass(frozen=True)
class Flag:
    """Something the agent reported. Ids are the month's, never the agent's own."""
    record_ids: frozenset[str]
    reason: str


@dataclass(frozen=True)
class AgentRun:
    flags: tuple[Flag, ...]
    halted: str | None
    seconds: float
    notes: dict[str, str] = field(default_factory=dict)  # what it said about records it did not flag


class IdMap:
    """Month ids <-> the ids written into the agent's own files."""

    def __init__(self, as_of: date | None = None) -> None:
        self.as_of = as_of  # "today" for the month; the agent's files do not carry it
        self._native: dict[str, str] = {}
        self._month: dict[str, set[str]] = defaultdict(set)

    def add(self, month_id: str, native_id: str) -> None:
        self._native[month_id] = native_id
        self._month[native_id].add(month_id)

    def alias(self, month_id: str, native_id: str) -> None:
        """A second name the agent may use for the same record."""
        self._month[native_id].add(month_id)

    def native(self, month_id: str) -> str:
        return self._native[month_id]

    def month_ids(self, native_id: str) -> frozenset[str]:
        return frozenset(self._month.get(native_id, ()))

    def one(self, native_id: str) -> str:
        [month_id] = self._month[native_id]
        return month_id


class Connector:
    name: str
    batching: str = "daily"
    rates: RateCard = DEFAULT_RATES
    cannot_show: frozenset[str] = frozenset()  # error types and look-alikes these files cannot express

    def write(self, month: Month, folder: Path) -> IdMap:
        """Write the month as the agent's own input files."""
        raise NotImplementedError

    def read_back(self, folder: Path, ids: IdMap) -> Month:
        """Rebuild a month from only those files. Proves nothing needed was lost."""
        raise NotImplementedError

    def command(self, folder: Path, answer: Path) -> list[str]:
        raise NotImplementedError

    def read_answer(self, answer: Path, ids: IdMap) -> tuple[Flag, ...]:
        raise NotImplementedError

    def read_notes(self, answer: Path, ids: IdMap) -> dict[str, str]:
        return {}

    def reference(self) -> tuple[dict, dict]:
        """(expected, measured) numbers for the agent on its own sample data."""
        raise NotImplementedError
