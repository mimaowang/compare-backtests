# Changes

## Unreleased

- Both READMEs now illustrate the difference between a measured result and a proposed joint test. To redraw the diagrams, run `python docs/figures/draw_workflow.py`. The CLI and its decisions are unchanged.

## 0.3.0 — Compare Backtests

First public-facing name. The distribution and command are `compare-backtests`;
the Python import and module command are `compare_backtests`. The offline tool
began under the working name Alpha Triage.

- Review a local backtest without manufacturing Sharpe or Fitness. The report
  distinguishes fixing a specific check from an unqualified improvement.
- Apply the same evaluation windows to duplicates and proposed blends. Missing
  ranking inputs cannot turn a similar signal into a weaker one.
- Start with `python examples/local_backtest.py | python -m compare_backtests review -`.
  The previous WQB examples and adapter still produce the same decisions.

## 0.2.0 — Experiment outcomes

The offline review can now read an original and its revision, or A, B and a
separately tested blend. A revision is judged on the stated goal, not a higher
headline score. Changed cutoffs, missing controls and trade-offs appear in the
text and JSON reports. New passing families, improvements to known versions and
tested blends are counted separately.

Existing shortlist-only batches and the zeron file adapter still work. To see
the new output, run `python -m compare_backtests review examples/outcomes.json`.
To verify both file formats, run `python -m unittest discover -s tests -v`.

## 0.1.0 — Shortlist review

Kept representatives among passing versions and proposed one trial for
complementary signals with measured daily P&L.
