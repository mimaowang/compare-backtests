import json
import subprocess
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

from compare_backtests import review


ROOT = Path(__file__).resolve().parents[1]
WINDOW = {"panel": "FULL", "start": "2024-01-01", "end": "2024-05-05", "costs": "net"}
HISTORY = {(date(2024, 1, 1) + timedelta(days=i)).isoformat(): i % 3 for i in range(140)}


def card(key, **changes):
    return {"id": key, "cohort": "local", "family": "allocation", "status": "pass", **changes}


class LocalEngine(unittest.TestCase):
    def test_readme_pipe_no_fitness_or_sharpe_text_and_json(self):
        cmd = [sys.executable, "-B", "-E", "-S"]
        fixture = subprocess.run([*cmd, "examples/local_backtest.py"], cwd=ROOT, capture_output=True,
                                 text=True, check=True).stdout
        batch = json.loads(fixture)
        self.assertTrue(all("fitness" not in c and "sharpe" not in c for c in batch["candidates"]))
        for flags in ([], ["--json"]):
            out = subprocess.run([*cmd, "-m", "compare_backtests", "review", "-", *flags], cwd=ROOT,
                                 input=fixture, capture_output=True, text=True, check=True).stdout
            if flags:
                self.assertEqual(json.loads(out), review(batch))
                x = json.loads(out)["experiments"][0]
                self.assertEqual((x["verdict"], x["tradeoffs"]["all-equity"]), ("fixed", ["returns"]))
                self.assertEqual(x["deltas"]["all-equity"], {"returns": -.1, "drawdown": -.1})
            else:
                self.assertIn("FIXED | WEIGH TRADEOFFS", out)

    def test_missing_return_does_not_establish_overall_improvement(self):
        a = card("a", drawdown=.2)
        b = card("b", drawdown=.1)
        trial = {"result":"b","controls":["a"],"change":"hold cash","goal":{"metric":"drawdown"}}
        out = review({"candidates":[a,b],"evaluation":WINDOW,"experiments":[trial]})["experiments"][0]
        self.assertEqual((out["verdict"],out["action"]), ("beats_controls","check_missing_metrics"))
        self.assertIn("returns",out["missing_metrics"]["a"])
        self.assertNotIn("fitness",out["missing_metrics"]["a"])

    def test_missing_target_not_a_gain_optional_fitness_is_compared_if_reported(self):
        a, b = card("a", drawdown=.2, returns=.08, sharpe=1.1, turnover=.2), card("b", drawdown=.1, returns=.08, sharpe=1.1, turnover=.2)
        trial = {"result":"b","controls":["a"],"change":"hold cash","goal":{"metric":"drawdown"}}
        data = {"candidates":[a,b],"evaluation":WINDOW,"experiments":[trial]}
        self.assertEqual(review(data)["experiments"][0]["action"],"keep_result")
        a["fitness"] = .9
        self.assertEqual(review(data)["experiments"][0]["missing_metrics"]["a"],["fitness"])
        trial["goal"] = {"metric":"fitness"}
        self.assertEqual(review(data)["experiments"][0]["verdict"],"need_evidence")

    def test_correlation_is_not_a_ranking_without_sharpe(self):
        for changes in ({}, {"sharpe":1.4,"fitness":1.0}):
            a, b = card("a", **changes), card("b")
            out = review({"candidates":[a,b]}, {"a":HISTORY,"b":HISTORY})
            self.assertCountEqual(out["representatives"], ["a","b"])
            self.assertEqual(out["pass_pairs"][0]["relation"],"same_direction")
            self.assertFalse(out["alternatives"])

    def test_tied_sharpe_does_not_reward_reporting_fitness(self):
        a, b = card("a", sharpe=1.4), card("b", sharpe=1.4)
        data, pnl = {"candidates":[a,b]}, {"a":HISTORY,"b":HISTORY}
        self.assertEqual(review(data,pnl)["alternatives"][0]["priority"]["field"],"id")
        b["fitness"] = 1.1
        self.assertCountEqual(review(data,pnl)["representatives"],["a","b"])

    def test_both_shortlist_paths_respect_explicit_context(self):
        for differing in ({"panel":"TEST"},{"end":"2024-06-20"},{"costs":"gross"},{}):
            for partial in (False, True):
                with self.subTest(differing=differing, partial=partial):
                    v = {"panel":"FULL"} if partial else {**WINDOW, **differing}
                    a,b = card("a", evaluation=WINDOW, sharpe=1.2, returns=.1), card("b", evaluation=v, sharpe=1.1, returns=.1)
                    data,pnl = {"candidates":[a,b]}, {"a":HISTORY,"b":HISTORY}
                    out = review(data,pnl)
                    matched = not partial and not differing
                    self.assertEqual(bool(out["alternatives"]), matched)
                    if matched:
                        self.assertEqual(out["pass_pairs"][0]["n"],126)
                        self.assertEqual(out["pass_pairs"][0]["last"],WINDOW["end"])
                    a.update(status="fail", failed_checks=["turnover"], role="fast", seeks=["slow"], rationale="early")
                    b.update(family="carry",role="slow",seeks=["fast"],rationale="stable")
                    self.assertEqual(bool(review(data,pnl)["blends"]),matched)

    def test_legacy_and_incomplete_windows_are_not_paired_with_explicit_windows(self):
        for v in (None, {}, {"panel":"FULL"}):
            a,b = card("a",sharpe=1.2), card("b",sharpe=1.1,evaluation=WINDOW)
            if v is not None:
                a["evaluation"] = v
            self.assertFalse(review({"candidates":[a,b]},{"a":HISTORY,"b":HISTORY})["pass_pairs"])

    def test_out_of_window_days_cannot_supply_missing_evidence(self):
        a,b = card("a",sharpe=1.2),card("b",sharpe=1.1)
        data = {"evaluation":{**WINDOW,"end":"2024-05-04"}, "candidates":[a,b]}
        p, = review(data,{"a":HISTORY,"b":HISTORY})["pass_pairs"]
        self.assertEqual((p["n"],p["relation"]),(125,"short_overlap"))
