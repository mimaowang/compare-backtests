# Alpha Triage: after a backtest

**Decision.** Given an existing shortlist, which passing variants should compete for one place, and which unsuccessful candidates deserve one joint trial? The upstream miner still generates and simulates expressions. This tool reads local files and returns decisions; it needs neither an account nor the expressions.

**Inputs.** A result names an opaque candidate version, its economic family and comparison cohort, the upstream check outcome, and its performance. A researcher may describe the signal's role and which other role could offset its weakness. An optional CSV supplies dated **daily changes in P&L**, not a cumulative equity curve. A list of pairs already tried prevents repeat suggestions. Only versions in a common cohort (market, evaluation period and comparable settings) are compared.

**Decisions.**

- Among passing variants, prefer the higher full-period Sharpe, breaking ties by Fitness then ID. Keep a positively correlated variant as an alternative to its actual representative. Report strong negative correlation separately. A common family label, a platform self-correlation, and a missing pair history do not establish a measured pairwise relationship.
- To propose a blend, both signals must show positive returns and positive Sharpe; at least one must have a performance-related failure. Require distinct mechanisms, a stated complementary role, and measured overlap. Risk-check failures and unresolved checks do not qualify for this path. A proposal is an experiment, never a new pass.
- Default to 126 common daily observations and a correlation cutoff of 0.70. Show the observation window and sample size. Too few dates, a flat series, or absent P&L gives no correlation decision. Compare against actual retained representatives rather than treating clusters of chained correlations as interchangeable.

**Delivery.** A dependency-free Python command, machine-readable output, a synthetic example and a file adapter/example for one documented upstream JSONL format. The demo must run offline without account identifiers, credentials, private ledgers or formula text. Publishable files are authored separately from the original research archive; no remote or live platform use is needed.

**What an independent reader can check.** A passing near-copy is linked to its representative; two individually failing but complementary signals earn at most one trial; short and missing histories never become evidence of diversification; a pending run and a failed risk check never become passes. English is the default README, with a one-click Chinese version. Both start with the reader's decision and show the same runnable example before API details.
