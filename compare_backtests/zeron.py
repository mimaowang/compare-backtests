"""Read local results.jsonl rows from zeron-G/worldquant-alpha-research-agent."""

import json

from .values import number


_PERF = {"LOW_SHARPE": "sharpe", "LOW_FITNESS": "fitness",
         "HIGH_TURNOVER": "turnover", "LOW_TURNOVER": "turnover"}


def _check_rows(raw):
    raw = raw if isinstance(raw, dict) else {}
    inside = raw.get("is")
    records = (inside.get("checks") if isinstance(inside, dict) else None) or raw.get("checks")
    return records if isinstance(records, list) else []


def _checks(records, required):
    if not records:
        return "pending", []
    seen, failed, unresolved = {}, set(), False
    for item in records:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            unresolved = True
            continue
        name = item["name"].strip().upper()
        result = str(item.get("result", "")).strip().upper()
        if not name or result not in {"PASS", "FAIL"} or (name in seen and seen[name] != result):
            unresolved = True
        seen[name] = result
        if result == "FAIL":
            failed.add(_PERF.get(name, name.lower()))
    checks = sorted(failed)
    if unresolved or not required.issubset(seen):
        return "pending", checks
    return ("fail" if failed else "pass"), checks


def _observed_gates(records):
    """Keep numeric gate observations, not the raw platform response."""
    found = {}
    for item in records:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            continue
        key = item["name"].strip().upper()
        value, limit = item.get("value"), item.get("limit")
        if not key:
            continue
        observation = ({"value": value, "limit": limit, "result": str(item.get("result", "")).strip().lower()}
                       if number(value) and number(limit) else None)
        found[key] = observation if key not in found or found[key] == observation else None
    return {k: g for k, g in found.items() if g is not None}


def read_zeron(stream, context):
    """Convert one evaluation period; keep candidate keys but omit platform IDs and formulas."""
    if not isinstance(context, dict):
        raise ValueError("adapter context must be an object")
    period, checks = context.get("period"), context.get("required_checks")
    if not isinstance(period, str) or not period.strip():
        raise ValueError("adapter context requires a period label for this export")
    if not isinstance(checks, list) or not checks or not all(isinstance(k, str) and k.strip() for k in checks):
        raise ValueError("supply required_checks for this cohort; a successful run is not a pass")
    required = {k.strip().upper() for k in checks}
    notes = context.get("families", {})
    if not isinstance(notes, dict):
        raise ValueError("families must map each family to its complement notes")
    versions = {}
    for line_no, line in enumerate(stream, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("expected an object")
            settings = row["settings"]
            if not isinstance(settings, dict):
                raise ValueError("expected simulation settings")
            group = [settings[k] for k in ("instrumentType", "region", "universe")]
            delay = settings["delay"]
            if not all(isinstance(v, str) and v.strip() for v in group) or type(delay) is not int or delay < 0:
                raise ValueError("invalid instrumentType, region, universe or delay")
            cohort = "/".join([*group, f"D{delay}", period])
            if settings.get("testPeriod"):
                cohort += f"/testPeriod={settings['testPeriod']}"
            records = _check_rows(row.get("check_raw"))
            status, failures = _checks(records, required) if row.get("status") == "ok" else ("pending", [])
            metrics = row.get("metrics") or {}
            if not isinstance(metrics, dict):
                raise ValueError("metrics must be an object")
            if any(metrics.get(k) is None for k in ("sharpe", "fitness", "returns")):
                status = "pending"
            family = row["family"]
            note = notes.get(family, {})
            if not isinstance(note, dict):
                raise ValueError("invalid family note")
            # The upstream file is append-only. Use the last outcome, not the best outcome.
            versions[row["candidate_key"]] = {
                "id": row["candidate_key"], "family": family,
                "cohort": cohort, "status": status,
                "failed_checks": failures, **{k: metrics.get(k) for k in ("sharpe", "fitness", "returns")},
                **{k: metrics[k] for k in ("turnover", "drawdown") if metrics.get(k) is not None},
                "gates": _observed_gates(records),
                **{k: note[k] for k in ("role", "seeks", "rationale") if k in note},
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"results.jsonl line {line_no}: {exc}") from exc
    return {"candidates": list(versions.values()), "tried_pairs": context.get("tried_pairs", []),
            **{k: context[k] for k in ("evaluation", "known_families", "experiments") if k in context}}
