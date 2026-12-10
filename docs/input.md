# File interface

[English README](../README.md) · [中文说明](../README.zh-CN.md)

Use `review` if your tool already writes JSON. Use `from-zeron` if it writes the [zeron-G results format](https://github.com/zeron-G/worldquant-alpha-research-agent/blob/main/alpha_research_pipeline.py). Both produce the same report. Neither command changes its inputs or calls a network service.

## One row per version

The native JSON object has a `candidates` array. Give it the shortlist you actually want to compare, not every run in an archive. For a shortlist alone, see the [original example](../examples/batch.json). For already tested changes, add the controls and results in [recorded experiments](#recorded-experiments).

| Field | What to put in it |
| --- | --- |
| `id` | A version ID unique in this batch. Change it when the expression or settings change. Local aliases are fine. |
| `cohort` | A label shared only by comparable backtests: same market, universe, signal delay, evaluation period, costs and return convention. A setting deliberately tested as a variant can differ within the cohort. |
| `family` | The economic mechanism, not the formula's nickname. A change of window or sign does not make a new mechanism. |
| `status` | `pass`, `fail`, or `pending`, from the upstream checks for that configuration. A missing or unresolved required check is pending. An importer should never promote a run just because it completed. |
| `sharpe`, `fitness`, `returns` | Optional finite measurements from the same evaluation period; annual return is a fraction (0.08 means 8%). Omit any score your engine does not measure. Missing is not zero. Don't substitute Calmar for Fitness or total return for annual return. |
| `turnover`, `drawdown` | Optional nonnegative fractions. Drawdown is a positive loss magnitude: 0.08 means an 8% peak-to-trough decline. Use the same turnover convention across all controls. Missing means not measured, never zero. |
| `failed_checks` | List of failed gates. Use `sharpe`, `fitness` and `turnover` for performance failures. Keep any other gate distinct (e.g. `concentrated_weight`, `self_correlation`): an unknown failure is **not** treated as fixable by blending. Required and nonempty for `fail`; empty for `pass`. |
| `role`, `seeks`, `rationale` | Optional. A short role name, a list of roles this signal seeks, and your reason. For a joint trial each leg must seek the other's role. Without that hypothesis a failure is not a blend candidate. |

For an engine with no platform scores, see the [local backtester](../examples/local_backtest.py).
A gate comparison needs its observed value, limit and result for each version. It does not need P&L or Sharpe. A blend comparison needs the measured target for each leg and for the separate blend run. Positive Sharpe **and** return are needed to *suggest* a future blend, not to evaluate one already measured.

`tried_pairs` optionally names exact versions, e.g. `[["pulse", "drift"]]`. Pair order does not matter. Your miner owns the trial log: append the pair **after you actually test it**, or supply the measured blend as an experiment. A matching experiment whose result exists but is pending yields `await_result`; an absent result does not count as a completed trial. The command never consults a hidden state file.

## Recorded experiments

See [one complete runnable batch](../examples/outcomes.json). Add these keys beside `candidates` (or in the zeron adapter's context):

```json
{
  "evaluation": {"panel": "IS", "start": "2021-01-04", "end": "2023-12-29", "costs": "net-demo-v1"},
  "known_families": ["port_queues", "contract_rolls", "order_delays"],
  "experiments": [
    {"result": "harbor-short", "controls": ["harbor"],
     "goal": {"check": "LOW_SUB_UNIVERSE_SHARPE", "prefer": "higher"},
     "change": "Shorten the observation window to try to fix this check."},
    {"result": "spark-birch", "controls": ["spark", "birch"],
     "goal": {"metric": "fitness"}, "change": "Combine both signals at equal starting weights."}
  ]
}
```

Use one version ID for each separately measured result, including the blend. One control means a revision of the **same** economic mechanism; two mean a blend. Declare the single intended change and goal before reading the outcome; the tool cannot verify what else a miner changed. One result gets one goal. A missing control or blend returns `need_evidence`, not an estimate. A version may serve as a control for a later experiment.

**Match the runs.** The cohort identifies market, universe, delay and return convention. The evaluation adds panel (e.g. IS, TRAIN or TEST), inclusive ISO dates and the cost convention. All must match; gross and net results or TRAIN and full IS cannot be mixed. An individual candidate may override the batch evaluation with its own complete object. Omitted dates or costs leave the comparison undecided. For the zeron adapter, split the input by actual evaluation and cost convention before supplying the context; file creation dates are not evaluation dates.

**A failed gate.** Put the platform observations on **both** versions, keyed by the exact check name, e.g.

```json
{"gates": {"LOW_SUB_UNIVERSE_SHARPE": {"result": "fail", "value": 0.88, "limit": 0.95}}}
```

`prefer` is `higher` for a lower bound or `lower` for an upper bound. A positive margin clears the relevant limit; a negative margin misses it. The before/after values and both limits remain in the report. An observed fail becoming a pass is a **fix** only if the value itself improves and clears the old hurdle as well. A looser limit can explain the whole crossing (`threshold_only`) or help a real but insufficient gain (`threshold_assisted`). Equality at a newly eased old boundary is reported separately; rounded values alone cannot settle it. On an unchanged limit use the reported pass/fail at equality. Improvement in both the value and margin without a pass is `closer`, not `fixed`. An already-passing baseline isn't a failed gate to repair.

**A metric goal.** Choose Sharpe, Fitness or annual return (`sharpe`, `fitness`, `returns`; higher is better), or `turnover` / `drawdown` (lower is better). A blend must strictly beat **each** constituent on that goal: a tie with the best is `no_gain`. For either experiment, the report gives deltas against each control and names any worse secondary metrics. Higher turnover is shown as a trading cost trade-off, not automatically a failed platform check. A win with a worse secondary metric calls for a trade-off decision. Missing secondary metrics preclude an unqualified upgrade. Fixing a particular gate never converts other failures into a pass. Differences in returns, turnover and drawdown are displayed in **percentage points**; JSON deltas use the original fractions.

**Families.** Supply the researcher's inventory of mechanism names from **before** the batch. An explicit empty array means there were none; omission means history is unknown. A passing standalone family not in the inventory counts once, even if multiple versions pass. A revision of a known family is credited as an improvement only if it passes, achieves its goal and has no downside on the recorded comparisons. This requires paired Sharpe, annual return, drawdown and turnover, plus Fitness if targeted or reported by either version. Missing evidence does not prevent the narrower verdict on the stated goal. Other known passes are listed separately. This tally uses full-period `IS` or `FULL` results; same-window training comparisons can still be read as experiments. A measured blend and its linked revisions are not standalone discoveries. Families are researcher labels: use the daily P&L section to investigate actual similarity. These comparisons describe the supplied window; they don't establish significance, account-level performance or future gains.

## Daily P&L (optional)

```csv
date,id,daily_pnl
2024-01-02,pulse,1.100000
2024-01-02,drift,0.260000
```

Each value is the **change that day**, not the cumulative P&L balance. For a cumulative series, subtract the previous trading day's balance first and leave an unobserved increment missing; do not call a change across a multi-day data gap a one-day gain. With explicit evaluations, panels, dates and fees must match to compare candidates or propose blends; observations outside the window are excluded. For shortlist-only exports without an evaluation on either side, the cohort label defines comparability: trim the dates yourself. An explicit but incomplete window is not a match for an unspecified one.

When passing versions track each other, a higher observed Sharpe determines the representative. For tied Sharpes, use Fitness if both report it; use the version ID if both omit it or the two scores tie. If either Sharpe is missing or only one of two tied versions reports Fitness, do not prefer one on that evidence. Correlation can still be reported.

One row per ID and ISO date. A blank is missing; a reported zero is a real observation. The reader rejects duplicate ID/date pairs. It uses only dates with values on both sides, without forward-filling or inserting zeros. If either history is absent, fewer than 126 dates overlap, or a series is constant on the overlap, the output correlation is JSON `null`. The 126-date floor makes the evidence requirement explicit; it is not a significance test.

## The zeron-G file adapter

See [how the upstream writer constructs its result rows](https://github.com/zeron-G/worldquant-alpha-research-agent/blob/main/alpha_research_pipeline.py#L682-L737) and the [example context](../examples/zeron_context.json). The adapter reads `candidate_key`, `family`, `settings`, the completion `status`, `metrics`, and the list under `check_raw.is.checks` or `check_raw.checks`. The source writes IDs under `candidate_key`; use those values, **not** the platform's `alpha_id`, when joining P&L. The small fixture uses readable aliases.

- Set `period` to the period and cost convention shared by these rows; split exports first if those differ. Cohorts also include instrument type, region, universe, delay and any explicitly specified `testPeriod`. The adapter does not infer start/end dates from when you ran the simulation.
- Set `required_checks` to the check names applicable to this group. Missing, conflicting or unresolved check results, missing summary metrics, and unsuccessful runs remain pending. A reported failure outside the example list is not silently discarded. When the append-only file contains several rows for one key, the **last row in file order** wins, not the one with the best metrics.
- `families` can supply `role`, `seeks` and `rationale` under the miner's family names. For experiments the reader also preserves numeric turnover and drawdown and any per-check `value` and `limit` present in the export. Specify control IDs explicitly; a missing gate measurement is not inferred from summary Sharpe. Expression text, platform account/Alpha IDs, error payloads and URLs are not copied. Use local aliases and non-sensitive text for your own research notes.

The [JSONL fixture](../examples/zeron_results.jsonl) models the writer's fields. This is a file-format integration tested on synthetic rows, not a live platform test. The example's summary metrics are fixture inputs; its [144-weekday P&L series](../examples/make_pnl.py) were generated separately to illustrate the correlation decisions.

## Reading the JSON report

| Key | Decision |
| --- | --- |
| `representatives` | Passing versions kept in this batch. This includes provisional keeps: consult `pass_pairs` before treating two as distinct exposures. |
| `alternatives` | An alternate version, its retained representative (`instead_of`), the direct pair observation and the tie-break that selected the representative. If several retained signals match, the link goes to the closest by correlation. |
| `pass_pairs` | Pair observations actually used against retained representatives, not a full correlation matrix. A pair record has `ids`, `relation`, signed Pearson `r`, count `n`, and first/last shared dates. |
| `blends` | Suggested pair decisions: `test_once`, `need_evidence`, `do_not_pair`, `await_result` or `already_tried`. No weights or simulated P&L are inferred. |
| `failed_components`, `other_failures`, `failure_details`, `pending` | Which failed signals still meet the component rules; which were set aside and why; which cannot be ranked yet. `policy` records the applied observation floor and correlation cutoff. |
| `experiments` | Each declared goal, result status, verdict and next action. Comparable, measured runs include metrics, deltas and trade-offs per control; gate repairs give both values, limits and margins. Missing evidence has a reason, and mismatched evaluations show the supplied contexts. |
| `families` | `new` and `improved` group version IDs by economic mechanism. `blends`, `blend_revisions`, `other_passes` and `unclassified` keep the remainder visible. These two extra report sections appear when you supply `experiments` or `known_families`. |

To embed the step in Python without a subprocess:

```python
import json
from compare_backtests import read_pnl, review

with open("examples/batch.json", encoding="utf-8") as f:
    batch = json.load(f)
with open("examples/daily_pnl.csv", encoding="utf-8", newline="") as f:
    report = review(batch, read_pnl(f))
next_trials = [p["ids"] for p in report["blends"] if p["action"] == "test_once"]
```

From the repository root, `python -m unittest discover -s tests -v` runs the suite. Everything in `examples/` is synthetic. Keep your own exports outside the repository or in the ignored `local-data/` directory.
