# Order flow imbalance on CME Ether futures: a replication

An independent test of **Tony Li (Imperial College London), "Order Flow Imbalance and the Decay of Price Impact in CME Ether Futures", June 2026.** The paper itself is not included here.

**Short version:** the paper's regression replicates. Its trading strategy does not make money at real prices, on Ether or on ten other markets.

| CME Ether, Jan 2024 to Apr 2026 | Paper | Mine |
|---|---|---|
| Regression slope (β₀) | 0.249 | 0.268 |
| R² | 0.32 | 0.34 |
| Trades | 4,531 | 4,550 |
| Sharpe, paper's accounting | 5.11 | 3.68 |
| Sharpe, real middle price at the exit, no spread or commission | not reported | 0.85 |
| Sharpe, real bid/ask + commission | not reported this way | **-3.79** |

I do not have the author's code. Where I could not reproduce a number, the error could be mine. Corrections are welcome: please open an issue.

![Same trades, three prices](charts/1_same_trades_three_prices.png)

## 1. The strategy

Order flow imbalance (OFI) adds up changes in the size and price of the best bid and best ask ([Cont, Kukanov and Stoikov, 2014](https://doi.org/10.1093/jjfinec/nbt003)).

1. Cut the market into bars of equal dollar volume. A bar here is a block of trading, not a fixed time: one ends each time about $27.9M of Ether futures has traded. From January 2024 to April 2026 half of them lasted under about 17 minutes, and one in twenty lasted over two hours.
2. Sum OFI over the last 5 bars, and turn it into a z-score against the previous 200 bars.
3. Buy when z ≥ 1, sell short when z ≤ -1.
4. Exit when z crosses zero, after 3 bars, at a contract roll, or after 10 minutes, whichever comes first.
5. Size each trade for 15% yearly volatility on $1M.

### The paper's search

Seven parameters, every combination: 4 × 3 × 4 × 2 × 5 × 2 × 2 = **1,920 settings**, ranked on 2021 to 2023 and then tested on January 2024 to April 2026.

| Parameter | Values searched | Chosen |
|---|---|---|
| Bars of OFI to add up (K) | 3, 5, 10, 20 | **5** |
| Signal strength, absolute z-score | 1.0, 1.5, 2.0 | **1.0** |
| Longest hold, in bars (H) | 1, 3, 5, 10 | **3** |
| Bars to compare with (lookback) | 200, 500 | **200** |
| Time limit | 1 min, 10 min, 30 min, 1 h, 3 h | **10 min** |
| Event filter | off, on | **off** |
| Weekend filter | off, on | **off** |

## 2. The data

No market data is included, because the licences do not allow it. The code to rebuild it is.

| Market | Source | Detail |
|---|---|---|
| CME Ether, CME Bitcoin | Databento TBBO, 2021 to 2026 | 17.9 million trades with the quote before each one |
| Nasdaq (NQ), S&P 500 (ES), gold (GC) | MBP-1 files I already had | Regular hours only; NQ ends 12 Oct 2026, ES and GC 16 Oct 2026 |
| Bybit ETH, BTC | Built from Bybit's free files | January 2023 to December 2026 |
| Binance ETH, BTC, SOL, XRP | Run inside QuantConnect | One-second quotes, 2021 to 17 Sep 2026 |

### Building top-of-book data from Bybit's free files

Bybit publishes every trade, and separately its order book, about every 100 ms. `code/data_build/build.py` attaches the last book update **before** each trade to that trade. Result: 6.6 billion trades for ETH, BTC, XRP and SOL, 1,437 days each. Only ETH and BTC were used in the strategy tests.

- Daily volume matches Bybit's own candles within 0.02% on every day.
- **Before 18 January 2023** I found no free Bybit order book. `convert_trades.py` estimates quotes from trades for 2021 and 2022, but there are no sizes, so **those files cannot be used for OFI**.

### Checking it against real quotes

**Tardis** gives away the 1st day of every month, with no account. I used those days as the referee.

| ETH, 8 days | Correlation of my OFI with OFI from the real quotes (median) |
|---|---|
| 1 second | 0.88 |
| 10 seconds | 0.94 |
| 1 minute | 0.94 |

My spreads are too small (the real one was up to twice as wide), so these files should not be used to measure costs. Only ETH was checked this way.

**QuantConnect** has its own Bybit ticks. Over 10 random two-hour windows on Tardis days:

| ETH | QuantConnect | Mine |
|---|---|---|
| One-minute OFI, correlation with real quotes | 0.96 to 0.99 | 0.86 to 0.98 |
| Same bid and ask as the real quote at a trade, 2024 to 2026 (280 sampled trades) | 83% | 68% |

QuantConnect also has real Bybit quotes with sizes for 2021 and 2022. In 16 test hours its one-minute OFI matched Tardis at 0.999 or better. The two may share a source, so this is not fully independent proof. QuantConnect's data may not leave its platform, so only results are shown here.

## 3. What replicates

![Same bar, next bar](charts/2_same_bar_next_bar.png)

- **The regression.** OFI explains about a third of the price move **in the same bar**.
- **The trade list.** 4,550 trades against 4,531, with 2,296 longs and 2,254 shorts against 2,282 and 2,249.
- **It does not predict.** The left chart compares a bar's order flow with the price change inside that same bar. The right chart keeps the same order flow but uses the price change of the bar after it. Against the **next** bar, or the next 10 minutes, R² is 0.0005 or less.

I set the bar size to $27.9M to match the paper's bar count. Its stated rule (about 10 bars a day) gives $33.1M bars, 3,875 trades and weaker results.

## 4. What does not

**The exit price.** A bar can last much longer than the 10-minute exit. The paper does not look up the price at minute 10: it books a share of the whole bar's move ("the cap-fire bar's PnL is apportioned linearly by elapsed fraction"). The bar's length and closing price are only known afterwards. An extreme real example, 21 August 2024, 14:46 UTC, long:

| | Price | Result per ETH |
|---|---|---|
| Entry | 2,619.25 | |
| Real price 10 minutes later | 2,590.25 | **-$29.00** |
| End of the bar, 56 minutes later | 2,613.25 | |
| Paper's method | | **-$0.97** |

**The cost.** The paper charges 0.16 bp per side, from a $0.05 tick. In my data every CME Ether trade price since 2022 is a multiple of $0.50. After a signal, the average move over 10 minutes is about 0.7 bp. Crossing the spread both ways plus my assumed $5 commission per side costs about 5 bp.

**The clock (a suspicion, not proof).** The paper reports +10.2 bp ten minutes after entry. I measure about +1. If I round the entry time down to an even two minutes, about one minute early on average, my curve lands almost on the paper's.

![Decay curve](charts/3_decay_curve.png)

**Simulated fills.** The paper gets a Sharpe of 3.77 when it crosses the spread and walks the book. I get -6.37, and cannot explain the gap without the author's code.

## 5. Eleven markets

Profit factor (money won ÷ money lost), paper's settings, January 2024 to April 2026.

| Market | Trades | Paper's accounting | No costs | **Real costs** | Without best 5 trades | 95% range | After publication (Jul 2026 on) | Whole period |
|---|---|---|---|---|---|---|---|---|
| Nasdaq (NQ) | 1,657 | 1.13 | 1.16 | **1.09** | 1.05 | 0.95–1.25 | 0.83 | 0.97 |
| S&P 500 (ES) | 1,471 | 1.16 | 1.25 | **1.08** | 1.03 | 0.94–1.25 | 0.92 | 0.90 |
| Gold (GC) | 1,984 | 1.08 | 1.00 | **0.87** | 0.83 | 0.76–0.99 | 0.72 | 0.82 |
| CME Ether | 4,550 | 1.31 | 1.06 | **0.78** | 0.75 | 0.71–0.85 | 0.74 | 0.74 |
| CME Bitcoin | 3,878 | 1.15 | 0.94 | **0.69** | 0.67 | 0.63–0.75 | 0.81 | 0.74 |
| Binance XRP | 3,514 | 1.18 | 0.99 | **0.48** | 0.45 | 0.43–0.54 | 0.36 | 0.51 |
| Binance SOL | 6,723 | 1.11 | 0.98 | **0.47** | 0.46 | 0.44–0.51 | 0.22 | 0.49 |
| Bybit ETH | 5,207 | 1.04 | 0.99 | **0.41** | 0.39 | 0.37–0.44 | 0.36 | 0.40 |
| Binance ETH | 2,927 | 1.02 | 0.90 | **0.39** | 0.37 | 0.35–0.44 | 0.34 | 0.42 |
| Binance BTC | 2,003 | 1.19 | 1.04 | **0.36** | 0.33 | 0.31–0.43 | 0.28 | 0.40 |
| Bybit BTC | 3,454 | 1.03 | 1.00 | **0.32** | 0.30 | 0.29–0.36 | 0.31 | 0.32 |

The 95% range comes from resampling whole days 5,000 times. "Whole period" starts in 2021, or 2023 for Bybit. The after-publication sample is short: 105 to 948 trades per market.

![Eleven markets](charts/4_eleven_markets.png)

**Bybit ETH again, on QuantConnect's own data.** This rerun adds 2021 and 2022, which my files cannot cover. It finished after the video was made. Real costs, paper's settings:

| Period | Trades | Profit factor | 95% range |
|---|---|---|---|
| 2021 to 2023 | 2,635 | 0.41 | 0.36–0.47 |
| January 2024 to April 2026 | 7,238 | 0.34 | 0.31–0.36 |
| Whole period, to 17 Sep 2026 | 10,618 | 0.35 | 0.33–0.38 |

Each year from 2021 to 2026 loses. The walk-forward tuning reached 0.78 on 1,848 trades. Trade counts differ from the table above because the bar size was set again on the longer history.

### Letting a walk-forward choose the settings

Fixed before running: settings picked from past data only, in half-year steps from 2023 (Bybit from 2025) to 2026, with holds of up to 3 hours, real costs, and at least 100 trades per half-year.

| Market | Trades | Tuned | Paper's settings, same periods |
|---|---|---|---|
| S&P 500 (ES) | 1,690 | 1.05 | 0.96 |
| Nasdaq (NQ) | 2,070 | 1.03 | 1.00 |
| Gold (GC) | 1,440 | 0.97 | 0.83 |
| CME Ether | 1,907 | 0.94 | 0.75 |
| CME Bitcoin | 2,593 | 0.93 | 0.74 |
| Binance ETH | 1,940 | 0.91 | 0.38 |
| Binance XRP | 1,884 | 0.77 | 0.45 |
| Binance BTC | 978 | 0.76 | 0.35 |
| Bybit BTC | 958 | 0.76 | 0.31 |
| Bybit ETH | 1,026 | 0.70 | 0.39 |
| Binance SOL | 1,884 | 0.69 | 0.47 |

Tuning helps everywhere, but only ES and NQ end above 1, and their 90% ranges include a loss (0.95 to 1.16 and 0.93 to 1.14).

## 6. Tests designed after seeing the results

These are ideas, not evidence. They were chosen after looking at the same data.

**Holding for 4 hours.** The paper reports a +21.6 bp peak four hours after the signal. I see +10.0 bp. One trade at a time, real costs, CME Ether:

| Period | Trades | Profit factor | 95% range |
|---|---|---|---|
| 2021 to 2023 | 1,013 | 0.89 | 0.75–1.06 |
| January 2024 to April 2026 | 1,444 | 1.17 | 1.02–1.35 |
| July to December 2026 | 339 | 0.95 | 0.69–1.30 |
| Whole period | 2,906 | 1.01 | 0.91–1.12 |

**Letting a walk-forward choose the settings**, from past data only, in half-year steps from 2023 to 2026, with holds of 2, 4 and 8 hours added (2 and 4 for NQ, ES and gold):

| Market | Trades | Profit factor | 90% range |
|---|---|---|---|
| **Nasdaq, minimum 50 trades per half-year** | 605 | **1.23** | 1.05–1.44 |
| Nasdaq, minimum 100 | 1,960 | 1.08 | 0.97–1.20 |
| S&P 500, minimum 50 / 100 | 1,276 / 1,760 | 1.01 / 1.00 | 0.87–1.16 / 0.91–1.11 |
| CME Bitcoin, minimum 100 | 1,626 | 0.93 | 0.86–1.02 |
| Gold, minimum 50 / 100 | 598 / 1,432 | 0.87 / 0.93 | 0.68–1.10 / 0.81–1.05 |
| CME Ether, minimum 100 | 1,566 | 0.87 | 0.77–0.97 |

The Nasdaq result is **a lead, not an edge**:

- It is the best of eight runs, and its 95% range is 0.99 to 1.53.
- It falls to 1.08 with the stricter trade minimum.
- Since publication it is 0.95, on 58 trades.
- The rule it kept choosing: 3 bars, z-score 1.5, follow the flow, hold 2 to 4 hours. It needs a test on Nasdaq data from before 2021 or from the future.

### 1,920 settings against 2,544

**This is a separate search.** The replication, the eleven markets and the 4-hour hold all follow the paper's rule: trade **with** the flow, with its own winning signal settings. Trading against the flow appears only where a search was allowed to choose the direction: here, and in the walk-forward tests.

On CME Ether I scored the paper's full list at real costs, plus 624 settings of my own: 480 that trade **against** the flow, and 144 that hold for exactly 2, 4 or 8 hours.

| | Paper | Mine |
|---|---|---|
| Settings tried | 1,920 | 2,544 (the same 1,920 + 624) |
| Costs | 0.16 bp per side | Real bid/ask + commission |
| Winner on 2021 to 2023 | 5 bars, z 1.0, up to 3 bars, lookback 200, 10 min, with the flow | 10 bars, z 2.0, up to 5 bars, lookback 200, 30 min, **against** the flow |
| Its Sharpe, 2021 to 2023 | 4.10 | 0.77 |
| Its Sharpe, January 2024 to April 2026 | 5.11 | **-1.09** |

How my 2,544 did at real costs:

| Group | Settings | Sharpe above 0, 2024 to April 2026 | Above 0 in both periods |
|---|---|---|---|
| The paper's list | 1,920 | 45 | 11 |
| Against the flow | 480 | 0 | 0 |
| Fixed 2, 4 or 8 hour holds | 144 | 38 | 4 |
| **All** | **2,544** | **83** | **15 (0.6%)** |

With the paper's own accounting, 95% of its 1,920 settings are above 0 in 2024 to April 2026. At real costs, 2% are. The paper's chosen setting ranks 1,523rd of 1,920 on 2021 to 2023 at real costs.

## 7. Files

| Path | What it is |
|---|---|
| `code/data_build/` | Bybit data builder, 2021 to 2022 estimator, comparison with Tardis |
| `code/analysis/` | Bars, OFI, strategy, and every test of sections 3 to 5.4 of the paper |
| `results/final_table.csv` | All markets, three pricings, five periods |
| `results/trades_CME_ETH.csv` | All 8,093 CME Ether trades, 2021 to 2026, priced three ways |
| `results/walk_forward_tuned.csv` | Every walk-forward run, including the ones that lost |
| `results/all_settings_CME_ETH.csv` | All 2,544 settings on CME Ether at real costs, both periods |
| `results/hold4h.txt`, `by_year.txt`, `qc_sharpe_by_year.csv` | Longer holds, results by year |
| `results/logs/` | Full output per market run on my PC: regression, decay, 1,920-setting grid, costs, fills, capacity |
| `charts/` | Figures from the video |

The walk-forward tuner and the QuantConnect project are not included. Their results are.

## 8. Running it

```
pip install -r requirements.txt
mkdir data out
```

Run everything from the repository root.

- **CME Ether.** Put your Databento TBBO exports in `data/` as `ETH_CME_tbbo_2021.parquet` to `ETH_CME_tbbo_2026.parquet`. `prep_cme.py` also expects `ETH_CME_tbbo_expiry_days_next_contract.parquet`: the next contract's trades on monthly expiry days, when the volume-rolled symbol stops early.

```
python code/analysis/prep_cme.py ETH
python code/analysis/table.py ETH
python code/analysis/run_local.py CME_ETH_paperbars
python code/analysis/all_settings.py
```

- **Bybit.** `python code/data_build/build.py` downloads and joins the files (Windows; many hours and a lot of bandwidth). Then run `bybit_sec.py`, `table.py` and `run_local.py` from `code/analysis/`.

## 9. Assumptions and limits

- Commission per contract and side: ETH $5, BTC $7, ES and NQ $2.25, GC $2.50. Taker fee: Bybit 0.055%, Binance 0.05%.
- The paper does not define its event and weekend filters. Mine are in `analyze.py`. The final settings use neither.
- Binance used one-second quotes. In a one-day check their OFI correlated 0.81 to 0.88 with tick-level OFI.
- The 2021 to 2026 data is now used up for this idea. A new test needs new data.

Research and education only. Not financial advice. Past results do not predict future results.
