from dataclasses import replace

from blindspot.connectors import CONNECTORS
from blindspot.connectors.dummies import Dummy
from blindspot.gate import check_gate
from blindspot.generate import generate_month
from blindspot.month import Month
from blindspot.runner import run_agent

MONTH, _ = generate_month(1)


def gate(connector):
    return check_gate(connector, MONTH, run_agent(connector, MONTH))


def test_a_good_connector_passes_all_three():
    result = gate(CONNECTORS["dummy_one_gap"])
    assert result.passed and [r.passed for r in result.rules] == [True] * 3


def test_flagging_everything_fails_only_the_last_rule():
    result = gate(CONNECTORS["dummy_noisy"])
    assert not result.passed and [r.passed for r in result.rules] == [True, True, False]
    assert "214 of 214" in result.rules[2].detail


class LosesStatus(Dummy):
    def read_back(self, folder, ids):
        m = Month.load(folder / "month.json")
        return replace(m, payments=tuple(replace(p, status="captured") for p in m.payments))


def test_losing_a_needed_field_fails_the_first_rule():
    result = gate(LosesStatus("loses", "one_gap", 0))
    assert [r.passed for r in result.rules] == [False, True, True]
    assert "failed_settled" in result.rules[0].detail


class WrongReference(Dummy):
    def reference(self):
        return {"matches": 600}, {"matches": 0}


def test_not_reproducing_known_results_fails_the_second_rule():
    rule = gate(WrongReference("wrong", "one_gap", 0)).rules[1]
    assert not rule.passed and "600" in rule.detail and "0" in rule.detail


class BrokenReference(Dummy):
    def reference(self):
        raise RuntimeError("sample data is missing")


def test_a_reference_that_cannot_run_fails_instead_of_crashing():
    rule = gate(BrokenReference("broken", "one_gap", 0)).rules[1]
    assert not rule.passed and "sample data is missing" in rule.detail
