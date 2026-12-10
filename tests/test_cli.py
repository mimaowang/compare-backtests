import json
import subprocess
import sys
import unittest
from pathlib import Path

from compare_backtests.__main__ import _evidence


ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, "-B", "-E", "-S", "-m", "compare_backtests", *args],
                          cwd=ROOT, input=stdin, capture_output=True, text=True, check=False)


class EndToEnd(unittest.TestCase):
    def test_two_readers_produce_identical_demo_decisions(self):
        tail = ["--pnl","examples/daily_pnl.csv","--json"]
        native = run_cli("review","examples/batch.json",*tail)
        upstream = run_cli("from-zeron","examples/zeron_results.jsonl","--context","examples/zeron_context.json",*tail)
        self.assertEqual((native.returncode,upstream.returncode),(0,0),(native.stderr,upstream.stderr))
        out = json.loads(native.stdout)
        self.assertEqual(out,json.loads(upstream.stdout))
        self.assertEqual(out["representatives"],["ridge","mist"])
        self.assertEqual(out["alternatives"][0]["id"],"ridge-copy")
        self.assertEqual(out["pending"],["waiting"])
        self.assertEqual(out["other_failures"],["crowded"])
        trial, = out["blends"]
        self.assertEqual(trial["action"],"test_once")
        self.assertEqual((trial["evidence"]["n"],round(trial["evidence"]["r"],3)),(144,.177))

    def test_no_pnl_gets_a_specific_followup_not_a_false_pass(self):
        cmd = run_cli("review","examples/batch.json")
        self.assertEqual(cmd.returncode,0,cmd.stderr)
        self.assertIn("NEED DATA  drift + pulse",cmd.stdout)
        self.assertIn("missing_pnl",cmd.stdout)
        self.assertNotIn("TRY ONCE",cmd.stdout)

    def test_stdin_and_nonzero_exit(self):
        good = run_cli("review","-","--json",stdin='{"candidates":[]}')
        self.assertEqual(good.returncode,0,good.stderr)
        self.assertEqual(json.loads(good.stdout)["representatives"],[])
        bad = run_cli("review","-",stdin='{"candidates":[{"id":"broken"}]}')
        self.assertEqual(bad.returncode,2)
        self.assertIn("cohort",bad.stderr)
        self.assertEqual(bad.stdout,"")

    def test_roundoff_in_text_does_not_cross_the_cutoff(self):
        text = _evidence({"r":.6998,"n":144,"first":None,"last":None,"relation":"below_cutoff"})
        self.assertIn("r=+0.6998",text)

    def test_readme_outcomes_command_reports_decisions_and_costs(self):
        text_run = run_cli("review", "examples/outcomes.json")
        self.assertEqual(text_run.returncode, 0, text_run.stderr)
        for line in ("NOT FIXED | STOP THIS CHANGE", "Overall Sharpe: 1.58 -> 1.82",
                     "margin -0.07", "margin -0.14", "BEATS BOTH | WEIGH TRADEOFFS",
                     "Best standalone on target: spark", "returns -1pp",
                     "NEW FAMILIES: freight_bookings: jetty", "IMPROVED KNOWN VERSIONS: contract_rolls: birch-v2",
                     "TESTED BLENDS: spark-birch"):
            self.assertIn(line, text_run.stdout)
        json_run = run_cli("review", "examples/outcomes.json", "--json")
        self.assertEqual(json_run.returncode, 0, json_run.stderr)
        value = json.loads(json_run.stdout)
        self.assertEqual([x["verdict"] for x in value["experiments"]], ["not_fixed", "beats_controls", "beats_controls"])
        self.assertEqual(value["families"]["new"], {"freight_bookings": ["jetty"]})
