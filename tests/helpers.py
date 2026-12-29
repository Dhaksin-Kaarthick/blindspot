from dataclasses import replace
from datetime import date

from blindspot.generate import DEFAULT_RATES, payment_line
from blindspot.month import BankLine, Month, Order, Payment, Settlement

AUG = lambda d: date(2026, 8, d)


def small_month():
    """Two card payments of 100_000 paise, one settlement each. Fee 2_000, GST 360, net 97_640."""
    return Month(
        as_of=AUG(31),
        orders=tuple(Order(f"order_{i}", 100_000, "paid", AUG(3)) for i in (1, 2)),
        payments=tuple(Payment(f"pay_{i}", f"order_{i}", 100_000, "card", "captured", AUG(3)) for i in (1, 2)),
        refunds=(),
        settlements=tuple(Settlement(f"setl_{i}", f"utr000000000000{i}", AUG(5), "settled") for i in (1, 2)),
        lines=tuple(payment_line(f"pay_{i}", f"setl_{i}", 100_000, "card", DEFAULT_RATES) for i in (1, 2)),
        bank=tuple(BankLine(f"bnk_{i}", 97_640, f"NEFT CR:utr000000000000{i}/RAZORPAY", AUG(5)) for i in (1, 2)),
        rates=DEFAULT_RATES,
    )


def edit(month, table, index, **changes):
    rows = list(getattr(month, table))
    rows[index] = replace(rows[index], **changes)
    return replace(month, **{table: tuple(rows)})


def retie(month):
    """Set each bank line to its settlement's net."""
    net = {b.id: month.net(s.id) for s in month.settlements for b in month.bank_for(s)}
    return replace(month, bank=tuple(replace(b, amount=net[b.id]) for b in month.bank))


def shared_month():
    """Both payments inside one settlement."""
    m = small_month()
    line = replace(m.lines[1], settlement_id="setl_1")
    return retie(replace(m, settlements=m.settlements[:1], lines=(m.lines[0], line), bank=m.bank[:1]))
