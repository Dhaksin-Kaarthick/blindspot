"""Three rules a connector must pass before BlindSpot blames an agent for anything."""
from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path
from random import Random

from .catalogue import CATALOGUE, payments_touched, run_checks
from .connectors.base import AgentRun, Connector
from .month import Month
from .planting import plan_rounds


@dataclass(frozen=True)
class GateRule:
    name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class GateResult:
    passed: bool
    rules: tuple[GateRule, ...]


def _nothing_lost(connector: Connector, month: Month) -> GateRule:
    types = [t for t in CATALOGUE if t not in connector.cannot_show]
    lost: set[str] = set()
    real = {f.record_id for f in run_checks(month)}  # errors already there: the files may not be able to hold them
    try:
        rounds = plan_rounds(month, frozenset(), types, Random(0), per_type=1)
        if not rounds:
            return GateRule("Nothing lost", True, "Not tested: this month is too small to hide errors in")
        for r in rounds:
            with tempfile.TemporaryDirectory(prefix="blindspot_") as tmp:
                ids = connector.write(r.month, Path(tmp))
                again = connector.read_back(Path(tmp), ids)
            want = {(p.type, p.record_id) for p in r.planted}
            got = {(f.type, f.record_id) for f in run_checks(again) if f.type in types and f.record_id not in real}
            lost |= {kind for kind, _ in want ^ got}
    except Exception as error:  # connector code may be AI-drafted: any fault is a failed rule
        return GateRule("Nothing lost", False, f"Converting the month failed: {type(error).__name__}: {error}")
    detail = "Every error can still be found in the agent's own files" if not lost else \
        f"Lost or changed when converting: {', '.join(sorted(lost))}"
    return GateRule("Nothing lost", not lost, detail)


def _known_results(connector: Connector) -> GateRule:
    try:
        expected, measured = connector.reference()
    except Exception as error:
        return GateRule("Known results reproduced", False, f"The agent's own sample could not run: {error}")
    same = expected == measured
    show = lambda d: ", ".join(f"{k} {v}" for k, v in d.items())
    detail = f"Matches the agent's own results: {show(measured)}" if same else \
        f"Expected {show(expected)}; got {show(measured)}"
    return GateRule("Known results reproduced", same, detail)


def _not_flagging_everything(month: Month, clean: AgentRun) -> GateRule:
    name = "Not flagging everything"
    if clean.halted:
        return GateRule(name, False, f"The agent stopped on the untouched month: {clean.halted}")
    touched = len(payments_touched(month, frozenset(i for f in clean.flags for i in f.record_ids)))
    return GateRule(name, touched * 2 <= len(month.payments),
                    f"{touched} of {len(month.payments)} payments flagged before any error was hidden")


def check_gate(connector: Connector, month: Month, clean: AgentRun) -> GateResult:
    rules = (_nothing_lost(connector, month), _known_results(connector), _not_flagging_everything(month, clean))
    return GateResult(all(r.passed for r in rules), rules)
