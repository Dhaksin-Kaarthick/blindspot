import sys

from blindspot.connectors import CONNECTORS
from blindspot.connectors.dummies import Dummy
from blindspot.generate import generate_month
from blindspot.runner import run_agent

MONTH, _ = generate_month(1)


class Scripted(Dummy):
    """A dummy agent whose program is given as Python source. argv: folder, answer."""

    def __init__(self, source):
        super().__init__("scripted", "silent", 0)
        self.source = source

    def command(self, folder, answer):
        return [sys.executable, "-c", self.source, str(folder), str(answer)]


def test_silent_agent_runs_and_flags_nothing():
    run = run_agent(CONNECTORS["dummy_silent"], MONTH)
    assert (run.flags, run.halted) == ((), None) and run.seconds > 0


def test_flags_use_the_months_own_ids():
    run = run_agent(CONNECTORS["dummy_noisy"], MONTH)
    assert {i for f in run.flags for i in f.record_ids} == {p.id for p in MONTH.payments}


def test_timeout_is_reported_as_halted():
    run = run_agent(Scripted("import time; time.sleep(30)"), MONTH, timeout=1)
    assert "time limit" in run.halted and run.seconds < 5


def test_crash_is_reported_with_its_last_line():
    run = run_agent(Scripted("raise ValueError('Journal imbalance')"), MONTH)
    assert run.halted == "ValueError: Journal imbalance" and run.flags == ()


def test_broken_output_is_reported_as_halted():
    for body in ("{", "[1]", "null"):
        run = run_agent(Scripted(f"import sys; open(sys.argv[2],'w').write({body!r})"), MONTH)
        assert "unreadable answer" in run.halted


def test_no_answer_is_reported_as_halted():
    assert "no answer" in run_agent(Scripted("pass"), MONTH).halted


def test_keys_are_not_passed_to_the_agent(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    source = ("import sys, os, json; "
              "json.dump([{'ids': [], 'reason': k} for k in os.environ if 'KEY' in k], open(sys.argv[2], 'w'))")
    assert run_agent(Scripted(source), MONTH).flags == ()


def test_a_month_the_agents_files_cannot_hold_is_reported():
    class Picky(Scripted):
        def write(self, month, folder):
            raise ValueError("too many values to unpack")
    assert "could not be written" in run_agent(Picky("pass"), MONTH).halted
