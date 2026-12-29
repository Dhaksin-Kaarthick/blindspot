"""Choosing where to hide errors, and how many can share one run."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from random import Random

from .catalogue import CATALOGUE, Planted, View, run_checks
from .month import Month

MIN_AMOUNT = 50_000
MIN_FEE_FOR_GST = 1_000
MIN_AGE_DAYS = 10


@dataclass(frozen=True)
class Round:
    """One copy of the month, with errors that cannot be mistaken for each other."""
    month: Month
    planted: tuple[Planted, ...]
    base: Month
    recipes: tuple[tuple[str, str, str | None, float], ...]  # type, payment, other settlement, seed

    def alone(self) -> list[Round]:
        """The same errors again, one per copy."""
        out = []
        for key, payment, other, seed in self.recipes:
            month, error = CATALOGUE[key].plant(self.base, payment, Random(seed), other_settlement=other)
            out.append(Round(month, (error,), self.base, ((key, payment, other, seed),)))
        return out


def _targets(month: Month, avoid: frozenset[str]) -> dict[str, str]:
    """Ordinary, settled, untouched payments -> their settlement."""
    view, out = View(month), {}
    for s in month.settlements:
        bank = month.bank_for(s)
        if (s.status != "settled" or (month.as_of - s.settled_on).days <= MIN_AGE_DAYS or len(bank) != 1
                or bank[0].amount != month.net(s.id) or view.around_settlement(s) & avoid):
            continue
        for line in month.lines_of(s.id):
            p = view.payments.get(line.payment_id)
            if (p and line.kind == "payment" and p.status == "captured" and p.amount >= MIN_AMOUNT
                    and line.gross == p.amount and len(view.paid[p.id]) == 1 and not view.refunded[p.id]):
                out[p.id] = s.id
    return out


def plan_rounds(month: Month, avoid: frozenset[str], types: Iterable[str], rng: Random,
                per_type: int = 3) -> list[Round]:
    """Hide `per_type` of each error. A small month gets fewer; it never fails."""
    already_wrong = frozenset(i for f in run_checks(month) for i in f.related)
    targets = _targets(month, avoid | already_wrong)
    fees = {l.payment_id: l.fee for l in month.lines if l.kind == "payment"}
    amounts = {p.id: p.amount for p in month.payments}
    shared = len(set(targets.values())) < len(targets)
    # A doubled full refund must leave its settlement well above zero.
    roomy = {p for p, s in targets.items() if not shared or month.net(s) > 3 * amounts[p]}
    waiting = [t for _ in range(per_type) for t in types]
    used_payments: set[str] = set()
    used_homes: set[tuple[str, str]] = set()
    rounds: list[Round] = []
    while waiting:
        now, planted, recipes, busy, later = month, [], [], set(), []
        for key in waiting:
            free = [p for p, s in targets.items() if s not in busy and p not in used_payments and (key, s) not in used_homes
                    and (key != "gst_wrong" or fees[p] >= MIN_FEE_FOR_GST)
                    and (key != "refund_twice" or p in roomy)]
            if not free:
                later.append(key)
                continue
            payment = rng.choice(free)
            home, other = targets[payment], None
            if key == "settled_twice" and shared:
                homes = sorted({s for s in targets.values() if s != home and s not in busy})
                if not homes:
                    later.append(key)
                    continue
                other = rng.choice(homes)
            seed = rng.random()
            now, error = CATALOGUE[key].plant(now, payment, Random(seed), other_settlement=other)
            planted.append(error)
            recipes.append((key, payment, other, seed))
            busy |= {home, other}
            used_payments.add(payment)
            if error.record_id == home:
                used_homes.add((key, home))
        if not planted:
            break
        rounds.append(Round(now, tuple(planted), month, tuple(recipes)))
        waiting = later
    return rounds
