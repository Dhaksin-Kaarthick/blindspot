from dataclasses import replace

import pytest

from blindspot.catalogue import CATALOGUE, gaps, run_checks
from blindspot.generate import DEFAULT_RATES, generate_month, payment_line, refund_line
from blindspot.month import Refund
from tests.helpers import AUG, edit, retie, small_month


def failed_settled():
    return edit(small_month(), "payments", 0, status="failed")


def fee_too_high():
    return retie(edit(small_month(), "lines", 0, fee=2400, gst=432, net=100_000 - 2832))


def gst_wrong():
    return retie(edit(small_month(), "lines", 0, gst=560, net=100_000 - 2560))


def bank_missing():
    m = small_month()
    return replace(m, bank=m.bank[1:])


def bank_short():
    return edit(small_month(), "bank", 0, amount=96_140)


def bank_twice():
    m = small_month()
    return replace(m, bank=m.bank + (replace(m.bank[0], id="bnk_9"),))


def never_settled():
    m = small_month()
    return replace(m, settlements=m.settlements[1:], lines=m.lines[1:], bank=m.bank[1:])


def settled_twice():
    m = small_month()
    return retie(replace(m, lines=m.lines + (replace(m.lines[0], settlement_id="setl_2"),)))


def refund_twice():
    m = small_month()
    extra = tuple(refund_line(f"rfnd_{i}", "setl_1", "pay_1", 40_000) for i in (1, 2))
    return retie(replace(m, refunds=(Refund("rfnd_1", "pay_1", 40_000, AUG(4)),), lines=m.lines + extra))


def settled_less():
    m = small_month()
    return retie(replace(m, lines=(payment_line("pay_1", "setl_1", 90_000, "card", DEFAULT_RATES), m.lines[1])))


CASES = [(fee_too_high, "pay_1", 472), (gst_wrong, "pay_1", 200), (bank_missing, "setl_1", 97_640),
         (bank_short, "setl_1", 1_500), (bank_twice, "setl_1", 97_640), (failed_settled, "pay_1", 100_000),
         (never_settled, "pay_1", 100_000), (settled_twice, "pay_1", 97_640), (refund_twice, "pay_1", 40_000),
         (settled_less, "pay_1", 10_000)]


@pytest.mark.parametrize("build, record, amount", CASES, ids=lambda v: getattr(v, "__name__", None))
def test_each_check_finds_its_error_and_nothing_else(build, record, amount):
    [f] = run_checks(build())
    assert (f.type, f.record_id, f.amount) == (build.__name__, record, amount)
    assert {"pay_1", "order_1"} <= f.related
    assert f.message


def test_catalogue_has_the_ten_types_in_order():
    assert list(CATALOGUE) == [c[0].__name__ for c in CASES]


def test_related_names_every_record_involved():
    [f] = run_checks(failed_settled())
    assert f.related == {"pay_1", "order_1", "setl_1", "bnk_1"}
    [f] = run_checks(settled_twice())
    assert {"setl_1", "setl_2", "bnk_1", "bnk_2"} <= f.related


def test_message_is_plain_and_shows_rupees():
    [f] = run_checks(failed_settled())
    assert f.message == "Payment failed but ₹1,000.00 was settled"


def test_refunds_over_the_payment_are_found_without_a_refund_list():
    m = small_month()
    extra = tuple(refund_line(f"rfnd_{i}", "setl_1", "pay_1", 100_000) for i in (1, 2))
    [f] = run_checks(retie(replace(m, refunds=None, lines=m.lines + extra)))
    assert (f.type, f.amount) == ("refund_twice", 100_000)


@pytest.mark.parametrize("seed", range(1, 21))
@pytest.mark.parametrize("batching", ["daily", "single"])
def test_no_false_alarms_on_clean_months_with_lookalikes(seed, batching):
    assert run_checks(generate_month(seed, batching=batching)[0]) == []


def test_no_rate_card_is_a_stated_gap():
    m = replace(fee_too_high(), rates=None)
    assert gaps(m) == ["Fees could not be checked, because there is no agreed rate."] and run_checks(m) == []
    assert gaps(small_month()) == []


def test_empty_month_has_no_findings():
    assert run_checks(replace(small_month(), orders=(), payments=(), lines=(), settlements=(), bank=(), refunds=())) == []
