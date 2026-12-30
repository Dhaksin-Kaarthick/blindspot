import json
from random import Random

import pytest

from blindspot.catalogue import CATALOGUE
from blindspot.cli import main
from blindspot.generate import generate_month
from blindspot.planting import plan_rounds
from blindspot.session import NothingToTest, resolve, run_session

CLEAN, _ = generate_month(1)
REAL = plan_rounds(CLEAN, frozenset(), ["failed_settled", "gst_wrong", "bank_short"], Random(1), per_type=1)[0].month


def test_real_errors_the_agent_missed_block_signing(tmp_path):
    r = run_session("dummy_silent", REAL, 9, tmp_path)
    assert r["decision"] == "DON'T SIGN"
    assert len(r["items"]) == 3 and all(i["agent_missed"] for i in r["items"])
    assert json.loads((tmp_path / "dummy_silent.json").read_text(encoding="utf-8")) == r
    assert r["limits"] == "This covers 16 error types only. The agent was tested on 10 of them."
    assert (r["payments"], r["planted"]) == (214, 30)


def test_clean_month_can_be_signed_even_when_the_agent_is_blind(tmp_path):
    r = run_session("dummy_silent", CLEAN, 9, tmp_path)
    assert r["decision"] == "SIGN" and {row["status"] for row in r["map"]} == {"blind"}


def test_map_shows_an_example_beside_the_agents_words(tmp_path):
    r = run_session("dummy_silent", CLEAN, 9, tmp_path)
    row = next(m for m in r["map"] if m["type"] == "failed_settled")
    assert row["title"] == "Failed payment settled"
    assert row["examples"][0]["what"].startswith("Payment failed but ₹")
    assert row["examples"][0]["said"] == "Nothing reported"


def test_noisy_agent_ends_as_cant_say_and_is_not_blamed(tmp_path):
    r = run_session("dummy_noisy", REAL, 9, tmp_path)
    assert (r["decision"], r["map"]) == ("CAN'T SAY", [])
    assert len(r["items"]) == 3 and all(i["agent_missed"] is None for i in r["items"])
    assert "214 of 214" in r["why"]


def test_resolving_everything_allows_signing(tmp_path):
    r = run_session("dummy_silent", REAL, 9, tmp_path)
    for n, item in enumerate(r["items"]):
        r = resolve(r, item["id"], "checked with the bank")
        assert r["decision"] == ("SIGN" if n == 2 else "DON'T SIGN")


@pytest.mark.parametrize("item, reason", [("first", ""), ("first", "   "), ("unknown", "ok")])
def test_blank_reason_or_unknown_item_is_refused(item, reason, tmp_path):
    r = run_session("dummy_silent", REAL, 9, tmp_path)
    before = json.dumps(r)
    with pytest.raises(ValueError):
        resolve(r, r["items"][0]["id"] if item == "first" else item, reason)
    assert json.dumps(r) == before


def test_empty_month_says_nothing_to_test(tmp_path):
    with pytest.raises(NothingToTest, match="This month has no payments to test."):
        run_session("dummy_silent", generate_month(1, payments=0)[0], 9, tmp_path)


def test_match_rate_drops_after_our_checks(tmp_path):
    rate = run_session("dummy_silent", REAL, 9, tmp_path)["match_rate"]
    assert rate["agent"] == 1.0 and rate["checked"] < 1.0


def test_same_inputs_give_the_same_result(tmp_path):
    a, b = (run_session("dummy_one_gap", REAL, 9, tmp_path) for _ in range(2))
    a.pop("seconds"), b.pop("seconds")
    assert a == b


def test_command_line_end_to_end(tmp_path, capsys):
    month = tmp_path / "demo.json"
    assert main(["month", "--agent", "dummy_one_gap", "--seed", "5", "--real-errors", "3", "--out", str(month)]) == 0
    truth = json.loads((tmp_path / "demo.truth.json").read_text(encoding="utf-8"))
    assert len(truth) == 3 and all(t["type"] in CATALOGUE for t in truth)
    assert main(["test", "--agent", "dummy_one_gap", "--month", str(month), "--seed", "9", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Payment settled twice" in out and "BLIND" in out and "DON'T SIGN" in out and "₹" in out


def test_command_line_explains_an_empty_month(tmp_path, capsys):
    generate_month(1, payments=0)[0].save(tmp_path / "m.json")
    assert main(["test", "--agent", "dummy_silent", "--month", str(tmp_path / "m.json"), "--out", str(tmp_path)]) == 1
    assert "This month has no payments to test." in capsys.readouterr().err
