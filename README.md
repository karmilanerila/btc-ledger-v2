# BTC Ledger V2

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/karmilanerila/btc-ledger-v2/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/karmilanerila/btc-ledger-v2/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the [BTC Ledger](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) bounty on make.fun: trade ETH, SOL and RAY against BTC on 15-minute candles, keep the most BTC. Score = final BTC × (1 − worst drawdown).

## Strategy

- **Breakout leg:** enter on a broad rally (average 12-step return > +1.5%, 24-step > +1.0%, 48-step > 0, asset confirms > +1.0%), split 34/33/33. Exit on a sustained broad decline or a 5% trailing stop.
- **Dip-recovery leg:** buy broad dips (average 12-step < −1.0% while 48-step > −0.5%), exit on the +1.0% rip or a trend break.
- **Discipline:** 5 trades on the whole practice window, fully deterministic, standard library only.

Practice (grade-local, verified twice): **score 1.0451, final 1.0661 BTC, worst drawdown 1.96%, 5 trades** — beats V1 (1.0417) and the house momentum baseline (0.6209), with mirrored-crash 0.9906 and 2×-volatility 1.0803.

See [STRATEGY.md](STRATEGY.md) for the full reasoning and validation table.

## Run

```sh
python3.13 main.py < candles.jsonl > decisions.jsonl
```

One JSON candle line in, one JSON decision line out. No arguments, no network, no files written.

## License

MIT — see [LICENSE](LICENSE).

---
Built for the make.fun bounty — https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?ref=h379tqrk
