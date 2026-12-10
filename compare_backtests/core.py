"""Post-backtest decisions. Inputs contain measurements, never expressions."""

import csv
from itertools import combinations
from statistics import correlation

from .outcomes import evaluations_for, experiment_report
from .values import day as _day, names as _names, number as _number, text as _text


PERFORMANCE_FAILURES = {"fitness", "sharpe", "turnover"}
MIN_DAYS = 126
CUTOFF = 0.70


def read_pnl(stream):
    """Read date,id,daily_pnl. Blank observations remain missing, never zero."""
    reader = csv.DictReader(stream)
    if not {"date", "id", "daily_pnl"} <= set(reader.fieldnames or ()):
        raise ValueError("P&L CSV requires date,id,daily_pnl (daily increments)")
    series, seen = {}, set()
    for row in reader:
        try:
            day, key = _day(row["date"]), row["id"]
            if not _text(key) or (key, day) in seen:
                raise ValueError("empty id or duplicate id/date")
            seen.add((key, day))
            if row["daily_pnl"] not in ("", None):
                value = float(row["daily_pnl"])
                if not _number(value):
                    raise ValueError("non-finite daily P&L")
                series.setdefault(key, {})[day] = value
        except (TypeError, ValueError) as exc:
            raise ValueError(f"P&L CSV line {reader.line_num}: {exc}") from exc
    return series


def _index(batch):
    if not isinstance(batch, dict) or not isinstance(batch.get("candidates"), list):
        raise ValueError("batch requires a candidates list")
    cards = {}
    for row in batch["candidates"]:
        if not isinstance(row, dict) or not all(_text(row.get(k)) for k in ("id", "cohort", "family")):
            raise ValueError("each candidate requires an id, cohort and family")
        key = row["id"]
        if key in cards:
            raise ValueError(f"duplicate candidate version: {key}")
        status = row.get("status")
        failures = _names(row.get("failed_checks", []), f"{key}.failed_checks")
        if status not in ("pass", "fail", "pending"):
            raise ValueError(f"{key}: expected pass, fail or pending")
        if (status == "fail" and not failures) or (status == "pass" and failures):
            raise ValueError(f"{key}: status disagrees with failed_checks")
        for measure in ("sharpe", "fitness", "returns"):
            value = row.get(measure)
            if value is not None and not _number(value):
                raise ValueError(f"{key}: expected finite {measure}")
        for measure in ("drawdown", "turnover"):
            value = row.get(measure)
            if value is not None and (not _number(value) or value < 0):
                raise ValueError(f"{key}: {measure} must be a nonnegative fraction")
        seeks = _names(row.get("seeks", []), f"{key}.seeks")
        if (seeks or row.get("role") is not None) and not _text(row.get("role")):
            raise ValueError(f"{key}: role required for complement matching")
        if seeks and not _text(row.get("rationale")):
            raise ValueError(f"{key}: state why another role could help in rationale")
        cards[key] = row
    raw_pairs = batch.get("tried_pairs", [])
    if not isinstance(raw_pairs, list):
        raise ValueError("tried_pairs must be a list")
    tried = set()
    for ids in raw_pairs:
        if (not isinstance(ids, list) or len(ids) != 2 or not all(_text(i) for i in ids)
                or ids[0] == ids[1]):
            raise ValueError("tried_pairs entries must name two distinct version IDs")
        # A ledger can include earlier versions no longer in this shortlist.
        tried.add(tuple(sorted(ids)))
    return cards, tried


def _measure(a, b, series):
    x, y = series.get(a, {}), series.get(b, {})
    days = sorted(x.keys() & y.keys())
    info = {"ids": sorted((a, b)), "n": len(days),
            "first": days[0] if days else None, "last": days[-1] if days else None, "r": None}
    if not x or not y:
        kind = "missing_pnl"
    elif len(days) < MIN_DAYS:
        kind = "short_overlap"
    else:
        xs, ys = [x[d] for d in days], [y[d] for d in days]
        if min(xs) == max(xs) or min(ys) == max(ys):
            kind = "constant_series"
        else:
            r = correlation(xs, ys)
            info["r"] = r
            kind = ("same_direction" if r >= CUTOFF else
                    "inverse" if r <= -CUTOFF else "below_cutoff")
    return {**info, "relation": kind}


def _component_decision(row):
    if row["status"] == "pending":
        return "unresolved_checks"
    if row["status"] == "fail" and set(row["failed_checks"]) - PERFORMANCE_FAILURES:
        return "nonperformance_failure"
    if row.get("sharpe") is None or row.get("returns") is None:
        return "missing_sharpe_or_return"
    if row["sharpe"] <= 0 or row["returns"] <= 0:
        return "nonpositive_sharpe_or_return"
    if not row.get("seeks"):
        return "no_complement_notes"
    return "eligible_component"


def review(batch, series=None):
    """Review a shortlist and its declared experiments. Daily P&L is only for correlation."""
    cards, tried = _index(batch)
    evaluations = evaluations_for(batch, cards)
    outcomes = experiment_report(batch, cards, evaluations)

    def comparable(a, b):
        if cards[a]["cohort"] != cards[b]["cohort"]:
            return False
        if evaluations[a] is not None or evaluations[b] is not None:
            return evaluations[a] == evaluations[b]
        # Legacy, cohort-only exports are a supported input. An explicitly
        # incomplete window is not the same as opting into that convention.
        return all("evaluation" not in obj for obj in (batch, cards[a], cards[b]))
    awaiting = set()
    for trial in outcomes.get("experiments", []):
        if trial["kind"] == "blend" and trial["comparable"]:
            key = tuple(sorted(trial["controls"]))
            (awaiting if trial["result_status"] == "pending" else tried).add(key)
    series = {} if series is None else series
    # The importable API accepts the same missing-data semantics as the CSV reader.
    clean = {}
    for key in cards.keys() & series.keys():
        days = {}
        window = evaluations[key]
        for day, value in series[key].items():
            _day(day)
            if value is None:
                continue
            if not _number(value):
                raise ValueError(f"{key}: non-finite daily P&L on {day}")
            if window and not window["start"] <= day <= window["end"]:
                continue
            days[day] = value
        clean[key] = days

    observed = {}

    def pair(a, b):
        ids = tuple(sorted((a, b)))
        if ids not in observed:
            observed[ids] = _measure(*ids, clean)
        return observed[ids]

    def priority(a, b):
        left, right = cards[a], cards[b]
        if left.get("sharpe") is None or right.get("sharpe") is None:
            return None
        if left["sharpe"] != right["sharpe"]:
            return "sharpe"
        if (left.get("fitness") is None) != (right.get("fitness") is None):
            return None  # Just reporting a score does not make a version better.
        return "fitness" if left.get("fitness") != right.get("fitness") else "id"

    def order(i):
        c = cards[i]
        scores = (-c[m] if c.get(m) is not None else float("inf") for m in ("sharpe", "fitness"))
        return c["cohort"], *scores, i

    kept, alternatives, pass_pairs = [], [], []
    passing = sorted((i for i, c in cards.items() if c["status"] == "pass"),
                     key=order)
    for key in passing:
        peers = [i for i in kept if comparable(i, key)]
        measured = [(i, pair(key, i)) for i in peers]
        pass_pairs.extend(p for _, p in measured)
        close = [(i, p) for i, p in measured if p["relation"] == "same_direction" and priority(i, key)]
        if close:
            # Link only to a retained version with direct evidence, never via a chain.
            best, proof = max(close, key=lambda v: v[1]["r"])
            field = priority(best, key)
            alternatives.append({"id": key, "instead_of": best, "evidence": proof,
                                 "priority": {"field": field, "kept": cards[best][field], "alternate": cards[key][field]}})
        else:
            kept.append(key)

    decisions = {i: _component_decision(c) for i, c in cards.items()}
    kept_set = set(kept)
    eligible = sorted(i for i, reason in decisions.items()
                      if reason == "eligible_component" and (cards[i]["status"] == "fail" or i in kept_set))
    blends = []
    for a, b in combinations(eligible, 2):
        x, y = cards[a], cards[b]
        if (not comparable(a, b) or x["family"] == y["family"]
                or (x["status"] == y["status"] == "pass")
                or x["role"] not in y["seeks"] or y["role"] not in x["seeks"]):
            continue
        proof = pair(a, b)
        relation = proof["relation"]
        action = ("already_tried" if (a, b) in tried else
                  "await_result" if (a, b) in awaiting else
                  "test_once" if relation == "below_cutoff" else
                  "do_not_pair" if relation in ("same_direction", "inverse") else "need_evidence")
        blends.append({"ids": [a, b], "action": action, "evidence": proof,
                       "rationales": [x["rationale"], y["rationale"]]})

    eligible_set = set(eligible)
    return {"policy": {"min_common_days": MIN_DAYS, "correlation_cutoff": CUTOFF},
            "representatives": kept, "alternatives": alternatives, "pass_pairs": pass_pairs,
            "blends": blends,
            "failed_components": [i for i in eligible if cards[i]["status"] == "fail"],
            "other_failures": sorted(i for i, c in cards.items()
                                     if c["status"] == "fail" and i not in eligible_set),
            "failure_details": {i: {"reason": decisions[i], "checks": sorted(cards[i]["failed_checks"])}
                                for i in sorted(cards) if cards[i]["status"] == "fail"},
            "pending": sorted(i for i, c in cards.items() if c["status"] == "pending"), **outcomes}
