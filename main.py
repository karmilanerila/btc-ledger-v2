#!/usr/bin/env python3.13
"""BTC Ledger V2 -- breakout + dip-recovery bot (ETH / SOL / RAY vs BTC).

Protocol (from the kit RULES.txt): one JSON candle line per asset per
15-minute step, in the order ETH, SOL, RAY.  Prices are integer strings in
pBTC per whole unit.  Answer exactly one JSON object per line:
{"action": "hold"} | {"action": "buy", "pct": N} | {"action": "sell", "pct": N}
with N a whole number from 20 to 100.  Orders fill at the next candle's
open, fee 0.3% per fill.  Score = final BTC * (1 - worst drawdown).

Strategy (see STRATEGY.md for the full reasoning):
  * Breakout leg: when the three-asset average 12-step return tops +1.5%
    with the 24-step average above +1.0% and the 48-step average positive,
    buy the assets whose own 12-step return confirms (> +1.0%), split
    34/33/33 across ETH/SOL/RAY.  A genuine broad rally -- all three
    assets jumping together -- is the only entry that fires in a flat
    market, so the bot stays in cash through chop.
  * Dip-recovery leg: when the average 12-step return falls below -1.0%
    while the 48-step average is still above -0.5% (a dip, not a
    downtrend), buy the assets whose own 12-step return confirms the dip
    (< -0.5%).  Exit on the +1.0% rip, on a deeper -2.0% slide, or on a
    -2.0% 48-step trend break.
  * Protection: while holding the breakout leg, exit everything on a
    sustained decline (avg 12-step <= -1.5%, avg 24-step <= -2.0%, or avg
    48-step <= -3.0%) or a 5% trailing stop from the peak of total
    holdings.  A crash therefore costs a few percent at most instead of
    the full -10% a buy-and-hold entry would ride down.
  * Everything is deterministic: no randomness, no clock, no network,
    standard library only.  The bot tracks its own ledger (balance,
    positions, pending fills) exactly as the rules define it, so its
    decisions depend only on the candles it has seen.
"""

import json
import sys

ASSETS = ("ETH", "SOL", "RAY")
WEIGHT = {"ETH": 34, "SOL": 33, "RAY": 33}
FEE_NUM = 9970
FEE_DEN = 10000
SCALE = 10 ** 12

# Entry / exit thresholds (fractions, not percent).
BO_R12 = 0.015    # breakout: average 12-step return above +1.5%
BO_R24 = 0.010    # breakout: average 24-step return above +1.0%
BO_R48 = 0.0      # breakout: average 48-step return positive
BO_OWN12 = 0.010  # breakout: asset's own 12-step return above +1.0%
MR_R12 = -0.010   # dip: average 12-step return below -1.0%
MR_R48 = -0.005   # dip: average 48-step return still above -0.5%
MR_OWN12 = -0.005  # dip: asset's own 12-step return below -0.5%
MR_RIP = 0.010    # dip exit: average 12-step return back above +1.0%
MR_CUT = -0.020   # dip exit: average 12-step return below -2.0%
MR_TREND = -0.020  # dip exit: average 48-step return below -2.0%
MR_TRAIL = 0.03   # dip exit: 3% trailing stop from peak holdings
BO_X12 = -0.015   # breakout exit: average 12-step return below -1.5%
BO_X24 = -0.020   # breakout exit: average 24-step return below -2.0%
BO_X48 = -0.030   # breakout exit: average 48-step return below -3.0%
BO_TRAIL = 0.05   # breakout exit: 5% trailing stop from peak holdings
COOLDOWN_STEPS = 12


class Ledger:
    """The bot's own books, mirroring the rules' accounting exactly."""

    def __init__(self):
        self.balance = SCALE  # pBTC, starts at 1 BTC
        self.pos = {a: 0 for a in ASSETS}  # quantities in 1e-12 units
        self.pending = {a: [] for a in ASSETS}  # (kind, amount) not yet filled
        self.pending_spend = 0

    def apply_fills(self, asset, open_price):
        """Fills waiting for this asset settle at this candle's open."""
        for kind, amount in self.pending[asset]:
            if kind == "buy":
                spend = amount
                qty = ((spend * FEE_NUM // FEE_DEN) * SCALE) // open_price
                if qty == 0:
                    continue
                self.balance -= spend
                self.pos[asset] += qty
            else:  # sell
                qty = amount
                proceeds = (qty * open_price // SCALE) * FEE_NUM // FEE_DEN
                self.balance += proceeds
                self.pos[asset] -= qty
        self.pending[asset] = []
        self.pending_spend = sum(
            amt for a in ASSETS for (k, amt) in self.pending[a] if k == "buy"
        )

    def total_holdings(self, latest_close):
        total = self.balance
        for a in ASSETS:
            if self.pos[a] and latest_close.get(a) is not None:
                total += self.pos[a] * latest_close[a] // SCALE
        return total

    def buy(self, asset, pct, total):
        spend = total * pct // 100
        if spend <= 0 or spend > self.balance - self.pending_spend:
            return None
        self.pending[asset].append(("buy", spend))
        self.pending_spend += spend
        return {"action": "buy", "pct": pct}

    def sell(self, asset, pct, total, close):
        if self.pos[asset] <= 0:
            return None
        qty = (total * pct // 100) * SCALE // close
        if qty <= 0:
            return None
        qty = min(qty, self.pos[asset])
        self.pending[asset].append(("sell", qty))
        return {"action": "sell", "pct": pct}


def main():
    ledger = Ledger()
    # Closes of fully completed steps: list of {asset: close}.
    hist = []
    # Closes of the step currently being answered.
    cur = {}
    cur_t = None
    step_no = 0
    latest_close = {}
    mode = None  # None | "bo" | "mr"
    peak = SCALE
    cool_until = -1
    out = sys.stdout

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            candle = json.loads(line)
            asset = candle["asset"]
            close = int(candle["close"])
            open_price = int(candle["open"])
            t = int(candle["t"])
        except (KeyError, TypeError, ValueError):
            out.write('{"action":"hold"}\n')
            out.flush()
            continue
        if asset not in ASSETS or close <= 0 or open_price <= 0:
            # Unknown asset or a non-positive price can never be traded
            # safely (division by zero in sizing / returns).  Answer
            # hold and leave every book untouched.
            out.write('{"action":"hold"}\n')
            out.flush()
            continue

        # A new step starts: commit the previous step's closes.
        if cur_t is None or t != cur_t:
            if cur:
                hist.append(cur)
                step_no += 1
            cur = {}
            cur_t = t

        # This asset's pending orders fill at this candle's open.
        ledger.apply_fills(asset, open_price)
        cur[asset] = close
        latest_close[asset] = close

        # Close series per asset: completed steps plus ONLY this asset's
        # current close.  Closes of other assets from this step are
        # deliberately not used in signals: they arrive on their own
        # lines, and the validated design reads each asset against the
        # last fully completed step (plus its own fresh close).  (They
        # still count in total holdings via latest_close below, exactly
        # as the rules define E at the moment a line is answered.)
        series = {}
        for a in ASSETS:
            s = [h[a] for h in hist if a in h]
            if a == asset:
                s = s + [cur[a]]
            series[a] = s

        def avg_ret(n):
            total = 0.0
            for a in ASSETS:
                s = series[a]
                if len(s) < n + 1:
                    return None
                total += s[-1] / s[-1 - n] - 1
            return total / 3.0

        def own_ret(n):
            s = series[asset]
            if len(s) < n + 1:
                return None
            return s[-1] / s[-1 - n] - 1

        total = ledger.total_holdings(latest_close)
        holding = any(ledger.pos[a] > 0 for a in ASSETS)
        r12 = avg_ret(12)
        r24 = avg_ret(24)
        r48 = avg_ret(48)
        own12 = own_ret(12)
        action = {"action": "hold"}

        if holding:
            if total > peak:
                peak = total
            dd_peak = total / peak - 1 if peak else 0.0
            exit_now = False
            if mode == "mr":
                if (
                    dd_peak <= -MR_TRAIL
                    or (r12 is not None and r12 >= MR_RIP)
                    or (r12 is not None and r12 <= MR_CUT)
                    or (r48 is not None and r48 <= MR_TREND)
                ):
                    exit_now = True
            else:  # breakout mode (or mode unset but holding)
                if (
                    dd_peak <= -BO_TRAIL
                    or (r12 is not None and r12 <= BO_X12)
                    or (r24 is not None and r24 <= BO_X24)
                    or (r48 is not None and r48 <= BO_X48)
                ):
                    exit_now = True
            if exit_now:
                sold = ledger.sell(asset, 100, total, close)
                if sold is not None:
                    action = sold
                    if sum(1 for a in ASSETS if ledger.pos[a] > 0) == 1:
                        cool_until = step_no + COOLDOWN_STEPS
                        peak = SCALE
                        mode = None
        elif step_no > cool_until:
            if r12 is not None and r24 is not None and r48 is not None:
                if (
                    r12 > BO_R12
                    and r24 > BO_R24
                    and r48 > BO_R48
                    and own12 is not None
                    and own12 > BO_OWN12
                ):
                    mode = "bo"
                    peak = total
                    bought = ledger.buy(asset, WEIGHT[asset], total)
                    if bought is not None:
                        action = bought
                elif (
                    r12 < MR_R12
                    and r48 > MR_R48
                    and own12 is not None
                    and own12 < MR_OWN12
                ):
                    mode = "mr"
                    peak = total
                    bought = ledger.buy(asset, WEIGHT[asset], total)
                    if bought is not None:
                        action = bought

        out.write(json.dumps(action, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
