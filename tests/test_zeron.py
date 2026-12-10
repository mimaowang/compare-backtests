import io
import json
import unittest
from pathlib import Path

from compare_backtests import review
from compare_backtests.zeron import read_zeron


CONTEXT = {"period": "full-IS", "required_checks": ["LOW_FITNESS","SELF_CORRELATION"],
           "families": {"demo": {"role":"fast","seeks":["slow"],"rationale":"Early signal."}}}


def raw():
    return {"candidate_key":"v1","family":"demo","status":"ok","alpha_id":"private-id-example",
            "expression":"not-needed-by-the-reader","settings":{"instrumentType":"EQUITY","region":"USA","universe":"TOP3000","delay":1},
            "metrics":{"sharpe":1.4,"fitness":1.04,"returns":.07},
            "check_raw":{"is":{"checks":[{"name":"LOW_FITNESS","result":"PASS"},{"name":"SELF_CORRELATION","result":"PASS"}]}},
            "precheck_submit_ready":True}


def parse(*rows, context=None):
    return read_zeron(io.StringIO("\n".join(map(json.dumps,rows))), CONTEXT if context is None else context)


class UpstreamReader(unittest.TestCase):
    def test_import_only_the_fields_used(self):
        batch = parse(raw())
        card, = batch["candidates"]
        self.assertEqual((card["id"],card["cohort"],card["status"]),("v1","EQUITY/USA/TOP3000/D1/full-IS","pass"))
        self.assertEqual(card["role"],"fast")
        output = json.dumps(batch)
        for text in ("private-id-example","not-needed-by-the-reader","precheck_submit_ready","alpha_id"):
            self.assertNotIn(text,output)

    def test_optimistic_summary_with_missing_or_pending_gate(self):
        for result in ("absent","PENDING","WARNING"):
            with self.subTest(result=result):
                row = raw()
                checks = row["check_raw"]["is"]["checks"]
                if result == "absent":
                    checks.pop()
                else:
                    checks[-1]["result"] = result
                result_batch = review(parse(row))
                self.assertEqual((result_batch["pending"],result_batch["representatives"]),(["v1"],[]))

    def test_no_raw_record_never_passes(self):
        row = raw()
        del row["check_raw"]
        self.assertEqual(parse(row)["candidates"][0]["status"],"pending")

    def test_missing_metric_keeps_incomplete_record_out_of_the_ranking(self):
        row = raw()
        row["metrics"]["returns"] = None
        self.assertEqual(review(parse(row))["pending"], ["v1"])

    def test_root_checks_are_supported_and_map_performance_failures(self):
        row = raw()
        checks = row["check_raw"]["is"]["checks"]
        checks[0]["result"] = "FAIL"
        row["check_raw"] = {"checks":checks}
        batch = parse(row)
        self.assertEqual(batch["candidates"][0]["failed_checks"],["fitness"])
        self.assertEqual(review(batch)["failed_components"],["v1"])

    def test_unlisted_extra_risk_failure_still_excludes_component(self):
        row = raw()
        row["check_raw"]["is"]["checks"].append({"name":"CONCENTRATED_WEIGHT","result":"FAIL"})
        parsed = review(parse(row))
        self.assertEqual(parsed["other_failures"],["v1"])
        self.assertEqual(parsed["failure_details"]["v1"]["checks"],["concentrated_weight"])

    def test_missing_check_does_not_disguise_risk_failure_as_component(self):
        row = raw()
        row["check_raw"]["is"]["checks"] = [{"name":"LOW_FITNESS","result":"FAIL"}]
        parsed = review(parse(row))
        self.assertEqual(parsed["pending"],["v1"])
        self.assertFalse(parsed["failed_components"])

    def test_conflicting_check_entries_are_unresolved(self):
        row = raw()
        row["check_raw"]["is"]["checks"].append({"name":"LOW_FITNESS","result":"FAIL"})
        self.assertEqual(parse(row)["candidates"][0]["status"],"pending")

    def test_later_row_supersedes_old_pass_even_for_an_error(self):
        row = raw()
        error = {k:row[k] for k in ("candidate_key","family","settings")}
        error.update(status="error", error={"message":"ignored private error text"})
        batch = parse(row,error)
        self.assertEqual(len(batch["candidates"]),1)
        self.assertEqual(review(batch)["pending"],["v1"])
        self.assertNotIn("ignored private error text",json.dumps(batch))
        self.assertEqual(review(parse(error,row))["representatives"],["v1"])

    def test_distinct_delay_and_test_period_are_not_pooled(self):
        rows = [raw(),raw(),raw()]
        rows[1]["candidate_key"],rows[1]["settings"]["delay"] = "delay0",0
        rows[2]["candidate_key"],rows[2]["settings"]["testPeriod"] = "holdout","P1Y"
        self.assertEqual(review(parse(*rows))["pass_pairs"],[])

    def test_context_and_malformed_lines_have_actionable_errors(self):
        for context in ({},{"period":"IS","required_checks":[]},{"period":"","required_checks":["A"]}):
            with self.subTest(context=context), self.assertRaises(ValueError):
                parse(raw(), context=context)
        with self.assertRaisesRegex(ValueError,"line 2"):
            read_zeron(io.StringIO(json.dumps(raw())+"\nnot-json"),CONTEXT)

    def test_native_and_upstream_produce_identical_experiment_outcomes(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "outcomes.json"
        native = json.loads(path.read_text(encoding="utf-8"))
        gate_names = {"sharpe": "LOW_SHARPE", "fitness": "LOW_FITNESS",
                      "low_sub_universe_sharpe": "LOW_SUB_UNIVERSE_SHARPE"}
        ctx = {"period": "demo", "required_checks": list(gate_names.values()),
               **{k: native[k] for k in ("evaluation", "experiments", "known_families")}}
        rows = []
        for c in native["candidates"]:
            c["cohort"] = "EQUITY/USA/TOP3000/D1/demo"
            row = raw()
            row.update(candidate_key=c["id"], family=c["family"],
                       metrics={m: c[m] for m in ("sharpe", "fitness", "returns", "turnover", "drawdown")})
            raw_checks = []
            for label, name in gate_names.items():
                gate = c.get("gates", {}).get(name, {})
                raw_checks.append({"name": name, **{k: gate[k] for k in ("value", "limit") if k in gate},
                                   "result": "FAIL" if label in c.get("failed_checks", []) else "PASS"})
            row["check_raw"] = {"is": {"checks": raw_checks}}
            rows.append(row)
        output = review(parse(*rows, context=ctx))
        self.assertEqual(output, review(native))
        self.assertNotIn("not-needed-by-the-reader", json.dumps(output))
        del rows[1]["check_raw"]["is"]["checks"][-1]["limit"]
        self.assertEqual(review(parse(*rows, context=ctx))["experiments"][0]["verdict"], "need_evidence")
