import json
import unittest
from pathlib import Path

from compare_backtests import review


FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "outcomes.json"


class Outcomes(unittest.TestCase):
    def setUp(self):
        self.batch = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.cards = {c["id"]: c for c in self.batch["candidates"]}
        self.child = self.cards["harbor-short"]
        self.gate = self.child["gates"]["LOW_SUB_UNIVERSE_SHARPE"]

    def experiment(self, index=0):
        return review(self.batch)["experiments"][index]

    def passes(self, value, limit):
        self.gate.update(result="pass", value=value, limit=limit)
        self.child.update(status="pass", failed_checks=[])

    def test_higher_headline_is_not_a_repair(self):
        x = self.experiment()
        self.assertEqual((x["verdict"], x["action"]), ("not_fixed", "stop_this_change"))
        self.assertEqual(x["deltas"]["harbor"]["sharpe"], .24)
        self.assertEqual([x["gates"][i]["margin"] for i in ("harbor", "harbor-short")], [-.07, -.14])

    def test_crossing_only_because_the_hurdle_fell(self):
        self.passes(.88, .86)
        x = self.experiment()
        self.assertEqual(x["verdict"], "threshold_only")
        self.assertNotIn("port_queues", review(self.batch)["families"]["improved"])

    def test_partial_gain_that_needed_an_easier_hurdle(self):
        self.passes(.92, .90)
        self.assertEqual(self.experiment()["verdict"], "threshold_assisted")

    def test_closer_is_not_fixed(self):
        self.gate.update(value=.96, limit=1)
        self.assertEqual(self.experiment()["verdict"], "closer")

    def test_fixed_target_does_not_clear_another_failure(self):
        self.passes(1.07, 1.02)
        self.child.update(status="fail", failed_checks=["concentrated_weight"])
        x = self.experiment()
        self.assertEqual((x["verdict"], x["action"]), ("fixed", "review_other_failures"))
        self.assertEqual(x["remaining_failures"], ["concentrated_weight"])

    def test_upper_limit_uses_the_other_direction(self):
        self.batch["experiments"][0]["goal"] = {"check": "HIGH_WEIGHT", "prefer": "lower"}
        for key, value, limit, status in [("harbor", .14, .10, "fail"), ("harbor-short", .09, .10, "pass")]:
            self.cards[key]["gates"] = {"HIGH_WEIGHT": {"value": value, "limit": limit, "result": status}}
            self.cards[key].update(status=status, failed_checks=["high_weight"] if status == "fail" else [])
        x = self.experiment()
        self.assertEqual(x["verdict"], "fixed")
        self.assertEqual(x["gates"]["harbor-short"]["margin"], .01)

    def test_combine_compares_with_both_controls_and_shows_cost(self):
        x = self.experiment(1)
        self.assertEqual((x["verdict"], x["action"]), ("beats_controls", "weigh_tradeoffs"))
        self.assertEqual([x["deltas"][i]["fitness"] for i in ("spark", "birch")], [.22, .25])
        self.assertIn("returns", x["tradeoffs"]["spark"])
        self.assertIn("drawdown", x["tradeoffs"]["birch"])

    def test_best_control_not_average_and_tie_is_not_a_win(self):
        for fit in (.89, .90):
            with self.subTest(fit=fit):
                self.cards["spark-birch"]["fitness"] = fit
                self.assertEqual(self.experiment(1)["verdict"], "no_gain")

    def test_different_panels_dates_costs_or_universe_are_not_compared(self):
        for key, value in (("panel", "TRAIN"), ("start", "2022-01-04"), ("end", "2024-01-02"), ("costs", "gross")):
            with self.subTest(key=key):
                self.child["evaluation"] = {**self.batch["evaluation"], key: value}
                self.assertEqual(self.experiment()["verdict"], "not_comparable")
        del self.child["evaluation"]
        self.child["cohort"] = "small"
        self.assertEqual(self.experiment()["verdict"], "not_comparable")

    def test_missing_result_gate_or_period_does_not_invent_evidence(self):
        self.batch["candidates"].remove(self.cards["spark-birch"])
        self.assertEqual(self.experiment(1)["verdict"], "need_evidence")
        del self.gate["value"]
        self.assertEqual(self.experiment()["verdict"], "need_evidence")
        del self.batch["evaluation"]
        self.assertEqual(self.experiment(2)["verdict"], "need_evidence")

    def test_pending_run_is_not_a_finished_comparison(self):
        self.cards["birch"]["status"] = "pending"
        self.assertEqual(self.experiment(1)["verdict"], "need_evidence")

    def test_discovery_revision_and_blend_are_distinct(self):
        f = review(self.batch)["families"]
        self.assertEqual(f["new"], {"freight_bookings": ["jetty"]})
        self.assertEqual(f["improved"], {"contract_rolls": ["birch-v2"]})
        self.assertEqual(f["blends"], ["spark-birch"])

    def test_unknown_history_is_not_empty_history_and_family_is_counted_once(self):
        self.batch["candidates"].append({**self.cards["jetty"], "id": "jetty-later"})
        self.assertEqual(review(self.batch)["families"]["new"], {"freight_bookings": ["jetty", "jetty-later"]})
        del self.batch["known_families"]
        f = review(self.batch)["families"]
        self.assertFalse(f["new"] or f["improved"])
        self.assertIn("jetty", f["unclassified"])

    def test_training_comparison_cannot_establish_family_discovery(self):
        self.batch["evaluation"]["panel"] = "TRAIN"
        f = review(self.batch)["families"]
        self.assertFalse(f["new"] or f["improved"])

    def test_results_must_be_distinct_observed_versions(self):
        self.batch["experiments"][1]["controls"] = ["spark", "spark"]
        with self.assertRaisesRegex(ValueError, "distinct"):
            review(self.batch)

    def test_missing_target_detail_or_disagreement_never_proves_a_fix(self):
        self.gate.update(result="pass", value=1.10)  # summary still lists the identical gate as failed
        self.assertEqual(self.experiment()["verdict"], "need_evidence")
        self.gate.update(result="fail", value=1.10)  # a failure above the stated lower bound
        self.assertEqual(self.experiment()["verdict"], "need_evidence")

    def test_rounded_value_on_old_boundary_is_not_a_clean_fix(self):
        self.passes(.95, .91)
        self.assertEqual(self.experiment()["verdict"], "at_old_boundary")
        self.passes(.95, .95)  # unchanged limit and an observed upstream PASS
        self.assertEqual(self.experiment()["verdict"], "fixed")

    def test_lower_drawdown_beats_both_only_when_lower_than_the_better_leg(self):
        self.batch["experiments"][1]["goal"] = {"metric": "drawdown"}
        self.assertEqual(self.experiment(1)["verdict"], "no_gain")
        self.cards["spark-birch"]["drawdown"] = .075
        self.assertEqual(self.experiment(1)["best_controls"], ["birch"])
        self.assertEqual(self.experiment(1)["verdict"], "beats_controls")

    def test_known_pass_is_not_automatically_an_improvement(self):
        self.cards["birch-v2"]["drawdown"] = .12
        self.assertEqual(self.experiment(2)["action"], "weigh_tradeoffs")
        f = review(self.batch)["families"]
        self.assertFalse(f["improved"])
        self.assertIn("birch-v2", f["other_passes"])
        del self.cards["birch-v2"]["drawdown"]
        self.assertEqual(self.experiment(2)["action"], "check_missing_metrics")
        del self.cards["spark-birch"]["fitness"]
        self.cards["spark-birch"]["status"] = "pending"
        self.assertEqual(self.experiment(1)["verdict"], "need_evidence")

    def test_relabeling_a_revision_does_not_create_a_discovery(self):
        self.cards["birch-v2"]["family"] = "brand_new_name"
        self.assertEqual(self.experiment(2)["verdict"], "not_comparable")
        self.assertNotIn("brand_new_name", review(self.batch)["families"]["new"])

    def test_revising_a_blend_does_not_turn_it_into_a_new_standalone_family(self):
        self.batch["candidates"].append({**self.cards["spark-birch"], "id": "blend-v2", "fitness": 1.17})
        self.batch["experiments"].insert(0, {"result": "blend-v2", "controls": ["spark-birch"],
                                             "goal": {"metric": "fitness"}, "change": "Test a different mix."})
        f = review(self.batch)["families"]
        self.assertEqual(f["blend_revisions"], ["blend-v2"])
        self.assertNotIn("order_delay_and_roll", f["new"])

    def test_batch_without_history_or_experiments_preserves_original_report(self):
        del self.batch["experiments"], self.batch["known_families"]
        self.assertNotIn("families", review(self.batch))

    def test_unusable_target_is_not_a_zero(self):
        self.batch["experiments"][1]["goal"] = {"metric": "turnover"}
        del self.cards["birch"]["turnover"]
        self.assertEqual(self.experiment(1)["verdict"], "need_evidence")

    def test_observed_combo_suppresses_reproposal_pending_combo_is_not_finished(self):
        for key, role, other in [("spark", "fast", "slow"), ("birch", "slow", "fast")]:
            self.cards[key].update(role=role, seeks=[other], rationale="Compare early and late observations.")
        def next_action():
            trial, = review(self.batch)["blends"]
            return trial["action"]
        self.assertEqual(next_action(), "already_tried")
        self.cards["spark-birch"]["status"] = "pending"
        self.assertEqual(next_action(), "await_result")
        self.cards["spark-birch"]["cohort"] = "different universe"
        self.assertEqual(next_action(), "need_evidence")

    def test_distinct_goal_needed_and_no_cyclic_revisions(self):
        self.batch["experiments"][0]["goal"] = {"metric": "unmeasured_score"}
        with self.assertRaisesRegex(ValueError, "goal"):
            review(self.batch)
        self.batch["experiments"][0]["goal"] = {"metric": "sharpe"}
        self.batch["experiments"].append({"result": "harbor", "controls": ["harbor-short"],
                                          "goal": {"metric": "sharpe"}, "change": "Compare backwards."})
        with self.assertRaisesRegex(ValueError, "cycle"):
            review(self.batch)

    def test_explicit_empty_history_means_no_prior_mechanisms(self):
        self.batch["known_families"] = []
        f = review(self.batch)["families"]
        self.assertTrue(f["history_provided"])
        self.assertEqual(set(f["new"]), {"freight_bookings", "contract_rolls"})
        self.assertFalse(f["improved"])

    def test_an_already_passing_baseline_can_be_improved_but_not_repaired(self):
        self.cards["birch"].update(fitness=1.03, sharpe=1.30, status="pass", failed_checks=[])
        self.assertEqual(self.experiment(2)["action"], "keep_result")
        self.cards["harbor"].update(status="pass", failed_checks=[])
        self.cards["harbor"]["gates"]["LOW_SUB_UNIVERSE_SHARPE"].update(result="pass", value=1.03)
        self.assertEqual(self.experiment()["verdict"], "not_failed_before")

    def test_retaining_primary_goal_result_without_correlation_doesnt_prove_diversity(self):
        report = review(self.batch)
        self.assertTrue(report["families"]["new"])
        self.assertTrue(report["pass_pairs"])
        self.assertTrue(all(p["r"] is None for p in report["pass_pairs"]))

    def test_winning_a_metric_does_not_promote_a_still_failing_result(self):
        self.cards["spark-birch"].update(status="fail", failed_checks=["concentrated_weight"])
        x = self.experiment(1)
        self.assertEqual((x["verdict"], x["action"]), ("beats_controls", "review_failed_checks"))
        self.assertNotIn("spark-birch", review(self.batch)["representatives"])
