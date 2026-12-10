"""Compare a measured revision or blend with its declared controls."""

from decimal import Decimal
from graphlib import TopologicalSorter

from .values import day, names, number, text


# Direction of the named objective; drawdown is a positive loss magnitude.
METRICS = {"sharpe": 1, "fitness": 1, "returns": 1, "turnover": -1, "drawdown": -1}


def _diff(a, b):
    # Preserve decimal units from the export, e.g. 0.88 - 1.02 = -0.14.
    return float(Decimal(str(a)) - Decimal(str(b)))


def _evaluation(raw):
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("evaluation must describe panel, start, end and costs")
    if not all(text(raw.get(k)) for k in ("panel", "start", "end", "costs")):
        return None
    start, end = day(raw["start"]), day(raw["end"])
    if start > end:
        raise ValueError("evaluation start cannot follow end")
    return {"panel": raw["panel"].strip().upper(), "start": start, "end": end, "costs": raw["costs"]}


def evaluations_for(batch, cards):
    return {k: _evaluation(c.get("evaluation", batch.get("evaluation"))) for k, c in cards.items()}


def _contract(spec):
    if not isinstance(spec, dict) or not text(spec.get("result")) or not text(spec.get("change")):
        raise ValueError("each experiment needs a result version and a description of the change")
    controls = names(spec.get("controls"), "experiment.controls")
    result = spec["result"]
    if len(controls) not in (1, 2) or len(set([result, *controls])) != len(controls) + 1:
        raise ValueError(f"{result}: result and its one or two controls must be distinct versions")
    goal = spec.get("goal")
    if isinstance(goal, dict) and set(goal) == {"metric"} and text(goal["metric"]) and goal["metric"] in METRICS:
        return dict(goal)
    if (len(controls) == 1 and isinstance(goal, dict) and set(goal) == {"check", "prefer"}
            and text(goal["check"]) and goal["prefer"] in ("higher", "lower")):
        return dict(goal)
    raise ValueError(f"{result}: declare a supported goal metric or, for a revision, a check and its direction")


def _gate(card, name, direction):
    data = card.get("gates", {})
    if not isinstance(data, dict):
        raise ValueError(f"{card['id']}: gates must map check names to observations")
    g = data.get(name)
    if not isinstance(g, dict) or g.get("result") not in ("pass", "fail"):
        return None
    v, limit = g.get("value"), g.get("limit")
    if not number(v) or not number(limit):
        return None
    label = {"LOW_SHARPE": "sharpe", "LOW_FITNESS": "fitness"}.get(name, name.lower())
    if g["result"] == "pass" and label in card.get("failed_checks", []):
        return None
    margin = direction * _diff(v, limit)  # positive is clearance, negative is shortfall
    # At equality the upstream decision wins: many exports round the displayed value.
    if ((g["result"] == "pass" and margin < 0) or
            (g["result"] == "fail" and (margin > 0 or card["status"] == "pass"))):
        return None
    return {"value": v, "limit": limit, "margin": margin, "result": g["result"]}


def _repair(before, after, direction):
    if before["result"] != "fail":
        return "not_failed_before"
    gain = direction * _diff(after["value"], before["value"])
    if after["result"] == "pass":
        if gain <= 0:
            return "threshold_only" if before["limit"] != after["limit"] else "no_measured_gain"
        old_margin = direction * _diff(after["value"], before["limit"])
        if old_margin < 0:
            return "threshold_assisted"
        if old_margin == 0 and direction * _diff(after["limit"], before["limit"]) < 0:
            return "at_old_boundary"
        return "fixed"
    return "closer" if gain > 0 and after["margin"] > before["margin"] else "not_fixed"


def _compare(spec, goal, cards, evaluations):
    key, controls = spec["result"], list(spec["controls"])
    ids = [*controls, key]
    kind = "revision" if len(controls) == 1 else "blend"
    x = {"result": key, "controls": controls, "kind": kind, "goal": goal, "change": spec["change"],
         "comparable": False, "result_status": cards[key]["status"] if key in cards else None,
         "verdict": "need_evidence", "action": "collect_evidence"}
    missing = [i for i in ids if i not in cards]
    if missing:
        return {**x, "reason": "missing version: " + ", ".join(missing)}
    contexts = {i: {"cohort": cards[i]["cohort"], "evaluation": evaluations[i]} for i in ids}
    if len({cards[i]["cohort"] for i in ids}) != 1:
        return {**x, "verdict": "not_comparable", "action": "match_controls", "reason": "different cohorts",
                "contexts": contexts}
    if any(evaluations[i] is None for i in ids):
        return {**x, "reason": "missing panel, dates or cost convention", "contexts": contexts}
    if any(evaluations[i] != evaluations[key] for i in controls):
        return {**x, "verdict": "not_comparable", "action": "match_controls",
                "reason": "different panels, evaluation dates or cost conventions", "contexts": contexts}
    if kind == "revision" and cards[key]["family"] != cards[controls[0]]["family"]:
        return {**x, "verdict": "not_comparable", "action": "match_controls",
                "reason": "a revision must use the same declared mechanism as its control"}
    x.update(comparable=True, evaluation=evaluations[key], cohort=cards[key]["cohort"])
    pending = [i for i in ids if cards[i]["status"] == "pending"]
    if pending:
        return {**x, "reason": "unresolved upstream checks: " + ", ".join(pending)}

    observed = {i: {m: cards[i][m] for m in METRICS if cards[i].get(m) is not None} for i in ids}
    deltas = {i: {m: _diff(observed[key][m], observed[i][m]) for m in METRICS
                  if m in observed[key] and m in observed[i]} for i in controls}
    costs = {i: [m for m, delta in d.items() if METRICS[m] * delta < 0] for i, d in deltas.items()}
    # Fitness belongs to the exporting engine. If none of these runs reports
    # it, it is not a hidden requirement for improving a different metric.
    expected = [m for m in METRICS if m != "fitness" or goal.get("metric") == m
                or any(m in values for values in observed.values())]
    incomplete = {i: [m for m in expected if m not in d] for i, d in deltas.items()}
    x.update(metrics=observed, deltas=deltas, tradeoffs=costs, missing_metrics=incomplete,
             remaining_failures=list(cards[key].get("failed_checks", [])))
    if "metric" in goal:
        m = goal["metric"]
        if any(m not in d for d in deltas.values()):
            return {**x, "reason": "missing target metric: " + m}
        best = max(METRICS[m] * observed[i][m] for i in controls)
        x["best_controls"] = [i for i in controls if METRICS[m] * observed[i][m] == best]
        verdict = "beats_controls" if all(METRICS[m] * d[m] > 0 for d in deltas.values()) else "no_gain"
    else:
        direction = 1 if goal["prefer"] == "higher" else -1
        gates = {i: _gate(cards[i], goal["check"], direction) for i in ids}
        x["gates"] = gates
        if any(g is None for g in gates.values()):
            return {**x, "reason": "missing or inconsistent check measurement: " + goal["check"]}
        verdict = _repair(gates[controls[0]], gates[key], direction)

    if verdict in ("beats_controls", "fixed"):
        if cards[key]["status"] != "pass":
            action = "review_other_failures" if verdict == "fixed" else "review_failed_checks"
        elif any(costs.values()):
            action = "weigh_tradeoffs"
        elif any(incomplete.values()):
            action = "check_missing_metrics"
        else:
            action = "keep_result"
    elif verdict == "closer":
        action = "still_below_target"
    elif verdict in ("threshold_assisted", "threshold_only", "at_old_boundary", "no_measured_gain"):
        action = "review_threshold_change"
    elif verdict == "not_failed_before":
        action = "check_original_goal"
    else:
        action = "stop_this_change"
    return {**x, "verdict": verdict, "action": action}


def _families(cards, evaluations, experiments, known):
    by_result = {x["result"]: x for x in experiments}
    # A second version of a blend is still derived from that blend, even when
    # results arrived out of order. A cycle cannot be a before/after experiment.
    parents = {k: x["controls"] for k, x in by_result.items()}
    from_blend = set()
    for key in TopologicalSorter(parents).static_order():
        controls = parents.get(key, [])
        if len(controls) == 2 or any(i in from_blend for i in controls):
            from_blend.add(key)
    new, improved, other, uncertain, blends, blend_versions = {}, {}, [], [], [], []
    for key, c in sorted(cards.items()):
        x = by_result.get(key)
        if x and x["kind"] == "blend":
            if x["comparable"] and x["verdict"] != "need_evidence":
                blends.append(key)
            elif c["status"] == "pass":
                uncertain.append(key)
            continue  # Combining two mechanisms doesn't establish a third.
        if c["status"] != "pass":
            continue
        e = evaluations[key]
        if (known is None or not e or e["panel"] not in ("IS", "FULL")
                or (x and x["verdict"] in ("need_evidence", "not_comparable"))):
            uncertain.append(key)
        elif key in from_blend:
            blend_versions.append(key)
        elif c["family"] not in known:
            new.setdefault(c["family"], []).append(key)
        elif x and x["action"] == "keep_result":
            improved.setdefault(c["family"], []).append(key)
        else:
            other.append(key)
    return {"history_provided": known is not None, "new": new, "improved": improved,
            "other_passes": other, "blends": blends, "blend_revisions": blend_versions, "unclassified": uncertain}


def experiment_report(batch, cards, evaluations):
    if "experiments" not in batch and "known_families" not in batch:
        return {}
    specs = batch.get("experiments", [])
    if not isinstance(specs, list):
        raise ValueError("experiments must be a list")
    history = set(names(batch["known_families"], "known_families")) if "known_families" in batch else None
    outcomes, seen = [], set()
    for spec in specs:
        goal = _contract(spec)
        key = spec["result"]
        if key in seen:
            raise ValueError(f"{key}: one declared experiment per result version")
        seen.add(key)
        outcomes.append(_compare(spec, goal, cards, evaluations))
    return {"experiments": outcomes, "families": _families(cards, evaluations, outcomes, history)}
