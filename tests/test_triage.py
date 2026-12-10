import io
import math
import unittest
from datetime import date, timedelta

from compare_backtests import read_pnl, review


def card(key, **extra):
    return {"id": key, "cohort": "same-evaluation", "family": key, "status": "pass",
            "sharpe": 1.5, "fitness": 1.1, "returns": .07, "failed_checks": [], **extra}


def series(values, start=0):
    day = date(2023, 1, 1) + timedelta(days=start)
    return {(day + timedelta(days=i)).isoformat(): x for i, x in enumerate(values)}


def legs():
    return [card("a", status="fail", failed_checks=["sharpe", "fitness"], sharpe=.9, fitness=.7,
                 role="fast", seeks=["slow"], rationale="Gets information sooner."),
            card("b", status="fail", failed_checks=["turnover"], role="slow", seeks=["fast"],
                 rationale="Trades less often.")]


X = [math.sin(math.tau * i / 12) for i in range(144)]
Y = [math.cos(math.tau * i / 12) for i in range(144)]


class Representatives(unittest.TestCase):
    def test_direct_near_copy_uses_stronger_representative(self):
        pool = [card("weak", sharpe=1.4), card("strong", sharpe=1.6)]
        out = review({"candidates": pool}, {"weak": series(X), "strong": series([2*x+1 for x in X])})
        self.assertEqual(out["representatives"], ["strong"])
        alt, = out["alternatives"]
        self.assertEqual((alt["id"], alt["instead_of"]), ("weak", "strong"))
        self.assertEqual(alt["priority"], {"field":"sharpe","kept":1.6,"alternate":1.4})
        self.assertAlmostEqual(alt["evidence"]["r"], 1.)
        self.assertEqual(alt["evidence"]["n"], 144)

    def test_priority_ties_and_order_are_deterministic(self):
        cards = [card("last", fitness=1.01), card("second"), card("first")]
        histories = {c["id"]: series(X) for c in cards}
        result = review({"candidates": cards}, histories)
        self.assertEqual(result, review({"candidates": cards[::-1]}, histories))
        self.assertEqual(result["representatives"], ["first"])
        self.assertEqual({s["instead_of"] for s in result["alternatives"]}, {"first"})
        self.assertEqual({s["id"]: s["priority"]["field"] for s in result["alternatives"]},
                         {"second":"id","last":"fitness"})

    def test_no_transitive_merge(self):
        rows = [card("a", sharpe=2), card("b", sharpe=1.8), card("c", sharpe=1.6)]
        out = review({"candidates": rows}, {"a": series(X), "b": series([x+y for x,y in zip(X,Y)]), "c": series(Y)})
        self.assertEqual(out["representatives"], ["a", "c"])
        self.assertEqual(out["alternatives"][0]["id"], "b")
        self.assertFalse(any(p["ids"] == ["b", "c"] for p in out["pass_pairs"]))

    def test_inverse_is_reported_not_silently_merged(self):
        out = review({"candidates": [card("a"), card("b")]}, {"a":series(X), "b":series([-x for x in X])})
        self.assertEqual(out["representatives"], ["a", "b"])
        self.assertEqual(out["pass_pairs"][0]["relation"], "inverse")

    def test_no_comparison_across_cohorts(self):
        out = review({"candidates": [card("a"), card("b", cohort="other")]}, {"a":series(X), "b":series(X)})
        self.assertCountEqual(out["representatives"], ["a", "b"])
        self.assertFalse(out["pass_pairs"])

    def test_family_and_platform_self_correlation_are_not_pair_evidence(self):
        rows = [card(k, family="shared", self_correlation=.05) for k in ("a", "b")]
        out = review({"candidates": rows})
        p, = out["pass_pairs"]
        self.assertEqual((p["relation"], p["n"], p["r"]), ("missing_pnl", 0, None))
        self.assertEqual(out["representatives"], ["a", "b"])

    def test_minimum_common_observations_and_window(self):
        rows = {"candidates": [card("a"), card("b")]}
        for n, expected in ((125, "short_overlap"), (126, "same_direction")):
            with self.subTest(n=n):
                hist = series(X[:n])
                pair, = review(rows, {"a": hist, "b": hist})["pass_pairs"]
                self.assertEqual((pair["n"],pair["relation"],pair["first"],pair["last"]),
                                 (n,expected,min(hist),max(hist)))
                self.assertEqual(pair["r"] is None, n == 125)

    def test_only_shared_finite_dates_count_never_impute_zero(self):
        rows = {"candidates": [card("a"), card("b")]}
        first, later = series(X), series(X, start=18)
        later[min(later)] = None
        p, = review(rows, {"a":first, "b":later})["pass_pairs"]
        self.assertEqual((p["n"], p["relation"]), (125, "short_overlap"))
        p, = review(rows, {"a": series(X), "b": series(Y, start=300)})["pass_pairs"]
        self.assertEqual((p["n"], p["first"], p["r"]), (0, None, None))

    def test_flat_is_undefined_not_zero(self):
        p, = review({"candidates": [card("a"), card("b")]}, {"a":series(X), "b":series([0]*144)})["pass_pairs"]
        self.assertEqual((p["n"],p["relation"],p["r"]), (144,"constant_series",None))


class ComplementTrials(unittest.TestCase):
    def run_legs(self, rows, pnl=True, tried=None):
        return review({"candidates": rows, "tried_pairs": tried or []}, {"a":series(X),"b":series(Y)} if pnl else {})

    def test_failed_legs_get_one_proposal_not_a_pass(self):
        a, b = legs()
        out = self.run_legs([a,b])
        trial, = out["blends"]
        self.assertEqual((trial["action"],trial["ids"],trial["rationales"]), ("test_once",["a","b"],[a["rationale"],b["rationale"]]))
        self.assertAlmostEqual(trial["evidence"]["r"], 0.)
        self.assertEqual(out["representatives"], [])
        self.assertEqual(out["failed_components"], ["a","b"])

    def test_ledger_is_order_independent_and_no_second_trial(self):
        out = self.run_legs(legs(), tried=[["b","a"],["old","older"]])
        self.assertEqual([p["action"] for p in out["blends"]], ["already_tried"])

    def test_missing_data_is_an_explicit_action(self):
        trial, = self.run_legs(legs(), pnl=False)["blends"]
        self.assertEqual((trial["action"],trial["evidence"]["r"]), ("need_evidence",None))

    def test_high_absolute_correlation_not_a_trial(self):
        for values, label in ((X,"same_direction"), ([-x for x in X],"inverse")):
            with self.subTest(label=label):
                trial, = review({"candidates":legs()}, {"a":series(X), "b":series(values)})["blends"]
                self.assertEqual((trial["action"],trial["evidence"]["relation"]),("do_not_pair",label))

    def test_gate_and_hypothesis_conditions(self):
        for changes in ({"status":"pending"}, {"failed_checks":["sharpe","concentrated_weight"]},
                        {"failed_checks":["sub_universe"]}, {"failed_checks":["self_correlation"]},
                        {"returns":0}, {"sharpe":-0.1}, {"seeks":["unrelated"]},
                        {"seeks":[]}, {"family":"b"}, {"cohort":"different"}):
            with self.subTest(changes=changes):
                a,b = legs()
                a.update(changes)
                self.assertFalse(self.run_legs([a,b])["blends"])

    def test_one_passing_leg_is_allowed_but_not_two(self):
        a,b = legs()
        a.update(status="pass",sharpe=1.5,fitness=1.1,failed_checks=[])
        self.assertEqual(self.run_legs([a,b])["blends"][0]["action"], "test_once")
        b.update(status="pass",failed_checks=[])
        self.assertFalse(self.run_legs([a,b])["blends"])

    def test_set_aside_includes_known_reason(self):
        rows = [card("r",status="fail",failed_checks=["concentrated_weight"]), card("s",status="fail",failed_checks=["sharpe"],sharpe=0)]
        out = self.run_legs(rows)
        self.assertEqual(out["other_failures"],["r","s"])
        self.assertEqual(out["failure_details"]["r"],{"checks":["concentrated_weight"],"reason":"nonperformance_failure"})
        self.assertEqual(out["failure_details"]["s"]["reason"], "nonpositive_sharpe_or_return")

    def test_a_passing_alternative_does_not_trigger_a_second_blend(self):
        a,b = legs()
        a.update(status="pass",sharpe=1.6,fitness=1.2,failed_checks=[])
        alt = {**a,"id":"alternative","sharpe":1.4}
        result = review({"candidates":[a,alt,b]}, {"a":series(X),"alternative":series(X),"b":series(Y)})
        self.assertEqual(result["alternatives"][0]["id"],"alternative")
        self.assertEqual([p["ids"] for p in result["blends"]],[["a","b"]])


class FileContract(unittest.TestCase):
    def test_blank_is_missing_real_zero_is_data(self):
        csv = "date,id,daily_pnl\n2024-01-01,a,\n2024-01-02,a,0\n2024-01-02,b,3\n"
        self.assertEqual(read_pnl(io.StringIO(csv)), {"a":{"2024-01-02":0.0},"b":{"2024-01-02":3.0}})

    def test_reject_duplicate_date_nonfinite_and_bad_header(self):
        head, row = "date,id,daily_pnl\n", "2024-02-01,a,1\n"
        for bad in (head+row+row, head+"2024-02-01,a,NaN\n", head+"2024-02-31,a,3\n", "date,id,cumulative\n"+row):
            with self.subTest(csv=bad), self.assertRaises(ValueError):
                read_pnl(io.StringIO(bad))

    def test_reject_contradictory_and_duplicate_versions(self):
        for change in ({"status":"pass","failed_checks":["fitness"]}, {"status":"fail","failed_checks":[]},
                       {"sharpe":float("inf")}, {"seeks":["slow"],"role":"fast"}, {"status":"ok"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review({"candidates":[card("a",**change)]})
        with self.assertRaisesRegex(ValueError,"duplicate"):
            review({"candidates":[card("a"),card("a")]})
