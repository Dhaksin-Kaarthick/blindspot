"""Synthetic months that tie out to the paisa, plus honest cases that look like errors."""
from __future__ import annotations

import string
from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta
from random import Random

from .month import BankLine, Line, Month, Order, Payment, RateCard, Refund, Settlement, gst_on

LOOKALIKES = frozenset({"two_partial_refunds", "recent_settlement", "on_hold",
                        "one_rupee_difference", "same_amount_same_day"})
DEFAULT_RATES = RateCard(bps={"upi": 0, "card": 200, "wallet": 180}, flat={"netbanking": 1500})
AS_OF = date(2026, 8, 31)
METHODS = {"upi": 70, "card": 15, "netbanking": 8, "wallet": 7}
NARRATIONS = ("NEFT CR:{utr}/RAZORPAY SOFTWARE/SETTLEMENT", "NEFT-{utr}-RAZORPAY SOFTWARE-SETTLEMENT",
              "NEFT CR {utr} RAZORPAY SOFTWARE SETTLEMENT")


def new_id(prefix: str, rng: Random) -> str:
    return prefix + "".join(rng.choices(string.ascii_letters + string.digits, k=14))


def new_utr(rng: Random) -> str:
    return "".join(rng.choices(string.ascii_lowercase + string.digits, k=15)) + rng.choice(string.digits)


def settle_date(captured_on: date) -> date:
    day, left = captured_on, 2
    while left:
        day += timedelta(days=1)
        left -= day.weekday() != 6
    return day


def payment_line(payment_id: str, settlement_id: str, gross: int, method: str, rates: RateCard) -> Line:
    fee = rates.fee(gross, method)
    gst = gst_on(fee)
    return Line(payment_id, settlement_id, payment_id, "payment", gross, fee, gst, gross - fee - gst)


def refund_line(line_id: str, settlement_id: str, payment_id: str, amount: int) -> Line:
    return Line(line_id, settlement_id, payment_id, "refund", -amount, 0, 0, -amount)


def generate_month(seed: int, *, payments: int = 214, batching: str = "daily", rates: RateCard = DEFAULT_RATES,
                   lookalikes: frozenset[str] = LOOKALIKES) -> tuple[Month, dict[str, frozenset[str]]]:
    if batching not in ("daily", "single"):
        raise ValueError(f"unknown batching {batching!r}")
    rng = Random(seed)
    looks: dict[str, frozenset[str]] = {}

    pays = []
    days = sorted(rng.randint(1, 28) for _ in range(payments))
    if days:
        days[-1] = 28  # so the last settlement is always recent
    for day in days:
        low, high = rng.choices([(5_000, 50_000), (50_000, 300_000), (300_000, 2_500_000)], [40, 45, 15])[0]
        pays.append(Payment(new_id("pay_", rng), new_id("order_", rng), rng.randint(low, high),
                            rng.choices(list(METHODS), list(METHODS.values()))[0], "captured", date(2026, 8, day)))
    if "same_amount_same_day" in lookalikes and payments >= 3:
        i = rng.randrange(payments - 2)
        pays[i + 1] = replace(pays[i + 1], amount=pays[i].amount, method=pays[i].method, captured_on=pays[i].captured_on)
        looks["same_amount_same_day"] = frozenset({pays[i].id, pays[i + 1].id})

    refunded = {p.id: [round(p.amount * rng.uniform(.2, .7))] for p in pays if rng.random() < .05}
    if "two_partial_refunds" in lookalikes and pays:
        p = rng.choice(pays)
        refunded[p.id] = [p.amount // 5, p.amount * 3 // 10]
        looks["two_partial_refunds"] = frozenset({p.id})

    groups: dict[object, list[Payment]] = defaultdict(list)
    for p in pays:
        groups[settle_date(p.captured_on) if batching == "daily" else p.id].append(p)

    settlements, lines, refunds, bank = [], [], [], []
    for group in groups.values():
        s = Settlement(new_id("setl_", rng), new_utr(rng), settle_date(group[0].captured_on), "settled")
        settlements.append(s)
        for p in group:
            lines.append(payment_line(p.id, s.id, p.amount, p.method, rates))
            for amount in refunded.get(p.id, ()):
                r = Refund(new_id("rfnd_", rng), p.id, amount, p.captured_on + timedelta(days=1))
                refunds.append(r)
                lines.append(refund_line(r.id, s.id, p.id, amount))
        net = sum(l.net for l in lines if l.settlement_id == s.id)
        bank.append(BankLine(new_id("bnk_", rng), net, rng.choice(NARRATIONS).format(utr=s.utr), s.settled_on))

    # Settlement i and bank line i belong together until lines are removed below.
    free = list(range(len(settlements)))
    drop = set()

    def ids(i):
        return frozenset({settlements[i].id} | {l.payment_id for l in lines if l.settlement_id == settlements[i].id})

    if "recent_settlement" in lookalikes and free:
        i = free.pop()
        drop.add(i)
        looks["recent_settlement"] = ids(i)
    if "on_hold" in lookalikes and free:
        i = free.pop(rng.randrange(len(free)))
        drop.add(i)
        settlements[i] = replace(settlements[i], status="on_hold")
        looks["on_hold"] = ids(i)
    if "one_rupee_difference" in lookalikes and free:
        i = free.pop(rng.randrange(len(free)))
        bank[i] = replace(bank[i], amount=bank[i].amount + rng.choice([-100, -50, -1, 1, 50, 100]))
        looks["one_rupee_difference"] = ids(i)
    bank = [b for i, b in enumerate(bank) if i not in drop]

    orders = tuple(Order(p.order_id, p.amount, "partially_refunded" if p.id in refunded else "paid", p.captured_on)
                   for p in pays)
    return Month(AS_OF, orders, tuple(pays), tuple(refunds), tuple(settlements), tuple(lines), tuple(bank), rates), looks
