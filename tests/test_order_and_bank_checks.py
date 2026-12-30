"""Checks added after an outside test hid 5 errors the first ten checks could not see."""
import json
from dataclasses import replace
from datetime import date

import pytest

from blindspot.catalogue import gaps, run_checks
from blindspot.connectors.base import AgentRun, Flag
from blindspot.generate import DEFAULT_RATES, generate_month, payment_line, refund_line
from blindspot.month import BankLine, Order, Payment, Refund
from blindspot.session import run_session
from blindspot.signoff import open_items
from tests.helpers import AUG, edit, retie, small_month


def second_payment(month, *, refunded=0, status="captured"):
    """Order 1 is paid again by pay_3, inside settlement 2."""
    month = replace(month, payments=month.payments + (Payment("pay_3", "order_1", 100_000, "card", status, AUG(3)),))
    if status == "captured":
        month = replace(month, lines=month.lines + (payment_line("pay_3", "setl_2", 100_000, "card", DEFAULT_RATES),))
    if refunded:
        month = replace(month, refunds=(Refund("rfnd_1", "pay_3", refunded, AUG(4)),),
                        lines=month.lines + (refund_line("rfnd_1", "setl_2", "pay_3", refunded),))
    return retie(month)


def order_overpaid():
    return second_payment(small_month())


def order_underpaid():
    return edit(small_month(), "orders", 0, amount=130_000)


def order_unpaid():
    m = edit(small_month(), "payments", 0, status="failed")
    return replace(m, settlements=m.settlements[1:], lines=m.lines[1:], bank=m.bank[1:])


def order_not_marked():
    return edit(small_month(), "orders", 0, status="not-paid")


def settled_more():
    m = small_month()
    return retie(replace(m, lines=(payment_line("pay_1", "setl_1", 109_000, "card", DEFAULT_RATES), m.lines[1])))


def credit(narration="NEFT CR:utr0000000000009/RAZORPAY", amount=48_650, on=AUG(20)):
    return BankLine("bnk_9", amount, narration, on)


def with_credit(**kw):
    m = small_month()
    return replace(m, bank=m.bank + (credit(**kw),))


def bank_unmatched():
    return with_credit()


CASES = [(order_overpaid, "pay_3", 100_000), (order_underpaid, "pay_1", 30_000), (order_unpaid, "pay_1", 100_000),
         (order_not_marked, "pay_1", 100_000),
         (settled_more, "pay_1", 9_000), (bank_unmatched, "bnk_9", 48_650)]


@pytest.mark.parametrize("build, record, amount", CASES, ids=lambda v: getattr(v, "__name__", None))
def test_each_check_finds_its_error_and_nothing_else(build, record, amount):
    [f] = run_checks(build())
    assert (f.type, f.record_id, f.amount) == (build.__name__, record, amount)
    assert record in f.related and "₹" in f.message


@pytest.mark.parametrize("build", [c[0] for c in CASES])
def test_each_finding_stops_the_sign_off(build, tmp_path):
    r = run_session("dummy_silent", build(), 9, tmp_path)
    assert r["decision"] == "DON'T SIGN" and r["items"][0]["title"] != build.__name__


def test_one_payment_above_the_order_amount_is_found():
    [f] = run_checks(edit(small_month(), "orders", 0, amount=90_000))
    assert (f.type, f.record_id, f.amount) == ("order_overpaid", "pay_1", 10_000)


def test_a_double_charge_only_partly_given_back_is_found():
    [f] = run_checks(second_payment(small_month(), refunded=40_000))
    assert (f.type, f.amount) == ("order_overpaid", 60_000)


def test_a_paid_order_with_no_payment_at_all_is_found():
    m = small_month()
    [f] = run_checks(replace(m, orders=m.orders + (Order("order_9", 5_000, "paid", AUG(3)),)))
    assert (f.type, f.record_id, f.amount) == ("order_unpaid", "order_9", 5_000)


def test_an_agent_that_flags_the_order_gets_credit():
    run = AgentRun((Flag(frozenset({"order_1"}), "paid twice"),), None, 0.1)
    [item] = open_items(order_overpaid(), run, [])
    assert not item.agent_missed and item.agent_said == "paid twice"


# --- Honest months must not raise alarms ---

def test_a_double_charge_given_back_in_full_is_fine():
    assert run_checks(second_payment(small_month(), refunded=100_000)) == []


def test_a_double_charge_given_back_but_not_yet_deducted_is_fine():
    m = second_payment(small_month())
    assert run_checks(replace(m, refunds=(Refund("rfnd_1", "pay_3", 100_000, AUG(30)),))) == []


def test_a_refund_seen_only_in_the_settlement_still_counts():
    assert run_checks(replace(second_payment(small_month(), refunded=100_000), refunds=None)) == []


def test_a_failed_try_before_a_good_payment_is_fine():
    assert run_checks(second_payment(small_month(), status="failed")) == []


def test_an_order_paid_in_two_parts_is_fine():
    assert run_checks(edit(second_payment(small_month()), "orders", 0, amount=200_000)) == []


def test_an_order_that_was_never_marked_paid_is_fine():
    for status in ("failed", "created", "attempted"):
        assert run_checks(edit(order_unpaid(), "orders", 0, status=status)) == []


def test_an_unmarked_order_is_fine_while_it_is_only_part_paid():
    assert run_checks(edit(small_month(), "orders", 0, amount=130_000, status="attempted")) == []


def test_an_unmarked_order_is_fine_once_the_money_was_given_back():
    m = second_payment(small_month(), refunded=100_000)
    m = replace(m, orders=m.orders + (Order("order_9", 100_000, "failed", AUG(3)),),
                payments=tuple(replace(p, order_id="order_9") if p.id == "pay_3" else p for p in m.payments))
    assert run_checks(m) == []


def test_an_order_from_the_last_days_may_be_paid_next_month():
    m = small_month()
    assert run_checks(replace(m, orders=m.orders + (Order("order_9", 5_000, "paid", AUG(30)),))) == []


def test_money_that_did_not_come_from_razorpay_is_ignored():
    assert run_checks(with_credit(narration="UPI/CR/912345/RENT")) == []


def test_money_taken_out_of_the_bank_is_ignored():
    assert run_checks(with_credit(amount=-48_650)) == []


def test_a_credit_early_in_the_month_is_a_gap_because_it_may_be_from_last_month():
    month = with_credit(on=AUG(3))
    assert run_checks(month) == [] and any("last month" in g for g in gaps(month))


def test_a_credit_for_a_settlement_without_a_reference_is_fine():
    assert run_checks(edit(small_month(), "settlements", 0, utr="")) == []


def with_honest_cases(month):
    """Add every honest case above to a full month, in new records."""
    old = month.payments[0]
    first = date(month.as_of.year, month.as_of.month, 1)
    pay = lambda i, order, status, amount=70_000: Payment(f"pay_h{i}", order, amount, "upi", status, old.captured_on)
    payments = (pay(1, "order_h1", "captured"), pay(2, "order_h1", "captured"),  # charged twice, one given back
                pay(3, "order_h2", "failed"), pay(4, "order_h2", "captured"),  # failed, then paid
                pay(5, "order_h3", "captured", 30_000), pay(6, "order_h3", "captured", 40_000),  # two parts
                pay(7, "order_h4", "failed"))  # never paid
    home = next(l.settlement_id for l in month.lines if l.payment_id == old.id)
    lines = tuple(payment_line(p.id, home, p.amount, p.method, month.rates) for p in payments if p.status == "captured")
    status = {"order_h4": "failed"}
    bank = {b.id: b.amount + sum(l.net for l in lines) - 70_000
            for s in month.settlements if s.id == home for b in month.bank_for(s)}
    return replace(
        month, payments=month.payments + payments,
        orders=month.orders + tuple(Order(f"order_h{i}", 70_000, status.get(f"order_h{i}", "paid"), old.captured_on)
                                    for i in (1, 2, 3, 4)),
        refunds=month.refunds + (Refund("rfnd_h", "pay_h2", 70_000, old.captured_on),),
        lines=month.lines + lines + (refund_line("rfnd_h", home, "pay_h2", 70_000),),
        bank=tuple(replace(b, amount=bank.get(b.id, b.amount)) for b in month.bank)
        + (BankLine("bnk_h1", 9_900, "NEFT CR oldutr0000000001 RAZORPAY SOFTWARE", first),
           BankLine("bnk_h2", 9_900, "UPI/CR/912345/RENT", old.captured_on)))


@pytest.mark.parametrize("seed", range(1, 21))
@pytest.mark.parametrize("batching", ["daily", "single"])
def test_no_false_alarms_on_full_months_with_the_honest_cases_added(seed, batching):
    month = with_honest_cases(generate_month(seed, batching=batching)[0])
    assert run_checks(month) == []


def test_the_result_says_how_many_types_are_checked_and_how_many_the_agent_is_tested_on(tmp_path):
    r = run_session("dummy_silent", small_month(), 9, tmp_path)
    assert r["limits"] == "This covers 16 error types only. The agent was tested on 10 of them."
    json.dumps(r)
