"""Check a month someone edited by hand, then score it against their own list. Nothing is saved and no agent runs."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, fields
from datetime import date
from pathlib import Path

from .catalogue import CATALOGUE, MONTH_ONLY, gaps
from .connectors.base import AgentRun
from .month import _RECORDS, Month
from .signoff import TITLES, OpenItem, decide, open_items, trace

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "months" / "friend_sample.json"
MAX_BYTES = 2_000_000
MAX_MISTAKES = 50


class BadUpload(ValueError):
    """Something the person can fix, in words they can act on."""


def _json(text: str) -> object:
    if not text.strip():
        raise BadUpload("The file is empty.")
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        if "delimiter" in error.msg or "Extra data" in error.msg:
            why = "Look for a missing comma there or on the line above, or a comma inside a number."
        elif "Invalid control character" in error.msg or "Unterminated string" in error.msg:
            why = "A closing quote \" is probably missing."
        else:
            why = "Look for a missing quote or value, or an extra comma there or on the line above."
        raise BadUpload(f"Line {error.lineno} can't be read. {why}") from error
    except (ValueError, RecursionError) as error:
        raise BadUpload("The file can't be read. Start again from the sample and change only a few values.") from error


def _check_value(where: str, name: str, kind: str, value: object) -> None:
    if kind == "int" and type(value) is not int:
        raise BadUpload(f'{where}: "{name}" must be a whole number, without quotes, commas or decimals.')
    if kind in ("str", "date") and not isinstance(value, str):
        raise BadUpload(f'{where}: "{name}" must be text inside quotes.')
    if kind == "date":
        try:
            date.fromisoformat(value)
        except ValueError as error:
            raise BadUpload(f'{where}: "{name}" must be a date like 2026-08-31.') from error


def read_upload(raw: str | bytes) -> Month:
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise BadUpload("This is not a text file we can read. In Notepad, save it with the encoding UTF-8.") from error
    data = _json(raw)
    if not isinstance(data, dict):
        raise BadUpload("This doesn't look like a copy of records.json.")
    for table, kind in _RECORDS.items():
        if table not in data:
            raise BadUpload(f'The "{table}" list is missing from the file.')
        rows = data[table]
        if rows is None and table == "refunds":
            continue
        if not isinstance(rows, list):
            raise BadUpload(f'"{table}" must be a list of records.')
        want = {f.name: f.type for f in fields(kind)}
        for n, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise BadUpload(f'In "{table}", row {n} is not a full {{ ... }} block.')
            named = isinstance(row.get("id"), str)
            where = f'In "{table}", {row["id"] if named else f"row {n}"}'
            for name, type_name in want.items():
                if name not in row:
                    raise BadUpload(f'{where}: "{name}" is missing.')
                _check_value(where, name, type_name, row[name])
            if extra := sorted(set(row) - set(want)):
                raise BadUpload(f'{where}: "{extra[0]}" is not a field we know.')
    _check_value("At the end of the file", "as_of", "date", data.get("as_of"))
    rates = data.get("rates")
    if rates is not None and not (isinstance(rates, dict) and set(rates) == {"bps", "flat"} and all(
            isinstance(r, dict) and all(type(v) is int for v in r.values()) for r in rates.values())):
        raise BadUpload('"rates" at the end of the file was changed in a way we can\'t read. Copy it back from the sample.')
    return Month.from_data(data | {"rates": rates})


def _items(month: Month) -> list[OpenItem]:
    return open_items(month, AgentRun((), None, 0), [], judged=False)


def _public(item: OpenItem) -> dict:
    row = asdict(item)
    return {k: row[k] for k in ("id", "type", "record_id", "amount", "message")} | {"title": TITLES[item.type]}


def check_upload(raw: str | bytes) -> dict:
    month = read_upload(raw)
    items, missing = _items(month), gaps(month)
    traced, wrong = trace(month)
    ids = {p.id for p in month.payments}
    matched, problem = len(ids & traced - wrong), len(ids & wrong)
    return {"agent": None, "map": [], "month": month.as_of.strftime("%B %Y"),  # the same names as a saved result
            "payments": len(month.payments), "items": [_public(i) for i in items], "gaps": missing,
            "dots": {"matched": matched, "problem": problem, "waiting": len(month.payments) - matched - problem},
            "types": len(CATALOGUE) + len(MONTH_ONLY),
            "decision": decide(gate_passed=True, clean_halted=False, items=items, gaps=missing)}


def _links(months: list[Month]) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """For each id: the records it stands for, and the settlements it sits in."""
    exact, loose = defaultdict(set), defaultdict(set)
    for month in months:
        for p in month.payments:
            exact[p.id].add(p.id)
            exact[p.order_id].add(p.id)
        for o in month.orders:
            exact[o.id].add(o.id)
        for r in (*(month.refunds or ()), *month.lines):
            exact[r.id].add(r.payment_id)
        for s in month.settlements:
            banks = {b.id for b in month.bank_for(s)}
            for i in {s.id} | banks:
                exact[i] |= {s.id} | banks
        for b in month.bank:
            exact[b.id].add(b.id)
        for l in month.lines:
            for i in (l.id, l.payment_id):
                loose[i].add(l.settlement_id)
    return exact, loose


def score_upload(raw: str | bytes, mistakes: list[tuple[str, str]]) -> dict:
    """Pair each listed mistake with one finding. A person still has the last word, because the same record
    can be flagged for another reason."""
    month = read_upload(raw)
    mistakes = [(record.strip(" \t\r\n\",'"), note.strip()) for record, note in mistakes]
    if not mistakes:
        raise BadUpload("Add at least one mistake.")
    if len(mistakes) > MAX_MISTAKES:
        raise BadUpload(f"List {MAX_MISTAKES} mistakes or fewer.")
    # The sample is included so that the id of a deleted record is still known.
    exact, loose = _links([month, Month.load(SAMPLE)])
    for record, _ in mistakes:
        if not record:
            raise BadUpload("Every mistake needs the id of the record you changed.")
        if record not in exact:
            raise BadUpload(f"We can't find {record} in your file. Copy the id exactly as it is written there.")
    left, pairs = _items(month), {}
    for reach in (exact, loose):  # every exact match first, so a looser one can't take its finding
        for n, (record, _) in enumerate(mistakes):
            hit = None if n in pairs else next((i for i in left if i.record_id in reach[record]), None)
            if hit:
                pairs[n] = hit
                left.remove(hit)
    explained = set().union(*(exact[record] for record, _ in mistakes))
    return {"hidden": len(mistakes), "found": len(pairs),
            "mistakes": [{"id": record, "note": note, "item": _public(pairs[n]) if n in pairs else None}
                         for n, (record, note) in enumerate(mistakes)],
            "others": [_public(i) for i in left if i.record_id not in explained]}


def answer(text: str, mistakes: str | None = None) -> str:
    """The same two answers as the server, for the hosted page, which runs this file in the visitor's browser."""
    try:
        if mistakes is None:
            return json.dumps(check_upload(text))
        return json.dumps(score_upload(text, [(m["id"], m["note"]) for m in json.loads(mistakes)]))
    except BadUpload as error:
        return json.dumps({"detail": str(error)})
