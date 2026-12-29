import sys

import pytest

from blindspot.catalogue import CATALOGUE
from blindspot.connectors import CONNECTORS
from blindspot.connectors.dummies import Dummy
from blindspot.generate import generate_month
from blindspot.runner import run_agent
from blindspot.scorer import blind_spot_map


def map_for(connector, payments=214, seed=5):
    month, _ = generate_month(1, payments=payments)
    return blind_spot_map(connector, month, run_agent(connector, month), seed)


def test_dummy_one_gap_shows_exactly_that_gap():
    rows = map_for(CONNECTORS["dummy_one_gap"])
    assert [r.type for r in rows] == list(CATALOGUE)
    assert {r.type for r in rows if r.status == "blind"} == {"settled_twice"}
    assert all(r.status == "seen" and r.caught == r.planted == 3 for r in rows if r.type != "settled_twice")


def test_dummy_silent_is_blind_to_everything():
    rows = map_for(CONNECTORS["dummy_silent"])
    assert {r.status for r in rows} == {"blind"}
    assert rows[0].outcomes[0].said == "Nothing reported"


def test_caught_outcome_keeps_the_agents_words():
    row = next(r for r in map_for(CONNECTORS["dummy_one_gap"]) if r.type == "failed_settled")
    assert "Payment failed" in row.outcomes[0].said


def test_flags_already_raised_on_the_clean_month_do_not_count():
    # Flags every payment in every run, so nothing it says is new.
    rows = map_for(CONNECTORS["dummy_noisy"])
    assert all(r.caught == 0 for r in rows)


class CrashesOnRefund(Dummy):
    def __init__(self):
        super().__init__("crashes", "one_gap", 0)

    def command(self, folder, answer):
        source = ("import sys; from blindspot.month import Month; from blindspot.catalogue import CATALOGUE\n"
                  "from blindspot.drivers import dummy\n"
                  "if CATALOGUE['refund_twice'].check(Month.load(sys.argv[1] + '/month.json')): raise ValueError('boom')\n"
                  "dummy.main('one_gap', sys.argv[1], sys.argv[2])")
        return [sys.executable, "-c", source, str(folder), str(answer)]


def test_one_crash_does_not_hide_other_results():
    status = {r.type: r.status for r in map_for(CrashesOnRefund())}
    assert status.pop("refund_twice") == "halts" and status.pop("settled_twice") == "blind"
    assert set(status.values()) == {"seen"}


def test_cannot_show_becomes_not_testable():
    c = Dummy("limited", "one_gap", 0)
    c.cannot_show = frozenset({"fee_too_high"})
    row = map_for(c)[0]
    assert (row.type, row.status, row.planted) == ("fee_too_high", "not_testable", 0)


@pytest.mark.parametrize("payments", [0, 1])
def test_nothing_to_plant_on_is_said_plainly(payments):
    assert {r.status for r in map_for(CONNECTORS["dummy_silent"], payments=payments)} == {"not_planted"}
