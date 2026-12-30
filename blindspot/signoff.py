"""Fixed rules for the month-end decision. No AI, no scores, no estimates."""
from __future__ import annotations

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass

from .catalogue import CATALOGUE, MONTH_ONLY, Finding, payments_touched, run_checks
from .connectors.base import AgentRun, Flag
from .month import Month
from .scorer import TypeRow


@dataclass(frozen=True)
class OpenItem:
    id: str
    source: str  # blindspot | agent
    type: str
    record_id: str
    amount: int
    message: str
    agent_missed: bool | None  # None: this agent could not be judged
    resolution: str | None
    agent_said: str | None = None


def _item_id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]


def _amounts(month: Month) -> dict[str, int]:
    """What each record is worth, for things only the agent flagged."""
    return ({l.id: abs(l.gross) for l in month.lines} | {b.id: b.amount for b in month.bank}
            | {o.id: o.amount for o in month.orders} | {p.id: p.amount for p in month.payments}
            | {s.id: month.net(s.id) for s in month.settlements})


class _Names:
    """Works out what a flag is about: the payments it names, or else the settlements."""

    def __init__(self, month: Month):
        self.payment_of = {p.order_id: p.id for p in month.payments} | {p.id: p.id for p in month.payments}
        self.payment_of |= {r.id: r.payment_id for r in month.refunds or ()} | {l.id: l.payment_id for l in month.lines}
        self.home_of = {b.id: s.id for s in month.settlements for b in month.bank_for(s)} | {s.id: s.id for s in month.settlements}
        inside = {s.id: {l.payment_id for l in month.lines_of(s.id)} for s in month.settlements}
        self.only_payment = {home: next(iter(p)) for home, p in inside.items() if len(p) == 1}

    def about(self, flag: Flag) -> set[str]:
        payments = {self.payment_of[i] for i in flag.record_ids if i in self.payment_of}
        homes = {self.home_of[i] for i in flag.record_ids if i in self.home_of}
        return payments or homes or set(flag.record_ids) or {""}

    def same(self, subject: str, finding: Finding) -> bool:
        """A settlement holding one payment and that payment are the same thing to an agent."""
        return (subject == finding.record_id or self.only_payment.get(subject) == finding.record_id
                or self.only_payment.get(finding.record_id) == subject)


def _join(reasons: Iterable[str]) -> str:
    return "; ".join(dict.fromkeys(reasons))


def open_items(month: Month, clean: AgentRun, rows: list[TypeRow], *, judged: bool = True) -> list[OpenItem]:
    """Our findings plus everything the agent raised. Nothing the agent said is ever dropped."""
    names, findings, worth = _Names(month), run_checks(month), _amounts(month)
    said: dict[tuple[str, str], list[str]] = {}
    unexplained: dict[str, list[str]] = {}
    for flag in clean.flags:
        for subject in sorted(names.about(flag)):
            matches = [f for f in findings if names.same(subject, f)]
            for f in matches:
                said.setdefault((f.type, f.record_id), []).append(flag.reason)
            if not matches:
                unexplained.setdefault(subject, []).append(flag.reason)
    items = []
    for f in findings:
        words = said.get((f.type, f.record_id))
        items.append(OpenItem(_item_id("blindspot", f.type, f.record_id), "blindspot", f.type, f.record_id, f.amount,
                              f.message, not words if judged else None, None, _join(words) if words else None))
    items += [OpenItem(_item_id("agent", "agent_flag", record), "agent", "agent_flag", record, worth.get(record, 0),
                       _join(reasons), False, None) for record, reasons in unexplained.items()]
    blind = {r.type for r in rows if r.status == "blind"}
    return sorted(items, key=lambda i: (not i.agent_missed, i.type not in blind, -i.amount, i.id))


def decide(*, gate_passed: bool, clean_halted: bool, items: list[OpenItem], gaps: list[str]) -> str:
    if not gate_passed or clean_halted:
        return "CAN'T SAY"
    if any(i.resolution is None for i in items):
        return "DON'T SIGN"
    return "SIGN, WITH LIMITS" if gaps else "SIGN"


def trace(month: Month) -> tuple[frozenset[str], frozenset[str]]:
    """(payments that can be followed to the bank, payments caught up in one of our findings)."""
    banked = {s.id for s in month.settlements if month.bank_for(s)}
    traced = frozenset(l.payment_id for l in month.lines if l.kind == "payment" and l.settlement_id in banked)
    return traced, payments_touched(month, frozenset(f.record_id for f in run_checks(month)))


def match_rates(month: Month, clean: AgentRun) -> tuple[float, float]:
    """(as the agent claims it, after our checks), as shares of all payments."""
    total = len(month.payments)
    flagged = payments_touched(month, frozenset(i for f in clean.flags for i in f.record_ids))
    traced, wrong = trace(month)
    claimed = {p.id for p in month.payments} - flagged
    return len(claimed) / total, len((claimed & traced) - wrong) / total


TITLES = {key: kind.title for key, kind in (CATALOGUE | MONTH_ONLY).items()} | {"agent_flag": "Reported by the agent"}
