"""Score BlindSpot's own checks on months it was not built on, honest look-alikes included."""
from __future__ import annotations

from collections import Counter
from random import Random

from .catalogue import CATALOGUE, run_checks
from .generate import generate_month
from .planting import plan_rounds


def evaluate(seeds: range) -> dict:
    true, found, wrong, wrongly_flagged = Counter(), Counter(), 0, 0
    for seed in seeds:
        month, _ = generate_month(seed, batching="daily" if seed % 2 else "single")
        cases = [(month, ())] + [(r.month, r.planted) for r in plan_rounds(month, frozenset(), CATALOGUE, Random(seed))]
        for case, planted in cases:
            real = {(p.type, p.record_id) for p in planted}
            true.update(kind for kind, _ in real)
            for f in run_checks(case):
                if (f.type, f.record_id) in real:
                    found[f.type] += 1
                else:
                    wrong += 1
                    wrongly_flagged += f.amount
    hits, total = found.total(), true.total()
    return {"months": len(seeds), "true": total, "found": hits, "false_alarms": wrong,
            "precision": hits / (hits + wrong) if hits + wrong else 1.0, "recall": hits / total if total else 1.0,
            "rupees_wrongly_flagged": wrongly_flagged / 100,
            "types": {k: {"true": true[k], "found": found[k]} for k in CATALOGUE}}
