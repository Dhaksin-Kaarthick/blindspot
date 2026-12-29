"""Each test reproduces something the final review found."""
import json
import sys
import time
from dataclasses import replace

import pytest

from blindspot.catalogue import gaps, run_checks
from blindspot.connectors import CONNECTORS
from blindspot.connectors.base import AgentRun, Flag
from blindspot.connectors.dummies import Dummy

from blindspot.generate import generate_month, refund_line
from blindspot.month import Month, Refund
from blindspot.runner import run_agent
from blindspot.session import run_session
from blindspot.signoff import open_items
from tests.helpers import AUG, edit, retie, shared_month, small_month


def run(*flags):
    return AgentRun(tuple(Flag(frozenset(ids), why) for ids, why in flags), None, 0.1)


def items(month, *flags):
    return {(i.source, i.record_id): i for i in open_items(month, run(*flags), [])}


# --- An agent's exception must never disappear ---

def test_a_flag_on_another_payment_in_the_same_settlement_stays_open():
    month = edit(shared_month(), "payments", 0, status="failed")
    found = items(month, ({"setl_1", "pay_2"}, "chargeback"))
    assert found["agent", "pay_2"].message == "chargeback"
    assert found["blindspot", "pay_1"].agent_missed


def test_a_payment_flag_is_not_hidden_by_a_bank_problem():
    month = edit(shared_month(), "bank", 0, amount=100_000)
    found = items(month, ({"setl_1", "pay_2"}, "chargeback"))
    assert ("agent", "pay_2") in found and found["blindspot", "setl_1"].agent_missed


def test_a_batch_flag_does_not_count_as_seeing_one_payment_in_it():
    month = edit(shared_month(), "payments", 0, status="failed")
    found = items(month, ({"setl_1"}, "bank is short"))
    assert found["blindspot", "pay_1"].agent_missed and ("agent", "setl_1") in found


def test_a_merged_item_keeps_the_agents_words():
    month = edit(small_month(), "payments", 0, status="failed")
    [item] = open_items(month, run(({"pay_1"}, "status mismatch")), [])
    assert not item.agent_missed and item.agent_said == "status mismatch"


def test_a_settlement_flag_counts_when_it_holds_only_that_payment():
    month = edit(small_month(), "payments", 0, status="failed")
    [item] = open_items(month, run(({"setl_1"}, "imbalance")), [])
    assert not item.agent_missed


def test_a_flag_naming_two_payments_is_kept_unless_both_are_explained():
    month = edit(shared_month(), "payments", 0, status="failed")
    found = items(month, ({"pay_1", "pay_2"}, "two odd payments"))
    assert set(found) == {("blindspot", "pay_1"), ("agent", "pay_2")}


# --- Our own mistakes must not be blamed on the agent ---

class WrongIds(Dummy):
    """Reads the agent's ids wrongly, like a bad pattern in a drafted connector."""

    def read_answer(self, answer, ids):
        return tuple(Flag(frozenset(), f.reason) for f in super().read_answer(answer, ids))


class ShiftedIds(Dummy):
    """Maps every flag to a real record, but the wrong one."""

    def write(self, month, folder):
        self.ids = [p.id for p in month.payments]
        return super().write(month, folder)

    def read_answer(self, answer, ids):
        return tuple(Flag(frozenset({self.ids[0]}), f.reason) for f in super().read_answer(answer, ids))


@pytest.mark.parametrize("kind", [WrongIds, ShiftedIds])
def test_unreadable_ids_end_as_cant_say_not_blind(kind, tmp_path, monkeypatch):
    monkeypatch.setitem(CONNECTORS, "bad", kind("bad", "one_gap", 0))
    r = run_session("bad", generate_month(1)[0], 9, tmp_path)
    assert (r["decision"], r["map"]) == ("CAN'T SAY", [])
    assert "BlindSpot" in r["why"]
    assert [g["passed"] for g in r["gate"]["rules"]] == [True, True, True, False]


def test_a_real_error_the_files_cannot_hold_is_still_shown(tmp_path, monkeypatch):
    class NoRefundList(Dummy):
        def read_back(self, folder, ids):
            return replace(Month.load(folder / "month.json"), refunds=None)
    monkeypatch.setitem(CONNECTORS, "norefunds", NoRefundList("norefunds", "silent", 0))
    month, _ = generate_month(1)
    paid = {p.id: p.amount for p in month.payments}
    counts = [r.payment_id for r in month.refunds]
    refund = next(r for r in month.refunds if r.amount * 2 < paid[r.payment_id] and counts.count(r.payment_id) == 1)
    home = next(l for l in month.lines if l.id == refund.id)
    month = retie(replace(month, lines=month.lines + (replace(home, id="rfnd_again"),)))
    r = run_session("norefunds", month, 9, tmp_path)
    assert r["gate"]["passed"] and r["decision"] == "DON'T SIGN"
    assert ("refund_twice", refund.payment_id) in {(i["type"], i["record_id"]) for i in r["items"]}


def test_our_findings_are_shown_even_when_the_agent_cannot_be_judged(tmp_path):
    month, _ = generate_month(1)
    victim = next(l.payment_id for l in month.lines if l.kind == "payment")
    n = [p.id for p in month.payments].index(victim)
    r = run_session("dummy_noisy", edit(month, "payments", n, status="failed"), 9, tmp_path)
    assert r["decision"] == "CAN'T SAY"
    assert [(i["record_id"], i["agent_missed"]) for i in r["items"]] == [(victim, None)]


# --- SIGN only when the checks could really look ---

def test_missing_refund_list_is_a_stated_gap():
    assert gaps(small_month()) == []
    assert "refund" in gaps(replace(small_month(), refunds=None))[0]


def test_unknown_payment_method_is_a_gap_not_an_error():
    month = edit(small_month(), "payments", 0, method="paylater")
    assert run_checks(month) == [] and "paylater" in gaps(month)[0]


def test_net_below_gross_minus_fees_is_found():
    month = retie(edit(small_month(), "lines", 0, net=97_640 - 50_000))
    [f] = run_checks(month)
    assert (f.type, f.record_id, f.amount) == ("settled_less", "pay_1", 50_000)


def test_lines_for_payments_outside_the_month_are_checked_and_stated():
    month = small_month()
    month = retie(edit(replace(month, payments=month.payments[1:], orders=month.orders[1:]), "lines", 0, gst=999,
                       net=100_000 - 2_999))
    [f] = run_checks(month)
    assert (f.type, f.record_id) == ("gst_wrong", "pay_1")
    assert any("outside this month" in g for g in gaps(month))


def test_double_refund_on_an_earlier_payment_is_found():
    month = small_month()
    month = retie(replace(month, refunds=(Refund("r1", "old_1", 10_000, AUG(4)),),
                          lines=month.lines + tuple(refund_line(f"r{i}", "setl_1", "old_1", 10_000) for i in (1, 2))))
    [f] = run_checks(month)
    assert (f.type, f.record_id, f.amount) == ("refund_twice", "old_1", 10_000)


@pytest.mark.parametrize("payments", [1, 2, 3])
def test_an_untested_agent_does_not_get_a_plain_sign(payments, tmp_path):
    r = run_session("dummy_silent", generate_month(1, payments=payments)[0], 9, tmp_path)
    if not r["planted"]:
        assert r["decision"] == "SIGN, WITH LIMITS" and any("too small" in g for g in r["gaps"])
        assert "too small" in r["gate"]["rules"][0]["detail"]


# --- Honest months must not raise alarms ---

def test_payment_refunded_before_settlement_is_not_never_settled():
    m = small_month()
    month = replace(m, settlements=m.settlements[1:], lines=m.lines[1:], bank=m.bank[1:],
                    refunds=(Refund("r1", "pay_1", 100_000, AUG(4)),))
    assert run_checks(month) == []


def test_settlement_with_only_a_refund_expects_no_bank_credit():
    m = small_month()
    month = replace(m, refunds=(Refund("r1", "pay_2", 1_000, AUG(4)),), bank=m.bank,
                    settlements=m.settlements + (replace(m.settlements[0], id="setl_3", utr="utr0000000000003"),),
                    lines=m.lines + (refund_line("r1", "setl_3", "pay_2", 1_000),))
    assert run_checks(month) == []


def test_bank_reference_in_capitals_still_matches():
    m = small_month()
    assert run_checks(edit(m, "bank", 0, narration=m.bank[0].narration.upper())) == []


def test_settlement_without_a_reference_is_a_gap():
    month = edit(small_month(), "settlements", 0, utr="")
    assert run_checks(month) == [] and any("bank reference" in g for g in gaps(month))


# --- Every item can be closed ---

def test_same_error_twice_on_one_payment_is_one_item(tmp_path, monkeypatch):
    m = small_month()
    bad = replace(m.lines[0], gst=560, net=100_000 - 2_560)
    month = retie(replace(m, lines=(bad, m.lines[1], replace(bad, settlement_id="setl_2"))))
    found = open_items(month, run(), [])
    assert sorted(i.type for i in found) == ["gst_wrong", "settled_twice"] and len({i.id for i in found}) == 2
    assert next(i for i in found if i.type == "gst_wrong").amount == 400


# --- Agents that misbehave ---

class Scripted(Dummy):
    def __init__(self, source):
        super().__init__("scripted", "silent", 0)
        self.source = source

    def command(self, folder, answer):
        return [sys.executable, "-c", self.source, str(folder), str(answer)]


MONTH, _ = generate_month(1, payments=20)


def test_time_limit_holds_when_the_agent_starts_a_child():
    child = "import subprocess, sys; subprocess.run([sys.executable, '-c', 'import time; time.sleep(20)'])"
    began = time.perf_counter()
    assert "time limit" in run_agent(Scripted(child), MONTH, timeout=1).halted
    assert time.perf_counter() - began < 8


@pytest.mark.parametrize("answer", [[{"ids": ["a"], "reason": None}], [{"ids": ["a"], "reason": {}}],
                                    [{"ids": [5], "reason": "x"}], [{"ids": "pay_1", "reason": "x"}]])
def test_wrongly_shaped_answers_are_reported(answer):
    source = f"import sys; open(sys.argv[2], 'w').write({json.dumps(answer)!r})"
    assert "unreadable answer" in run_agent(Scripted(source), MONTH).halted


def test_an_answer_that_is_a_folder_is_reported():
    assert "unreadable answer" in run_agent(Scripted("import sys, os; os.mkdir(sys.argv[2])"), MONTH).halted
