"""One standard form for a month of records. All money is whole paise."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, fields
from datetime import date
from functools import cached_property
from pathlib import Path


@dataclass(frozen=True)
class Order:
    id: str
    amount: int
    status: str  # paid | failed | partially_refunded | refunded
    created_on: date


@dataclass(frozen=True)
class Payment:
    id: str
    order_id: str
    amount: int
    method: str
    status: str  # captured | failed
    captured_on: date


@dataclass(frozen=True)
class Refund:
    """A refund the merchant itself recorded."""
    id: str
    payment_id: str
    amount: int
    created_on: date


@dataclass(frozen=True)
class Settlement:
    id: str
    utr: str
    settled_on: date
    status: str  # settled | on_hold


@dataclass(frozen=True)
class Line:
    """One row inside a settlement. Refund rows have gross == net == -amount."""
    id: str
    settlement_id: str
    payment_id: str
    kind: str  # payment | refund
    gross: int
    fee: int
    gst: int
    net: int


@dataclass(frozen=True)
class BankLine:
    id: str
    amount: int
    narration: str
    posted_on: date


@dataclass(frozen=True)
class RateCard:
    """Agreed fee per payment method: basis points plus a flat amount in paise."""
    bps: dict[str, int]
    flat: dict[str, int]

    def knows(self, method: str) -> bool:
        return method in self.bps or method in self.flat

    def fee(self, amount: int, method: str) -> int:
        return (amount * self.bps.get(method, 0) + 5000) // 10000 + self.flat.get(method, 0)


def gst_on(fee: int) -> int:
    return (fee * 18 + 50) // 100


def rupees(paise: int) -> str:
    whole, part = divmod(abs(paise), 100)
    head, tail = str(whole)[:-3], str(whole)[-3:]
    while head:
        head, tail = head[:-2], f"{head[-2:]},{tail}"
    return f"{'-' if paise < 0 else ''}₹{tail}.{part:02d}"


_RECORDS = {"orders": Order, "payments": Payment, "refunds": Refund,
            "settlements": Settlement, "lines": Line, "bank": BankLine}


@dataclass(frozen=True)
class Month:
    as_of: date
    orders: tuple[Order, ...]
    payments: tuple[Payment, ...]
    refunds: tuple[Refund, ...] | None  # None: the source has no refund list
    settlements: tuple[Settlement, ...]
    lines: tuple[Line, ...]
    bank: tuple[BankLine, ...]
    rates: RateCard | None  # None: the agreed fee is not known

    @cached_property
    def _lines_by_settlement(self) -> dict[str, tuple[Line, ...]]:
        out: dict[str, list[Line]] = defaultdict(list)
        for line in self.lines:
            out[line.settlement_id].append(line)
        return {k: tuple(v) for k, v in out.items()}

    @cached_property
    def _bank_by_settlement(self) -> dict[str, tuple[BankLine, ...]]:
        text = [(b, b.narration.casefold()) for b in self.bank]
        return {s.id: tuple(b for b, words in text if s.utr and s.utr.casefold() in words) for s in self.settlements}

    def lines_of(self, settlement_id: str) -> tuple[Line, ...]:
        return self._lines_by_settlement.get(settlement_id, ())

    def net(self, settlement_id: str) -> int:
        return sum(line.net for line in self.lines_of(settlement_id))

    def bank_for(self, settlement: Settlement) -> tuple[BankLine, ...]:
        return self._bank_by_settlement[settlement.id]

    def save(self, path: Path | str) -> None:
        data = {name: None if (rows := getattr(self, name)) is None else [asdict(r) for r in rows] for name in _RECORDS}
        data |= {"as_of": self.as_of, "rates": self.rates and asdict(self.rates)}
        Path(path).write_text(json.dumps(data, default=str, indent=1), encoding="utf-8")

    @classmethod
    def load(cls, path: Path | str) -> Month:
        return cls.from_data(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def from_data(cls, data: dict) -> Month:
        def build(kind, row):
            dates = {f.name for f in fields(kind) if f.name.endswith("_on")}
            return kind(**{k: date.fromisoformat(v) if k in dates else v for k, v in row.items()})

        rows = {name: None if data[name] is None else tuple(build(kind, r) for r in data[name])
                for name, kind in _RECORDS.items()}
        return cls(as_of=date.fromisoformat(data["as_of"]), rates=data["rates"] and RateCard(**data["rates"]), **rows)
