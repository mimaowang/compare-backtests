# Review a local backtest without platform scores

Ship the existing offline tool under the descriptive name Compare Backtests;
retain its native JSON format and WQB file adapter. A local
backtester should be able to answer “did reducing exposure fix our drawdown
limit?” without manufacturing a Sharpe or Fitness score.

- Read measured metrics when present. Judge a declared gate using its actual
  measurements. An absent target is unknown; absent return or risk evidence
  must not be treated as a cost-free improvement. Fitness is optional unless
  targeted or reported by one of the compared runs. Do not loosen the checks
  in the WQB file adapter.
- Use compatible evaluation panels, dates and cost conventions for shortlist
  comparisons as well as revisions. Restrict dated observations to a declared
  window. Keep the original cohort-only shortlist for exports that have no
  explicit evaluation; never combine one of these with an explicit window.
- Lead both READMEs with the same reproducible, zero-dependency local example.
  It compares two fixed allocations on synthetic closes. Retain the
  small-universe false repair and the measured blend as separate examples.
- Ship only the standalone repository. Exclude unpublished research notes
  without removing them. The release check exercises both input formats and
  the exact source archive intended for publication.
