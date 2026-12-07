# BTC Ledger V2 — Strategy

## The game in one paragraph

Three assets (ETH, SOL, RAY) quoted in BTC, 288 fifteen-minute candles,
start 1 BTC, 0.3% fee per fill, orders fill at the next candle's open.
Score = final BTC × (1 − worst drawdown). The fee makes every round trip
cost 60 bps, the drawdown factor punishes riding a crash as much as
missing a rally, and the practice window (1–4 Dec 2026) is two flat days
followed by one sharp +10% rally day. The winning shape is therefore:
stay in cash through chop, be fully invested through a genuine broad
rally, and get out fast when the decline is broad and sustained.

## What the bot does

The bot tracks its own ledger (balance, positions, pending fills) exactly
as the rules define it, and on every line it evaluates the same two
signals, both computed on the cross-asset **average** return (which
smooths single-asset noise) using completed steps plus the current
candle's own close:

1. **Breakout leg (the main engine).** Enter when the average 12-step
   return exceeds +1.5% AND the average 24-step return exceeds +1.0%
   AND the average 48-step return is positive, and only for assets whose
   own 12-step return confirms (> +1.0%). Buy 34/33/33 across
   ETH/SOL/RAY. In the practice window the flat days never produce an
   average 12-step return above +1.25%, while the rally onset prints
   +2.3% to +3.6% — the threshold sits in the empty gap between chop
   and rally, which is why the bot makes zero trades in a flat market.
   Exit everything on a sustained decline (average 12-step ≤ −1.5%, or
   24-step ≤ −2.0%, or 48-step ≤ −3.0%) or a 5% trailing stop from the
   peak of total holdings. A 12-step cooldown follows an exit.
2. **Dip-recovery leg (small, opportunistic).** Enter when the average
   12-step return falls below −1.0% while the average 48-step return is
   still above −0.5% — a dip inside a flat market, not a downtrend —
   and only for assets whose own 12-step return confirms the dip
   (< −0.5%). Exit on the +1.0% rip, on a deeper −2.0% slide, on a
   −2.0% 48-step trend break, or on a 3% trailing stop. This leg is
   deliberately small and symmetric (±1% round thresholds); it harvested
   one dip in practice (RAY, step 88 → 123) and is neutral-to-slightly
   positive in bootstrap resampling. The breakout leg alone scores
   1.0378 on practice; the dip leg lifts it to 1.0451.

## What the bot does NOT do

- No schedule fitting: nothing depends on the step number, the date, or
  the practice window's shape. The rally could come on any day.
- No overtrading: 5 filled trades on the whole practice window.
- No leverage, no shorting, no single-asset concentration: the split
  across three assets halves the idiosyncratic drawdown versus holding
  the noisiest asset alone.
- No randomness, clock, or network: fully deterministic, standard
  library only, ~0.4 s for the whole 864-line window.

## Validation (offline simulator, exact integer accounting, parity-checked
## against the kit's grade-local on the house momentum baseline:
## score 0.620892 / final 0.787967 / DD 21.20% / 440 trades — identical)

| Regime | Score | Final BTC | Worst DD | Trades |
|---|---|---|---|---|
| Practice (1–4 Dec) | 1.0451 | 1.0661 | 1.96% | 5 |
| Flat only (steps 0–191) | 1.0042 | 1.0071 | 0.29% | 2 |
| Rally only (steps 192–287) | 1.0340 | 1.0548 | 1.97% | 3 |
| Mirrored crash (returns negated) | 0.9906 | 1.0006 | 1.00% | 4 |
| 2× volatility | 1.0803 | 1.1245 | 3.93% | 9 |

Monte Carlo (50 block-bootstrap windows + 20 shuffled-return windows):
median 1.0047 / 1.0059, 5th percentile 0.9583 / 0.9623, minimum
0.945 / 0.9405. Worst case stays far above the V1 worst case (0.9245).

## Comparison

- V1 (live): practice 1.0417, flat 1.0000, rally 1.0022, mirrored crash
  0.9245, 2× vol 0.9662, bootstrap p5 0.929. V2 beats V1 on every
  regime, including practice (+0.0034).
- House momentum baseline (grade-local): 0.6209 — V2 beats it by 0.4242
  by refusing to churn (440 trades → 5).
- Buy-and-hold ETH: practice 1.0689, but mirrored crash 0.8138 — V2
  trades ~0.024 of practice score for ~0.18 of crash protection.

## Known limitation

The dip leg's practice contribution (+0.007 over the breakout leg alone)
rests on round ±1% thresholds; moving either threshold by 0.2 points
changes the practice score by up to −0.024 (still ≥ 0.986 flat and
≥ 0.986 crash in the sensitivity sweep). The breakout leg is the robust
core — its thresholds sit on a plateau (±20–30% changes move nothing).
If the final window is flat, the bot most likely trades little or
nothing and scores near 1.000; if it rallies broadly, it rides it; if
it crashes, the sustained-decline exit caps the loss near 1%.
