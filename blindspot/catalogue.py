"""The error types BlindSpot knows: ten it can also hide in a copy to test an agent, and five it only checks for."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import timedelta
from functools import cached_property
from random import Random

from .generate import new_id, new_utr, refund_line
from .month import BankLine, Line, Month, Payment, Refund, Settlement, gst_on, rupees

WAIT_BANK_DAYS = 4
WAIT_SETTLE_DAYS = 7
ROUNDING = 100
FEE_ROUNDING = 2
PAID = frozenset({"paid", "partially_refunded", "refunded"})  # order statuses that say money came in


@dataclass(frozen=True)
class Finding:
    type: str
    record_id: str
    related: frozenset[str]
    amount: int  # paise at stake
    message: str


@dataclass(frozen=True)
class Planted:
    type: str
    record_id: str
    related: frozenset[str]
    amount: int


@dataclass(frozen=True)
class MonthCheck:
    """An error we look for in the real month."""
    key: str
    title: str
    check: Callable[[Month], list[Finding]]


@dataclass(frozen=True)
class ErrorType(MonthCheck):
    """An error we can also hide in a copy, to see if an agent finds it."""
    plant: Callable[..., tuple[Month, Planted]]


class View:
    """A month indexed by payment, with the ids tied to each record."""

    def __init__(self, month: Month):
        self.month = month
        self.settlements = {s.id: s for s in month.settlements}
        self.payments = {p.id: p for p in month.payments}
        self.paid: dict[str, list[Line]] = defaultdict(list)
        self.refunded: dict[str, list[Line]] = defaultdict(list)
        for line in month.lines:
            (self.paid if line.kind == "payment" else self.refunded)[line.payment_id].append(line)

    @cached_property
    def listed_refunds(self) -> dict[str, int]:
        out: dict[str, int] = defaultdict(int)
        for r in self.month.refunds or ():
            out[r.payment_id] += r.amount
        return out

    @cached_property
    def payments_of(self) -> dict[str, list[Payment]]:
        out: dict[str, list[Payment]] = defaultdict(list)
        for p in self.month.payments:
            out[p.order_id].append(p)
        return out

    def given_back(self, payment_id: str) -> int:
        """Refunds can be on the merchant's list before they are deducted, or deducted when there is no list."""
        return max(self.listed_refunds[payment_id], -sum(l.gross for l in self.refunded[payment_id]))

    def around_settlement(self, s: Settlement) -> frozenset[str]:
        lines = self.month.lines_of(s.id)
        orders = {self.payments[l.payment_id].order_id for l in lines if l.payment_id in self.payments}
        return frozenset({s.id} | orders | {l.id for l in lines} | {l.payment_id for l in lines}
                         | {b.id for b in self.month.bank_for(s)})

    def around_payment(self, payment_id: str) -> frozenset[str]:
        lines = self.paid[payment_id] + self.refunded[payment_id]
        p = self.payments.get(payment_id)  # None: the payment is from outside this month
        homes = [self.settlements[l.settlement_id] for l in lines if l.settlement_id in self.settlements]
        return frozenset({payment_id} | ({p.order_id} if p else set()) | {l.id for l in lines} | {s.id for s in homes}
                         | {b.id for s in homes for b in self.month.bank_for(s)})


Hit = tuple[str, frozenset[str], int, str]


def _fee_too_high(v: View) -> Iterator[Hit]:
    if v.month.rates is None:
        return
    for l in v.month.lines:
        p = v.payments.get(l.payment_id)
        if l.kind != "payment" or p is None or not v.month.rates.knows(p.method):
            continue  # gaps() says so
        agreed = v.month.rates.fee(l.gross, p.method)
        if l.fee > agreed + FEE_ROUNDING:
            excess = l.fee - agreed + gst_on(l.fee) - gst_on(agreed)
            yield p.id, v.around_payment(p.id), excess, f"Fee is {rupees(l.fee)}, but the agreed rate gives {rupees(agreed)}"


def _gst_wrong(v: View) -> Iterator[Hit]:
    for l in v.month.lines:
        right = gst_on(l.fee)
        if l.kind == "payment" and abs(l.gst - right) > FEE_ROUNDING:
            yield l.payment_id, v.around_payment(l.payment_id), abs(l.gst - right), \
                f"GST on the fee is {rupees(l.gst)}, but 18% gives {rupees(right)}"


def _bank_missing(v: View) -> Iterator[Hit]:
    for s in v.month.settlements:
        late = (v.month.as_of - s.settled_on).days > WAIT_BANK_DAYS
        net = v.month.net(s.id)
        if s.status != "on_hold" and late and s.utr and net > 0 and not v.month.bank_for(s):
            yield s.id, v.around_settlement(s), net, f"{rupees(net)} was settled on {s.settled_on} but never reached the bank"


def _bank_totals(v: View) -> Iterator[tuple[Settlement, int, int, int]]:
    for s in v.month.settlements:
        if rows := v.month.bank_for(s):
            yield s, len(rows), sum(b.amount for b in rows), v.month.net(s.id)


def _bank_short(v: View) -> Iterator[Hit]:
    for s, _, got, net in _bank_totals(v):
        if got < net - ROUNDING:
            yield s.id, v.around_settlement(s), net - got, f"The bank received {rupees(got)} of {rupees(net)}"


def _bank_twice(v: View) -> Iterator[Hit]:
    for s, count, got, net in _bank_totals(v):
        if count > 1 and got > net + ROUNDING:
            yield s.id, v.around_settlement(s), got - net, f"The bank credited {rupees(got)} for a {rupees(net)} settlement"


def _failed_settled(v: View) -> Iterator[Hit]:
    for p in v.month.payments:
        if p.status == "failed" and v.paid[p.id]:
            gross = sum(l.gross for l in v.paid[p.id])
            yield p.id, v.around_payment(p.id), gross, f"Payment failed but {rupees(gross)} was settled"


def _never_settled(v: View) -> Iterator[Hit]:
    for p in v.month.payments:
        if v.listed_refunds[p.id] >= p.amount:
            continue  # given back in full before it could settle
        if p.status == "captured" and not v.paid[p.id] and (v.month.as_of - p.captured_on).days > WAIT_SETTLE_DAYS:
            yield p.id, v.around_payment(p.id), p.amount, f"{rupees(p.amount)} was paid on {p.captured_on} but never settled"


def _settled_twice(v: View) -> Iterator[Hit]:
    for payment_id, lines in v.paid.items():
        if len(lines) > 1:
            extra = sum(l.net for l in lines[1:])
            yield payment_id, v.around_payment(payment_id), extra, f"One payment was settled {len(lines)} times, {rupees(extra)} too much"


def _refund_twice(v: View) -> Iterator[Hit]:
    for payment_id, lines in v.refunded.items():
        taken, p = -sum(l.gross for l in lines), v.payments.get(payment_id)
        limits = ([p.amount] if p else []) + ([] if v.month.refunds is None else [v.listed_refunds[payment_id]])
        if limits and taken > (allowed := min(limits)):
            yield payment_id, v.around_payment(payment_id), taken - allowed, \
                f"{rupees(taken)} was deducted for refunds, {rupees(taken - allowed)} too much"


def _settled_less(v: View) -> Iterator[Hit]:
    for payment_id, lines in v.paid.items():
        p = v.payments.get(payment_id)
        if p and len(lines) == 1 and lines[0].gross < p.amount:
            yield payment_id, v.around_payment(payment_id), p.amount - lines[0].gross, \
                f"The customer paid {rupees(p.amount)} but only {rupees(lines[0].gross)} was settled"
        lost = sum(l.gross - l.fee - l.gst - l.net for l in lines)
        if lost > FEE_ROUNDING:
            yield payment_id, v.around_payment(payment_id), lost, \
                f"{rupees(lost)} is missing after the fee and GST were taken off"


def _order_overpaid(v: View) -> Iterator[Hit]:
    for o in v.month.orders:
        taken = [p for p in v.payments_of[o.id] if p.status == "captured"]
        total = sum(p.amount for p in taken)
        extra = total - o.amount - sum(v.given_back(p.id) for p in taken)
        if taken and extra > 0:
            times = f" in {len(taken)} payments" if len(taken) > 1 else ""
            yield taken[-1].id, _around_order(v, o.id), extra, \
                f"The customer was charged {rupees(total)}{times} for a {rupees(o.amount)} order, {rupees(extra)} too much"


def _order_underpaid(v: View) -> Iterator[Hit]:
    for o in v.month.orders:
        taken = [p for p in v.payments_of[o.id] if p.status == "captured"]
        total = sum(p.amount for p in taken)
        if o.status in PAID and taken and total < o.amount:
            yield taken[-1].id, _around_order(v, o.id), o.amount - total, \
                f"The order is marked paid, but only {rupees(total)} of {rupees(o.amount)} was paid"


def _order_unpaid(v: View) -> Iterator[Hit]:
    for o in v.month.orders:
        tries = v.payments_of[o.id]
        if o.status not in PAID or any(p.status == "captured" or v.paid[p.id] for p in tries):
            continue  # a failed payment that was settled is reported as that
        if not tries and (v.month.as_of - o.created_on).days <= WAIT_BANK_DAYS:
            continue  # its payment may be in next month's records
        why = "every payment for it failed" if tries else "there is no payment for it"
        yield tries[-1].id if tries else o.id, _around_order(v, o.id), o.amount, \
            f"The {rupees(o.amount)} order is marked paid, but {why}"


def _order_not_marked(v: View) -> Iterator[Hit]:
    for o in v.month.orders:
        taken = [p for p in v.payments_of[o.id] if p.status == "captured"]
        kept = sum(p.amount - v.given_back(p.id) for p in taken)
        if o.status not in PAID and taken and kept >= o.amount:  # less than that may be an order paid in parts
            yield taken[-1].id, _around_order(v, o.id), kept, \
                f"The customer paid {rupees(kept)} in full, but the order is marked {o.status}, so they may be asked to pay again"


def _around_order(v: View, order_id: str) -> frozenset[str]:
    return frozenset({order_id}).union(*(v.around_payment(p.id) for p in v.payments_of[order_id]))


def _settled_more(v: View) -> Iterator[Hit]:
    for payment_id, lines in v.paid.items():
        p = v.payments.get(payment_id)
        for l in lines:
            if p and l.gross > p.amount:
                yield payment_id, v.around_payment(payment_id), l.gross - p.amount, \
                    f"The customer paid {rupees(p.amount)} but {rupees(l.gross)} was settled, so the difference may be taken back"


def _unmatched_credits(month: Month) -> Iterator[tuple[BankLine, bool]]:
    """Razorpay money in the bank that no settlement explains, and whether it may belong to last month."""
    matched = {b.id for s in month.settlements for b in month.bank_for(s)}
    unreferenced = [month.net(s.id) for s in month.settlements if not s.utr]
    for b in month.bank:
        if (b.id not in matched and b.amount > 0 and "razorpay" in b.narration.casefold()
                and not any(abs(b.amount - net) <= ROUNDING for net in unreferenced)):
            yield b, (b.posted_on - month.as_of.replace(day=1)).days <= WAIT_BANK_DAYS


def _bank_unmatched(v: View) -> Iterator[Hit]:
    for b, last_month in _unmatched_credits(v.month):
        if not last_month:  # gaps() says so
            yield b.id, frozenset({b.id}), b.amount, \
                f"The bank received {rupees(b.amount)} from Razorpay on {b.posted_on}, but no settlement explains it"


# --- Hiding errors. Amounts here are worked out from the change made, never by asking the checks above. ---

def _swap(rows, old, new):
    return tuple(new if row is old else row for row in rows)


def _insert(rows, new, rng: Random):
    at = rng.randint(0, len(rows))
    return rows[:at] + (new,) + rows[at:]


def _retie(month: Month, *settlement_ids: str) -> Month:
    """Make the bank agree with the settlement again, so only the planted error shows."""
    net = {b.id: month.net(s.id) for s in month.settlements if s.id in settlement_ids for b in month.bank_for(s)}
    return replace(month, bank=tuple(replace(b, amount=net.get(b.id, b.amount)) for b in month.bank))


class Target:
    """The payment an error is planted on, with its settlement and bank line."""

    def __init__(self, month: Month, payment_id: str):
        view = View(month)
        self.month = month
        self.payment = view.payments[payment_id]
        [self.line] = view.paid[payment_id]
        self.settlement = view.settlements[self.line.settlement_id]
        [self.bank] = month.bank_for(self.settlement)
        self.net = month.net(self.settlement.id)
        self.alone = len(month.lines_of(self.settlement.id)) == 1

    def with_line(self, gross: int, fee: int, gst: int) -> Month:
        new = replace(self.line, gross=gross, fee=fee, gst=gst, net=gross - fee - gst)
        return _retie(replace(self.month, lines=_swap(self.month.lines, self.line, new)), self.settlement.id)


def _on_payment(key: str, month: Month, payment_id: str, amount: int) -> tuple[Month, Planted]:
    view = View(month)
    return month, Planted(key, payment_id, view.around_payment(payment_id), amount)


def _on_settlement(key: str, month: Month, settlement: Settlement, amount: int) -> tuple[Month, Planted]:
    return month, Planted(key, settlement.id, View(month).around_settlement(settlement), amount)


def _plant_fee(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    fee = t.line.fee + max(500, t.line.gross * 4 // 1000)
    gst = gst_on(fee)
    return _on_payment("fee_too_high", t.with_line(t.line.gross, fee, gst), payment_id,
                       fee + gst - t.line.fee - t.line.gst)


def _plant_gst(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    gst = (t.line.fee * 28 + 50) // 100
    return _on_payment("gst_wrong", t.with_line(t.line.gross, t.line.fee, gst), payment_id, gst - t.line.gst)


def _plant_bank_missing(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    after = replace(month, bank=tuple(b for b in month.bank if b is not t.bank))
    return _on_settlement("bank_missing", after, t.settlement, t.net)


def _plant_bank_short(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    short = min(rng.randint(1_500, 60_000), t.net // 2)
    after = replace(month, bank=_swap(month.bank, t.bank, replace(t.bank, amount=t.net - short)))
    return _on_settlement("bank_short", after, t.settlement, short)


def _plant_bank_twice(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    after = replace(month, bank=_insert(month.bank, replace(t.bank, id=new_id("bnk_", rng)), rng))
    return _on_settlement("bank_twice", after, t.settlement, t.net)


def _plant_failed(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    after = replace(
        month, payments=_swap(month.payments, t.payment, replace(t.payment, status="failed")),
        orders=tuple(replace(o, status="failed") if o.id == t.payment.order_id else o for o in month.orders))
    return _on_payment("failed_settled", after, payment_id, t.line.gross)


def _plant_never_settled(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    after = replace(month, lines=tuple(l for l in month.lines if l is not t.line))
    if t.alone:
        after = replace(after, settlements=tuple(s for s in month.settlements if s is not t.settlement),
                        bank=tuple(b for b in month.bank if b is not t.bank))
    return _on_payment("never_settled", _retie(after, t.settlement.id), payment_id, t.payment.amount)


def _plant_settled_twice(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    after = month
    if other_settlement is None:
        later = t.settlement.settled_on + timedelta(days=3)
        copy = Settlement(new_id("setl_", rng), new_utr(rng), later, "settled")
        bank = replace(t.bank, id=new_id("bnk_", rng), posted_on=later,
                       narration=t.bank.narration.replace(t.settlement.utr, copy.utr))
        after = replace(after, settlements=_insert(after.settlements, copy, rng), bank=_insert(after.bank, bank, rng))
        other_settlement = copy.id
    after = replace(after, lines=_insert(after.lines, replace(t.line, settlement_id=other_settlement), rng))
    return _on_payment("settled_twice", _retie(after, other_settlement), payment_id, t.line.net)


def _plant_refund_twice(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    full = t.net > 3 * t.line.gross
    amount = t.line.gross if full else t.line.gross * 2 // 5
    first, second = new_id("rfnd_", rng), new_id("rfnd_", rng)
    lines = month.lines
    for line_id in (first, second):
        lines = _insert(lines, refund_line(line_id, t.settlement.id, payment_id, amount), rng)
    after = replace(
        month, lines=lines,
        refunds=None if month.refunds is None else _insert(
            month.refunds, Refund(first, payment_id, amount, t.payment.captured_on + timedelta(days=1)), rng),
        orders=tuple(replace(o, status="refunded" if full else "partially_refunded") if o.id == t.payment.order_id else o
                     for o in month.orders))
    return _on_payment("refund_twice", _retie(after, t.settlement.id), payment_id, amount)


def _plant_settled_less(month, payment_id, rng, *, other_settlement=None):
    t = Target(month, payment_id)
    gross = t.line.gross * 9 // 10
    fee = month.rates.fee(gross, t.payment.method) if month.rates else t.line.fee * 9 // 10
    return _on_payment("settled_less", t.with_line(gross, fee, gst_on(fee)), payment_id, t.line.gross - gross)


def _checker(key: str, hits: Callable[[View], Iterator[Hit]]) -> Callable[[Month], list[Finding]]:
    def check(month: Month) -> list[Finding]:
        found: dict[str, Finding] = {}
        for record, related, amount, message in hits(View(month)):
            if old := found.get(record):  # one record, one finding of each type, so it can be closed once
                related, amount, message = old.related | related, old.amount + amount, f"{old.message}. {message}"
            found[record] = Finding(key, record, related, amount, message)
        return list(found.values())
    return check


def _type(key: str, title: str, hits: Callable[[View], Iterator[Hit]], plant: Callable) -> ErrorType:
    return ErrorType(key, title, _checker(key, hits), plant)


CATALOGUE: dict[str, ErrorType] = {t.key: t for t in (
    _type("fee_too_high", "Fee too high", _fee_too_high, _plant_fee),
    _type("gst_wrong", "Wrong GST on the fee", _gst_wrong, _plant_gst),
    _type("bank_missing", "Bank credit missing", _bank_missing, _plant_bank_missing),
    _type("bank_short", "Bank credit too small", _bank_short, _plant_bank_short),
    _type("bank_twice", "Bank credited twice", _bank_twice, _plant_bank_twice),
    _type("failed_settled", "Failed payment settled", _failed_settled, _plant_failed),
    _type("never_settled", "Payment never settled", _never_settled, _plant_never_settled),
    _type("settled_twice", "Payment settled twice", _settled_twice, _plant_settled_twice),
    _type("refund_twice", "Refund taken twice", _refund_twice, _plant_refund_twice),
    _type("settled_less", "Settled for less than paid", _settled_less, _plant_settled_less),
)}

# Looked for in the real month only. They are never hidden, so no agent is judged on them.
MONTH_ONLY: dict[str, MonthCheck] = {key: MonthCheck(key, title, _checker(key, hits)) for key, title, hits in (
    ("order_overpaid", "Customer charged too much", _order_overpaid),
    ("order_underpaid", "Order not paid in full", _order_underpaid),
    ("order_unpaid", "Order marked paid without payment", _order_unpaid),
    ("order_not_marked", "Paid order not marked paid", _order_not_marked),
    ("settled_more", "Settled for more than paid", _settled_more),
    ("bank_unmatched", "Bank credit with no settlement", _bank_unmatched),
)}


def run_checks(month: Month) -> list[Finding]:
    return [finding for kind in (*CATALOGUE.values(), *MONTH_ONLY.values()) for finding in kind.check(month)]


def gaps(month: Month) -> list[str]:
    """What our own checks could not look at in this month, in plain words."""
    out = []
    if month.rates is None:
        out.append("Fees could not be checked, because there is no agreed rate.")
    else:
        unknown = sorted({p.method or "unnamed" for p in month.payments if not month.rates.knows(p.method)})
        if unknown:
            out.append(f"Fees could not be checked for {', '.join(unknown)} payments, because there is no agreed rate.")
    if month.refunds is None:
        out.append("There is no refund list, so a part refund taken twice would not show.")
    inside = {p.id for p in month.payments}
    outside = len({l.payment_id for l in month.lines} - inside)
    if outside:
        out.append(f"{outside} settled or refunded payment(s) are from outside this month, so only some checks could run on them.")
    unreferenced = sum(not s.utr for s in month.settlements)
    if unreferenced:
        out.append(f"{unreferenced} settlement(s) have no bank reference, so they could not be matched to the bank.")
    early = sum(last_month for _, last_month in _unmatched_credits(month))
    if early:
        out.append(f"{early} Razorpay bank credit(s) early in the month match no settlement. They may belong to last month.")
    return out


def payments_touched(month: Month, record_ids: frozenset[str]) -> frozenset[str]:
    """Payments a set of ids refers to, directly or through their order, refund, settlement or bank line."""
    homes = {s.id for s in month.settlements
             if s.id in record_ids or any(b.id in record_ids for b in month.bank_for(s))}
    direct = {p.id for p in month.payments if p.id in record_ids or p.order_id in record_ids}
    return frozenset(direct | {l.payment_id for l in month.lines if l.settlement_id in homes or l.id in record_ids})
