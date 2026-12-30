"""blindspot month | test | serve | export | evaluate | draft-connector"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from random import Random

from .catalogue import CATALOGUE
from .connectors import CONNECTORS
from .generate import LOOKALIKES, generate_month
from .month import Month, rupees
from .planting import plan_rounds
from .session import NothingToTest, run_session

STATUS = {"seen": "sees", "partly": "PARTLY", "blind": "BLIND", "halts": "HALTS",
          "not_testable": "not testable", "not_planted": "no room to test"}


def _month(args) -> int:
    c, rng = CONNECTORS[args.agent], Random(args.seed)
    month, _ = generate_month(args.seed, payments=args.payments, batching=c.batching, rates=c.rates,
                              lookalikes=LOOKALIKES - c.cannot_show)
    planted = ()
    if args.real_errors:
        kinds = rng.sample(list(CATALOGUE), min(args.real_errors, len(CATALOGUE)))
        rounds = plan_rounds(month, frozenset(), kinds, rng, per_type=1)
        if rounds:
            month, planted = rounds[0].month, rounds[0].planted
    args.out.parent.mkdir(parents=True, exist_ok=True)
    month.save(args.out)
    truth = [{"type": p.type, "record_id": p.record_id, "amount": p.amount} for p in planted]
    args.out.with_suffix(".truth.json").write_text(json.dumps(truth, indent=1), encoding="utf-8")
    print(f"Wrote {len(month.payments)} payments with {len(planted)} real errors to {args.out}")
    return 0


def print_result(r: dict) -> None:
    print(f"\n{r['month']} | {r['payments']} payments | {r['agent']} | {r['planted']} errors hidden | {r['seconds']} s\n")
    for row in r["map"]:
        print(f"  {row['title']:<28}{STATUS[row['status']]:<16}{row['caught']} of {row['planted']}")
    if r["items"]:
        print("\nCheck these before signing")
    for i in r["items"]:
        print(f"  {i['record_id']:<20} {rupees(i['amount']):>14}  {i['message']}{'  [agent missed it]' if i['agent_missed'] else ''}")
    for gap in r["gaps"]:
        print(f"\nNot checked: {gap}")
    if r["match_rate"]["agent"] is not None:
        print(f"\nMatched: {r['match_rate']['agent']:.1%} as the agent claims it, {r['match_rate']['checked']:.1%} after our checks")
    print(f"\n{r['decision']}" + (f": {r['why']}" if r["why"] else ""))
    print(r["limits"])


def _test(args) -> int:
    try:
        print_result(run_session(args.agent, Month.load(args.month), args.seed, args.out))
    except NothingToTest as error:
        print(error, file=sys.stderr)
        return 1
    return 0


SAMPLES = Path(__file__).resolve().parents[1] / "data" / "sample_results"


def _serve(args) -> int:
    import uvicorn

    from .web.app import create_app
    if not list(args.results.glob("*.json")) and SAMPLES.exists():
        shutil.copytree(SAMPLES, args.results, dirs_exist_ok=True)  # so resolving never edits the saved samples
        print("No results of your own yet, so this shows the saved samples.")
    print(f"Open http://127.0.0.1:{args.port}")
    uvicorn.run(create_app(args.results), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


def _export(args) -> int:
    from .web.app import export_site
    export_site(args.results, args.out)
    print(f"Wrote {args.out / 'index.html'}")
    return 0


def _evaluate(args) -> int:
    from .evaluate import evaluate
    first, last = (int(n) for n in args.seeds.split("-"))
    r = evaluate(range(first, last + 1))
    for key, n in r["types"].items():
        print(f"  {CATALOGUE[key].title:<28}{n['found']} of {n['true']}")
    print(f"\nFound {r['found']} of {r['true']} hidden errors in {r['months']} months. False alarms: {r['false_alarms']}, "
          f"worth ₹{r['rupees_wrongly_flagged']:,.2f}. Precision {r['precision']:.1%}, recall {r['recall']:.1%}.")
    return 0


def _draft(args) -> int:
    from . import ai
    samples = {p.name: p.read_text(encoding="utf-8") for p in args.sample}
    for name, body in samples.items():
        if len(body) > 8000:
            samples[name] = body[:8000]
            print(f"Only the first 8,000 characters of {name} are sent.")
    try:
        draft = ai.draft_connector(args.readme.read_text(encoding="utf-8"), samples, ai.RecordedClient())
    except (ai.NoRecording, ai.AIUnavailable, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"connector_{args.name}.py").write_text(draft["connector"], encoding="utf-8")
    (args.out / f"driver_{args.name}.py").write_text(draft["driver"], encoding="utf-8")
    print(f"Wrote connector_{args.name}.py and driver_{args.name}.py to {args.out}. Neither has been run.\n"
          "Read both files, then move them to private/ to use them.")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles cannot print ₹ otherwise
    parser = argparse.ArgumentParser(prog="blindspot", description="Finds the errors your reconciliation agent cannot see.")
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("month", help="make a synthetic month")
    p.add_argument("--agent", choices=CONNECTORS, required=True, help="whose format the month must fit")
    p.add_argument("--seed", type=int, default=5)
    p.add_argument("--payments", type=int, default=214)
    p.add_argument("--real-errors", type=int, default=3)
    p.add_argument("--out", type=Path, required=True)
    p.set_defaults(run=_month)

    p = commands.add_parser("test", help="test one agent on one month")
    p.add_argument("--agent", choices=CONNECTORS, required=True)
    p.add_argument("--month", type=Path, required=True)
    p.add_argument("--seed", type=int, default=9)
    p.add_argument("--out", type=Path, default=Path("results"))
    p.set_defaults(run=_test)

    p = commands.add_parser("serve", help="open the results page on this computer")
    p.add_argument("--results", type=Path, default=Path("results"))
    p.add_argument("--port", type=int, default=8321)
    p.set_defaults(run=_serve)

    p = commands.add_parser("export", help="write the pages as files any host can serve")
    p.add_argument("--results", type=Path, default=Path("results"))
    p.add_argument("--out", type=Path, default=Path("site"))
    p.set_defaults(run=_export)

    p = commands.add_parser("evaluate", help="score BlindSpot's own checks")
    p.add_argument("--seeds", default="1-20", help="first-last, e.g. 1001-1040")
    p.set_defaults(run=_evaluate)

    p = commands.add_parser("draft-connector", help="ask Claude to draft a connector for a new agent")
    p.add_argument("--name", required=True)
    p.add_argument("--readme", type=Path, required=True)
    p.add_argument("--sample", type=Path, action="append", default=[], help="a sample input file; repeat for more")
    p.add_argument("--out", type=Path, default=Path("drafts"))
    p.set_defaults(run=_draft)

    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
