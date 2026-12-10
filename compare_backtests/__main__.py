"""A file-to-stdout command. Try: python -m compare_backtests review --help."""

import argparse
import json
import sys
from contextlib import nullcontext

from .core import CUTOFF, read_pnl, review
from .zeron import read_zeron


def _evidence(p):
    value = "unknown" if p["r"] is None else f"{p['r']:+.3f}"
    if p["r"] is not None and round(abs(p["r"]), 3) == CUTOFF:
        value = f"{p['r']:+}"  # A rounded 0.6998 must not look like an exact 0.70.
    window = f" | {p['first']}..{p['last']}" if p["first"] else ""
    return f"r={value} | n={p['n']}{window} | {p['relation']}"


def _metric(name, value, *, delta=False):
    if value is None:
        return "?"
    relative = name in ("returns", "turnover", "drawdown")
    value = value * 100 if relative else value
    digits = f"{value:+.8g}" if delta else f"{value:.8g}"
    return digits + (("pp" if delta else "%") if relative else "")


def _outcome_lines(x):
    ids = [*x["controls"], x["result"]]
    title = x["verdict"].replace("_", " ").upper()
    if x["verdict"] == "beats_controls":
        title = "BEATS BOTH" if x["kind"] == "blend" else "BEATS CONTROL"
    yield (f"{x['kind'].upper()}  {' + '.join(x['controls'])} -> {x['result']} | {title} | "
           + x["action"].replace("_", " ").upper())
    yield "  Change: " + x["change"]
    if "evaluation" in x:
        e = x["evaluation"]
        yield (f"  {x['cohort']} | {e['panel']} {e['start']}..{e['end']} | {e['costs']}"
               f" | result checks: {x['result_status']}")
    if x.get("reason"):
        yield "  Reason: " + x["reason"]
    for i, context in x.get("contexts", {}).items():
        e = context["evaluation"]
        window = f"{e['panel']} {e['start']}..{e['end']} | {e['costs']}" if e else "missing evaluation"
        yield f"    {i}: {context['cohort']} | {window}"
    goal = x["goal"]
    if "check" in goal and x.get("gates"):
        if any("sharpe" in x["metrics"][i] for i in ids):
            yield "  Overall Sharpe: " + " -> ".join(_metric("sharpe", x["metrics"][i].get("sharpe")) for i in ids)
        yield f"  {goal['check']} ({goal['prefer']} is better; negative margin misses):"
        for i, g in x["gates"].items():
            if g:
                yield (f"    {i}: {g['value']:g} vs limit {g['limit']:g} | margin {g['margin']:+g}"
                       f" | {g['result']}")
            else:
                yield f"    {i}: no usable measurement"
    elif "metric" in goal and "metrics" in x:
        m = goal["metric"]
        yield f"  Target {m}: " + " | ".join(f"{i} {_metric(m, x['metrics'][i].get(m))}" for i in ids)
        if len(x["controls"]) == 2 and x.get("best_controls"):
            yield "    Best standalone on target: " + ", ".join(x["best_controls"])
    for i, d in x.get("deltas", {}).items():
        yield f"  vs {i}: " + (", ".join(f"{m} {_metric(m, delta, delta=True)}" for m, delta in d.items())
                                or "no shared summary metrics")
        if x["tradeoffs"][i]:
            yield "    Worse: " + ", ".join(x["tradeoffs"][i])
        if x["missing_metrics"][i]:
            yield "    Not measured: " + ", ".join(x["missing_metrics"][i])
    if x.get("remaining_failures"):
        yield "  Still fails: " + ", ".join(x["remaining_failures"])


def render(report):
    lines = ["RETAIN  " + (", ".join(report["representatives"]) or "(none)")]
    for alt in report["alternatives"]:
        rank = alt["priority"]
        lines.append(f"ALTERNATE  {alt['id']} -> {alt['instead_of']} | {_evidence(alt['evidence'])}"
                     f" | {rank['field']} {rank['kept']} vs {rank['alternate']} (kept first)")
    kept = set(report["representatives"])
    for pair in report["pass_pairs"]:
        if pair["relation"] == "same_direction":
            if all(i in kept for i in pair["ids"]):
                lines.append(f"SIMILAR  {' / '.join(pair['ids'])} | {_evidence(pair)} | retained both: incomplete ranking metrics")
            continue  # The selected link is already printed; JSON includes every comparison.
        a, b = pair["ids"]
        label = "NEED DATA" if pair["r"] is None else "COMPARE"
        lines.append(f"{label}  {a} / {b} | {_evidence(pair)}")
    labels = {"test_once": "TRY ONCE", "already_tried": "ALREADY TRIED",
              "await_result": "AWAIT RESULT", "need_evidence": "NEED DATA", "do_not_pair": "SKIP PAIR"}
    for pair in report["blends"]:
        a, b = pair["ids"]
        lines.append(f"{labels[pair['action']]}  {a} + {b} | {_evidence(pair['evidence'])}")
        lines.extend(f"  {i}: {why}" for i, why in zip(pair["ids"], pair["rationales"]))
    for name, label in (("failed_components", "COMPONENT ONLY"), ("other_failures", "SET ASIDE")):
        for key in report[name]:
            detail = report["failure_details"][key]
            lines.append(f"{label}  {key} | {detail['reason']} | failed: {', '.join(detail['checks'])}")
    if report["pending"]:
        lines.append("PENDING  " + ", ".join(report["pending"]))
    if "families" in report:
        shortlist, lines = lines, []
        for trial in report["experiments"]:
            if lines:
                lines.append("")
            lines.extend(_outcome_lines(trial))
        f = report["families"]
        if lines:
            lines.append("")
        lines.append("FAMILIES  (declared mechanisms, not a correlation test)")
        if not f["history_provided"]:
            lines.append("  No pre-batch family inventory; new vs existing is unknown.")
        for field, label in (("new", "NEW FAMILIES"), ("improved", "IMPROVED KNOWN VERSIONS")):
            rows = f[field]
            lines.append(f"  {label}: " + ("; ".join(f"{k}: {', '.join(rows[k])}" for k in sorted(rows)) or
                         ("(none)" if f["history_provided"] else "(unknown)")))
        for field, label in (("blends", "TESTED BLENDS"), ("blend_revisions", "BLEND REVISIONS"),
                             ("other_passes", "OTHER KNOWN PASSES"),
                             ("unclassified", "UNCLASSIFIED PASSES")):
            if f[field]:
                lines.append(f"  {label}: " + ", ".join(f[field]))
        lines.extend(["", "SHORTLIST  (representatives and possible future trials)", *shortlist])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="compare-backtests",
                                     description="Read the outcome of a revision or blend and review a shortlist offline.")
    subs = parser.add_subparsers(dest="command", required=True)
    native = subs.add_parser("review", help="read a normalized JSON batch")
    external = subs.add_parser("from-zeron", help="read the zeron-G miner's local results.jsonl export")
    for command in (native, external):
        command.add_argument("input", help="input file, or - for standard input")
        command.add_argument("--pnl", help="optional date,id,daily_pnl CSV (daily changes)")
        command.add_argument("--json", action="store_true", help="write structured decisions to stdout")
    external.add_argument("--context", required=True, help="JSON period, required checks and optional family notes")
    args = parser.parse_args(argv)
    try:
        with (nullcontext(sys.stdin) if args.input == "-" else open(args.input, encoding="utf-8-sig")) as stream:
            if args.command == "review":
                batch = json.load(stream)
            else:
                with open(args.context, encoding="utf-8-sig") as config:
                    batch = read_zeron(stream, json.load(config))
        series = None
        if args.pnl:
            with open(args.pnl, encoding="utf-8-sig", newline="") as pnl:
                series = read_pnl(pnl)
        result = review(batch, series)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) if args.json else render(result))
        return 0
    except (OSError, ValueError) as exc:
        parser.exit(2, f"compare-backtests: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
