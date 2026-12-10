# Compare Backtests

English · [简体中文](README.zh-CN.md)

**Did the strategy change fix the problem? Did combining A and B beat the better of the two?** Compare Backtests reads the results from your own backtester and compares each new run with its originals on the target you set before testing. It reports what improved, what got worse and what you haven't measured.

## Try it: less drawdown, less return

From this checkout, with Python 3.10+:

```sh
python examples/local_backtest.py | python -m compare_backtests review -
```

The [example backtester](examples/local_backtest.py) invests once in a stock or starts with half the money in cash. Both runs use the same invented monthly closes, with no fees or cash interest. The goal is to keep month-end drawdown below 15%.

| | All equity | Half in cash |
| --- | ---: | ---: |
| Worst decline from a month-end peak | 20% | 10% |
| Return for the year | 20% | 10% |

**Verdict: `FIXED | WEIGH TRADEOFFS`.** The cash allocation fixed the drawdown problem and cost 10 percentage points of return. The example reports neither Sharpe nor Fitness; neither is needed to answer this question. The tool runs offline, without accounts or third-party packages.

**Use it with your own agent.** Replace the program on the left with your backtester's [JSON export](docs/input.md). Append `--json` on the right for a machine-readable report. In Python, `from compare_backtests import review; report = review(batch)` returns the same decisions. To use the command outside this checkout, install it with `python -m pip install .` from the repository root. Your engine still runs the strategies; you don't need to send formulas or credentials.

## Try a repair that should stop

The [second example](examples/outcomes.json) checks a researcher's stated reason for changing a signal:

```sh
python -m compare_backtests review examples/outcomes.json
```

Shortening its observation window raised overall Sharpe from **1.58 to 1.82**. But the goal was to improve performance in a smaller stock universe:

| Small-universe check | Original | Revision |
| --- | ---: | ---: |
| Measured Sharpe | 0.88 | 0.88 |
| Required minimum on that run | 0.95 | 1.02 |
| Distance from passing | 0.07 short | 0.14 short |

**Stop this change.** The signal didn't get better in the smaller universe. The hurdle moved further away. Conversely, if a check passes *only because the hurdle falls*, the report distinguishes that from a repair.

The same command reads a separate backtest of `spark + birch`. On the declared target, **Fitness** (a score that reflects risk-adjusted return and trading activity), the blend scores **1.12**, against **0.90** and **0.87** for the individual signals. But it gives up **1 percentage point of annual return** versus `spark` and has a **0.5-point deeper drawdown** versus `birch`. The verdict is `BEATS BOTH | WEIGH TRADEOFFS`, not an unconditional upgrade. If the blend run is absent, the tool won't estimate its performance from the legs.

The report ends its experiment review with a tally against the family list supplied **before** the batch: one new passing mechanism (`freight_bookings`), one improved version of a known mechanism (`birch-v2`), and one measured blend. These are three different outcomes. A new family label is not proof of low correlation. Add `--json` to read the same decisions from another program.

## Choose the next trial when you only have a shortlist

If you haven't run a revision or a blend yet, use the [seven-candidate example](examples/batch.json):

```sh
python -m compare_backtests review examples/batch.json --pnl examples/daily_pnl.csv
```

This batch compares the candidates with **each other**, including versions never submitted. An account's self-correlation check compares against a different pool.

| What the backtests say | What to do next |
| --- | --- |
| `ridge` and `ridge-copy` both pass. Their daily P&L correlation is **+0.986** over 144 shared dates. | Keep `ridge` (Sharpe 1.60 versus 1.48). Keep the copy on file, but don't spend a second trial pairing it with the same signal. |
| `pulse` trades too often; `drift` misses the Sharpe and Fitness cutoffs. Both have positive returns. Order cancellations give an early warning; lease renewals change more slowly. Their correlation is **+0.177** over 144 dates. | Test the pair **once** in your miner. Neither leg has passed, and nobody has backtested the pair in this example. |
| `mist` passes, but has no daily P&L in the export. | Keep it on the shortlist for now. Its relationship to `ridge` is **unknown**, not zero. |

The sample also sets aside `crowded` for a position-concentration failure and keeps `waiting` out of the pass list while a check is pending. [See the input](examples/batch.json) or [reproduce the synthetic P&L](examples/make_pnl.py).

## How it decides

![Workflow: compare completed revisions and blends against the original target, or use daily P&L to choose the next pair to test.](docs/figures/workflow.en.svg)

The dashed arrow is a proposed test. Run A+B in your own backtester before comparing it with A and B.

**For passing versions:** compare at least **126 common dates** of daily P&L from comparable runs. At a correlation of **+0.70 or higher**, prefer the higher Sharpe (return relative to volatility). If the two versions can't be ranked on common evidence, keep both and show the measured similarity. At **−0.70 or lower**, label the relationship as inverse and keep both. Only a direct match counts: A tracking B and B tracking C is no reason to merge A and C. See the [tie rules and window requirements](docs/input.md#daily-pl-optional).

**For a joint trial:** at least one leg must fail only on Sharpe, Fitness or turnover. Both legs need positive returns and positive Sharpe, different economic mechanisms, and a reason for needing the role the other provides. Supply these reasons before looking at the pair. The tool proposes a trial only if measured **|r| < 0.70**. A matching blend already recorded in `experiments` won't be proposed again. If you only have a log of tried pairs, use `tried_pairs`.

These are shortlist decisions. A low correlation in this sample doesn't establish future independence, and a proposed blend has to earn its own result.

## Using a WorldQuant BRAIN export

The included adapter reads the local `results.jsonl` produced by [zeron-G/worldquant-alpha-research-agent](https://github.com/zeron-G/worldquant-alpha-research-agent/blob/main/alpha_research_pipeline.py). Its `status: ok` records can still contain pending or failed checks. The adapter reads the individual checks instead of counting a completed simulation as a pass.

```sh
python -m compare_backtests from-zeron examples/zeron_results.jsonl --context examples/zeron_context.json --pnl examples/daily_pnl.csv --json
```

The adapter reproduces the shortlist example above. For a before/after or blend comparison, add the evaluation panel, dates, cost convention and intended experiment to its [context](docs/input.md#recorded-experiments). It can read each check's actual value and limit when the export includes them. Dated P&L must be supplied separately for correlation; it is **not** needed to compare separately measured results. The eight checks in the shortlist fixture illustrate one configuration, not a universal platform rule.

WQB checks apply to this adapter, not to other engines. A local strategy can supply its own named check, value and limit, as in the cash example above.

[Input fields and output keys](docs/input.md) · [Tests](tests) · [Changes](CHANGELOG.md) · [MIT license](LICENSE)
