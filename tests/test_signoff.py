from dataclasses import replace

import pytest

from blindspot.catalogue import run_checks
from blindspot.connectors.base import AgentRun, Flag
from blindspot.signoff import OpenItem, decide, match_rates, open_items
from tests.helpers import edit, small_month

ITEM = OpenItem("i1", "blindspot", "failed_settled", "pay_1", 485_000, "m", True, None)


@pytest.mark.parametrize("kw, want", [
    (dict(gate_passed=False), "CAN'T SAY"),
    (dict(gate_passed=False, items=[ITEM]), "CAN'T SAY"),
    (dict(clean_halted=True), "CAN'T SAY"),
    (dict(items=[ITEM]), "DON'T SIGN"),
    (dict(items=[ITEM], gaps=["no agreed rate"]), "DON'T SIGN"),
    (dict(gaps=["no agreed rate"]), "SIGN, WITH LIMITS"),
    (dict(items=[replace(ITEM, resolution="refunded on 2 Sep")]), "SIGN"),
    (dict(), "SIGN"),
])
def test_decision(kw, want):
    base = dict(gate_passed=True, clean_halted=False, items=[], gaps=[])
    assert decide(**{**base, **kw}) == want


def run(*flags):
    return AgentRun(tuple(Flag(frozenset(ids), why) for ids, why in flags), None, 0.1)


FAILED = edit(small_month(), "payments", 0, status="failed")


def test_an_error_the_agent_missed_is_marked():
    [item] = open_items(FAILED, run(), [])
    assert (item.source, item.type, item.record_id, item.amount, item.agent_missed) == \
        ("blindspot", "failed_settled", "pay_1", 100_000, True)


def test_an_agent_flag_on_the_same_record_is_merged():
    [item] = open_items(FAILED, run(({"order_1"}, "status mismatch")), [])
    assert item.source == "blindspot" and not item.agent_missed


def test_an_agent_flag_we_cannot_confirm_stays_open():
    [item] = open_items(small_month(), run(({"setl_2"}, "looks odd")), [])
    assert (item.source, item.record_id, item.amount, item.message) == ("agent", "setl_2", 97_640, "looks odd")


def test_two_flags_on_one_record_make_one_item():
    [item] = open_items(small_month(), run(({"setl_2"}, "looks odd"), ({"setl_2"}, "late")), [])
    assert item.message == "looks odd; late"


def test_missed_items_come_first_then_the_largest():
    month = edit(FAILED, "payments", 1, status="failed")
    month = edit(month, "lines", 1, gst=560)
    items = open_items(month, run(({"pay_1"}, "x")), [])
    assert [(i.record_id, i.agent_missed) for i in items] == [("pay_2", True), ("pay_2", True), ("pay_1", False)]
    assert items[0].amount > items[1].amount
    assert len({i.id for i in items}) == 3


def test_match_rates():
    assert match_rates(small_month(), run()) == (1.0, 1.0)
    assert match_rates(FAILED, run()) == (1.0, 0.5)
    assert match_rates(small_month(), run(({"bnk_1"}, "x"))) == (0.5, 0.5)
    no_bank = replace(small_month(), bank=small_month().bank[1:])
    assert run_checks(no_bank) and match_rates(no_bank, run()) == (1.0, 0.5)
