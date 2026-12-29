import re
from collections import Counter
from random import Random

import pytest

from blindspot.catalogue import CATALOGUE, run_checks
from blindspot.generate import generate_month
from blindspot.planting import plan_rounds

NONE = frozenset()
ID = re.compile(r"^(pay|order|rfnd|setl|bnk)_[A-Za-z0-9]{14}$")


def ids(month):
    return {r.id for t in (month.orders, month.payments, month.refunds, month.settlements, month.lines, month.bank) for r in t}


@pytest.mark.parametrize("batching", ["daily", "single"])
@pytest.mark.parametrize("key", CATALOGUE)
def test_each_plant_is_found_by_its_own_check_only(key, batching):
    for seed in range(5):
        month, _ = generate_month(seed, batching=batching)
        [r] = plan_rounds(month, NONE, [key], Random(seed), per_type=1)
        [p] = r.planted
        [f] = run_checks(r.month)
        assert (f.type, f.record_id, f.amount) == (key, p.record_id, p.amount)
        assert f.related == p.related


@pytest.mark.parametrize("batching", ["daily", "single"])
def test_full_plan_hides_three_of_each_and_checks_find_all(batching):
    month, _ = generate_month(1, batching=batching)
    rounds = plan_rounds(month, NONE, CATALOGUE, Random(1))
    assert Counter(p.type for r in rounds for p in r.planted) == {k: 3 for k in CATALOGUE}
    for r in rounds:
        assert {(f.type, f.record_id) for f in run_checks(r.month)} == {(p.type, p.record_id) for p in r.planted}


def test_no_two_errors_share_a_settlement():
    month, _ = generate_month(1)
    for r in plan_rounds(month, NONE, CATALOGUE, Random(1)):
        homes = [i for p in r.planted for i in p.related if i.startswith("setl_")]
        assert len(homes) == len(set(homes))


def test_avoided_records_are_never_used():
    month, _ = generate_month(1, batching="single")
    avoid = frozenset(s.id for s in month.settlements[:60])
    assert not any(p.related & avoid for r in plan_rounds(month, avoid, CATALOGUE, Random(1)) for p in r.planted)


@pytest.mark.parametrize("batching", ["daily", "single"])
def test_planted_records_do_not_stand_out(batching):
    month, _ = generate_month(1, batching=batching)
    added = [(r.month, ids(r.month) - ids(month)) for r in plan_rounds(month, NONE, CATALOGUE, Random(1))]
    assert all(ID.match(i) for _, new in added for i in new)
    assert any(b.id in new for m, new in added for b in m.bank[:-10])


def test_the_original_month_is_not_changed():
    month, _ = generate_month(1)
    plan_rounds(month, NONE, CATALOGUE, Random(1))
    assert month == generate_month(1)[0]


@pytest.mark.parametrize("payments", [0, 1, 12])
def test_small_month_plants_fewer_without_crashing(payments):
    month, _ = generate_month(1, payments=payments)
    assert sum(len(r.planted) for r in plan_rounds(month, NONE, CATALOGUE, Random(1))) < 30


def test_errors_can_be_replayed_alone_with_the_same_records():
    month, _ = generate_month(1)
    first = plan_rounds(month, NONE, CATALOGUE, Random(1))[0]
    singles = first.alone()
    assert [r.planted[0].record_id for r in singles] == [p.record_id for p in first.planted]
    assert all(len(run_checks(r.month)) == 1 for r in singles)


@pytest.mark.parametrize("batching", ["daily", "single"])
def test_a_normal_month_always_has_room_for_all_thirty(batching):
    for seed in range(1, 41):
        month, _ = generate_month(seed, batching=batching)
        rounds = plan_rounds(month, NONE, CATALOGUE, Random(seed))
        assert sum(len(r.planted) for r in rounds) == 30
        records = [(p.type, p.record_id) for r in rounds for p in r.planted]
        assert len(set(records)) == 30


def test_refund_errors_in_shared_settlements_show_without_a_refund_list():
    from dataclasses import replace
    for seed in range(1, 41):
        month, _ = generate_month(seed)
        for r in plan_rounds(month, NONE, ["refund_twice"], Random(seed)):
            found = run_checks(replace(r.month, refunds=None))
            assert {(f.type, f.record_id) for f in found} == {(p.type, p.record_id) for p in r.planted}


def test_errors_are_never_hidden_on_records_with_real_problems():
    for seed in range(1, 11):
        month, _ = generate_month(seed)
        real = plan_rounds(month, NONE, ["gst_wrong", "failed_settled", "settled_less"], Random(seed), per_type=1)[0].month
        wrong = {i for f in run_checks(real) for i in f.related}
        for r in plan_rounds(real, NONE, CATALOGUE, Random(seed + 1)):
            assert not any(p.related & wrong for p in r.planted)
