"""The whole test for one agent and one month, saved as one JSON result."""
from __future__ import annotations

import copy
import json
import time
from dataclasses import asdict
from pathlib import Path

from .catalogue import CATALOGUE, MONTH_ONLY, gaps
from .connectors import CONNECTORS
from .connectors.base import AgentRun
from .gate import GateRule, check_gate
from .month import Month
from .runner import run_agent
from .scorer import ConnectionFault, blind_spot_map, check_understood
from .signoff import TITLES, OpenItem, decide, match_rates, open_items

LIMITS = (f"This covers {len(CATALOGUE) + len(MONTH_ONLY)} error types only. "
          f"The agent was tested on {len(CATALOGUE)} of them.")


class NothingToTest(ValueError):
    pass


def run_session(agent: str, month: Month, seed: int, out: Path) -> dict:
    if not month.payments:
        raise NothingToTest("This month has no payments to test.")
    connector, start = CONNECTORS[agent], time.perf_counter()
    clean = run_agent(connector, month)
    gate = check_gate(connector, month, clean)
    rules, rows = list(gate.rules), []
    if gate.passed and not clean.halted:
        name = "Answers understood"
        try:
            check_understood(clean)
            rows = blind_spot_map(connector, month, clean, seed)
            rules.append(GateRule(name, True, "Every flag the agent raised was traced to a record"))
        except ConnectionFault as error:
            rules.append(GateRule(name, False, str(error)))
    trusted = all(r.passed for r in rules) and not clean.halted
    # Our own findings don't depend on the connection, so they are shown either way.
    items = open_items(month, clean if trusted else AgentRun((), None, 0), rows, judged=trusted)
    claimed, checked = match_rates(month, clean) if trusted else (None, None)
    missing = gaps(month)
    untested = sum(r.status == "not_planted" for r in rows)
    if untested:
        missing.append(f"This month is too small to test the agent on {untested} of the {len(rows)} error types.")
    result = {
        "agent": agent,
        "month": month.as_of.strftime("%B %Y"),
        "payments": len(month.payments),
        "planted": sum(r.planted for r in rows),
        "seconds": round(time.perf_counter() - start, 1),
        "gate": {"passed": trusted, "rules": [asdict(r) for r in rules]},
        "halted": clean.halted,
        "why": None if trusted else clean.halted or "; ".join(r.detail for r in rules if not r.passed),
        "map": [{"type": r.type, "title": TITLES[r.type], "status": r.status, "planted": r.planted, "caught": r.caught,
                 "halted": r.halted, "examples": [{"record": o.planted.record_id, "amount": o.planted.amount,
                                                   "what": o.what, "result": o.result, "said": o.said}
                                                  for o in r.outcomes]} for r in rows],
        "items": [asdict(i) | {"title": TITLES[i.type]} for i in items],
        "gaps": missing,
        "match_rate": {"agent": claimed, "checked": checked},
        "decision": decide(gate_passed=trusted, clean_halted=bool(clean.halted), items=items, gaps=missing),
        "limits": LIMITS,
    }
    save_result(result, out)
    return result


def save_result(result: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{result['agent']}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


def resolve(result: dict, item_id: str, reason: str) -> dict:
    """Close one item with a written reason and decide again. The input is not changed."""
    if not reason.strip():
        raise ValueError("Write a reason before resolving this.")
    new = copy.deepcopy(result)
    item = next((i for i in new["items"] if i["id"] == item_id), None)
    if item is None:
        raise ValueError("That item is not in this result.")
    item["resolution"] = reason.strip()
    items = [OpenItem(**{k: v for k, v in i.items() if k != "title"}) for i in new["items"]]
    new["decision"] = decide(gate_passed=new["gate"]["passed"], clean_halted=bool(new["halted"]), items=items,
                             gaps=new["gaps"])
    return new
