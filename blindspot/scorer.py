"""Turn blind runs into a map of what an agent can and cannot see."""
from __future__ import annotations

from dataclasses import dataclass
from random import Random

from .catalogue import CATALOGUE, Planted
from .connectors.base import AgentRun, Connector
from .month import Month
from .planting import Round, plan_rounds
from .runner import run_agent


@dataclass(frozen=True)
class Outcome:
    planted: Planted
    result: str  # caught | halted | missed
    said: str
    what: str  # the planted error in one sentence, for people


@dataclass(frozen=True)
class TypeRow:
    type: str
    planted: int
    caught: int
    halted: int
    status: str  # seen | partly | blind | halts | not_testable | not_planted
    outcomes: tuple[Outcome, ...]


class ConnectionFault(RuntimeError):
    """We could not tell what the agent meant. That is our fault, so nothing may be blamed on the agent."""


def check_understood(run: AgentRun) -> None:
    for flag in run.flags:
        if not flag.record_ids:
            raise ConnectionFault(f"BlindSpot could not tell which record the agent meant by: {flag.reason[:200]}")


def _score(planted: Planted, what: str, run: AgentRun, clean: AgentRun) -> Outcome:
    if run.halted:
        return Outcome(planted, "halted", run.halted, what)
    old = set(clean.flags)
    for flag in run.flags:
        if flag not in old and flag.record_ids & planted.related:
            return Outcome(planted, "caught", flag.reason, what)
    said = next((run.notes[i] for i in (planted.record_id, *sorted(planted.related)) if i in run.notes), "Nothing reported")
    return Outcome(planted, "missed", said, what)


def _run_round(connector: Connector, clean: AgentRun, round_: Round, stray: list[str]) -> list[Outcome]:
    # Enough time for a slow run, without letting an agent that hangs hold up thirty reruns for a minute each.
    run = run_agent(connector, round_.month, timeout=min(60, max(10, clean.seconds * 5)))
    check_understood(run)
    hidden = frozenset(i for p in round_.planted for i in p.related)
    stray += [f.reason for f in run.flags if f not in clean.flags and not f.record_ids & hidden]
    if run.halted and len(round_.planted) > 1:  # find out which error stops it
        return [o for one in round_.alone() for o in _run_round(connector, clean, one, stray)]
    return [_score(p, _describe(p, round_.month), run, clean) for p in round_.planted]


def _describe(planted: Planted, month: Month) -> str:
    return next((f.message for f in CATALOGUE[planted.type].check(month) if f.record_id == planted.record_id), "")


def _status(planted: int, caught: int, halted: int) -> str:
    if not planted:
        return "not_planted"
    if halted:
        return "halts"
    return "seen" if caught == planted else "partly" if caught else "blind"


def blind_spot_map(connector: Connector, month: Month, clean: AgentRun, seed: int) -> list[TypeRow]:
    flagged = frozenset(i for f in clean.flags for i in f.record_ids)
    types = [t for t in CATALOGUE if t not in connector.cannot_show]
    stray: list[str] = []
    outcomes = [o for r in plan_rounds(month, flagged, types, Random(seed)) for o in _run_round(connector, clean, r, stray)]
    if len(stray) > sum(o.result == "caught" for o in outcomes):
        raise ConnectionFault("BlindSpot probably reads this agent's answers wrongly: most of its new flags were on "
                              f"records we had not touched, such as: {stray[0][:200]}")
    rows = []
    for key in CATALOGUE:
        mine = tuple(o for o in outcomes if o.planted.type == key)
        caught, halted = (sum(o.result == word for o in mine) for word in ("caught", "halted"))
        status = "not_testable" if key in connector.cannot_show else _status(len(mine), caught, halted)
        rows.append(TypeRow(key, len(mine), caught, halted, status, mine))
    return rows
