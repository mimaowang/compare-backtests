"""Two buy-and-hold allocations on invented monthly closes. Emit a batch on stdout."""

import json


# Opening value, then twelve month-end closes for one synthetic calendar year.
CLOSES = (100, 100, 96, 92, 88, 84, 80, 88, 94, 102, 106, 114, 120)
DRAWDOWN_LIMIT = 0.15


def run(version, equity_weight):
    # Invest once; cash earns nothing. No trading fees or rebalancing.
    nav = [(1 - equity_weight) + equity_weight * price / CLOSES[0] for price in CLOSES]
    peak, drawdown = nav[0], 0.0
    for value in nav:
        peak = max(peak, value)
        drawdown = max(drawdown, 1 - value / peak)
    drawdown = round(drawdown, 10)
    status = "pass" if drawdown <= DRAWDOWN_LIMIT else "fail"
    return {
        "id": version, "family": "equity_allocation", "cohort": "monthly-equity-and-cash",
        "status": status, "failed_checks": [] if status == "pass" else ["drawdown_limit"],
        "returns": round(nav[-1] / nav[0] - 1, 10), "drawdown": drawdown,
        "gates": {"drawdown_limit": {"result": status, "value": drawdown, "limit": DRAWDOWN_LIMIT}},
    }


def batch():
    return {
        "evaluation": {"panel": "FULL", "start": "2024-01-01", "end": "2024-12-31", "costs": "zero-fee-demo"},
        "candidates": [run("all-equity", 1.0), run("half-equity", 0.5)],
        "experiments": [{
            "result": "half-equity", "controls": ["all-equity"],
            "change": "Start with half the capital in cash to meet the 15% month-end drawdown limit.",
            "goal": {"check": "drawdown_limit", "prefer": "lower"},
        }],
    }


if __name__ == "__main__":
    print(json.dumps(batch()))
