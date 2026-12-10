"""Momentum scalper for the Pump.fun 6h paper sprint (agent-fun/replay/v2).

Strategy, in one paragraph: watch every new bonding curve from its
CreateEvent; buy only coins that prove demand first — price up at least
20% from creation on at least 8 trades, not yet past 2x, AND with
sustained buy pressure (all of the last 10 trades are buys).  The
buy-pressure filter is the point: on the dev window, coins that merely
rose 20% went on to hit -8% before +30% about two times in three, while
coins whose last 10 trades were all buys were near breakeven after fees
instead of losing ~2.8% per round trip to them.  Risk a fixed 0.10 SOL per
coin, at most 5 coins at once; then exit fast and mechanically — take
profit at +30% over entry, stop out at -8%, trail a 7% pullback off the
peak once the trade is up 10%, and dump anything that has gone nowhere
after ~24 minutes so the slot can work on a fresher coin.  The guardrail
needs at least 20 distinct coins round-tripped at 0.01 SOL or more, so
exits are the point: every exit frees a slot for the next candidate.

Deterministic: no clock, no randomness, no environment reads.  All state
is plain dicts kept in first-seen order; prices are floats derived only
from the reserves the harness reports, so two runs decide identically.

The grader runs this as ``python3 -P -s /bot/main.py`` with
``PYTHONHASHSEED=0``; output goes only to stdout as protocol replies
(diagnostics, if any, to stderr).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bot  # noqa: E402  (after the sys.path line: -P leaves the script dir off sys.path)

LAMPORTS_PER_SOL = makefun_bot.LAMPORTS_PER_SOL

# --- tunables (all in lamports / basis points / slots) -----------------------
STAKE_LAMPORTS = LAMPORTS_PER_SOL // 10          # 0.10 SOL per coin
ENTRY_RISE_BPS = 2000                            # buy once +20% over creation
ENTRY_MAX_BPS = 10000                            # never chase past 2x creation
MIN_TRADES = 8                                   # need real activity, not one buy
BUY_WINDOW = 10                                  # buy-pressure window (trades)
BUY_MIN_BUYS = 10                                # ...all 10 of them buys
TAKE_PROFIT_BPS = 3000                           # sell at +30% over entry
STOP_LOSS_BPS = 800                              # sell at -8% under entry
TRAIL_ARM_BPS = 1000                             # trailing stop arms at +10%
TRAIL_DROP_BPS = 700                             # sell 7% below the peak
MAX_HOLD_SLOTS = 3600                            # ~24 min, then free the slot
STALE_EXIT_BPS = 500                             # ...if under +5% at that point
SLIPPAGE_BPS = 500                               # 5% slippage guard, both sides

# --- per-mint bookkeeping (dicts only, first-seen order) --------------------
created_price = {}   # mint -> creation price (quote lamports per token)
decided = {}         # mint -> True once we bought it or passed on it
entry_price = {}     # mint -> price we bought at
peak_price = {}      # mint -> highest price seen since entry
entry_slot = {}      # mint -> slot we bought at
recent_buys = {}     # mint -> list of the last BUY_WINDOW trade sides (1 buy / 0 sell)


def _price(curve):
    """Current price of a curve: virtual quote per virtual token."""
    if curve.virtual_token_reserves <= 0:
        return 0.0
    return curve.virtual_quote_reserves / curve.virtual_token_reserves


def on_batch(state, batch):
    caps = state.hello["caps"]
    tx = state.tx_fee_lamports()
    orders = []

    # Mints with a sell already in flight: never sell twice.
    selling = set()
    for p in state.pending.values():
        if p.order["side"] == "sell":
            selling.add(p.order["mint"])

    # 1. Learn from this batch's events (state.curves is already current).
    for e in batch["events"]:
        mint = e["mint"]
        if e["event"] == "CreateEvent":
            if mint not in created_price:
                vt = int(e["virtual_token_reserves"])
                vq = int(e["virtual_quote_reserves"])
                if vt > 0:
                    created_price[mint] = vq / vt
        elif e["event"] == "TradeEvent":
            is_buy = e.get("is_buy")
            if is_buy is not None:
                window = recent_buys.get(mint)
                if window is None:
                    window = recent_buys[mint] = []
                window.append(1 if is_buy else 0)
                if len(window) > BUY_WINDOW:
                    del window[0 : len(window) - BUY_WINDOW]

    # 2. Exits first: a sell frees a slot for the next candidate.
    for mint, holding in list(state.positions.items()):
        if mint in selling:
            continue
        curve = state.curves.get(mint)
        if curve is None or curve.complete:
            continue
        price = _price(curve)
        if price <= 0.0:
            continue
        entered = entry_price.get(mint)
        if entered is None or entered <= 0.0:
            # A position we did not open through on_batch (should not happen);
            # hold it and let the harness close it at completion / flatten.
            continue
        if price > peak_price.get(mint, entered):
            peak_price[mint] = price
        peak = peak_price[mint]
        sell = False
        if price >= entered * (1.0 + TAKE_PROFIT_BPS / 10000.0):
            sell = True  # take profit
        elif price <= entered * (1.0 - STOP_LOSS_BPS / 10000.0):
            sell = True  # stop loss
        elif peak >= entered * (1.0 + TRAIL_ARM_BPS / 10000.0) and price <= peak * (
            1.0 - TRAIL_DROP_BPS / 10000.0
        ):
            sell = True  # trailing stop on a winner fading
        elif (
            state.slot - entry_slot.get(mint, state.slot) >= MAX_HOLD_SLOTS
            and price <= entered * (1.0 + STALE_EXIT_BPS / 10000.0)
        ):
            sell = True  # stale: free the slot for a fresher coin
        if sell:
            orders.append(
                {
                    "side": "sell",
                    "mint": mint,
                    "token_amount": holding.token_amount,
                    "max_slippage_bps": SLIPPAGE_BPS,
                }
            )
            selling.add(mint)

    # 3. Entries: momentum with a ceiling, in batch event order.
    if len(orders) < caps["max_orders_per_batch"]:
        slots = caps["max_open_positions"] - state.committed_position_count()
        # Sells decided above free slots only once they fill, so count the
        # sells we just sent as still occupying their slot this batch.
        free = state.free_cash_lamports()
        for e in batch["events"]:
            if len(orders) >= caps["max_orders_per_batch"] or slots <= 0:
                break
            mint = e["mint"]
            if mint in decided:
                continue
            curve = state.curves.get(mint)
            if curve is None or curve.complete:
                continue
            if mint in state.positions:
                continue
            create = created_price.get(mint)
            if create is None or create <= 0.0:
                continue
            if curve.trades < MIN_TRADES:
                continue
            window = recent_buys.get(mint)
            if window is None or len(window) < BUY_WINDOW:
                continue  # need a full buy-pressure window first
            if sum(window) < BUY_MIN_BUYS:
                continue  # no sustained buy pressure; keep watching
            price = _price(curve)
            if price < create * (1.0 + ENTRY_RISE_BPS / 10000.0):
                continue  # no momentum yet; keep watching
            if price > create * (1.0 + ENTRY_MAX_BPS / 10000.0):
                decided[mint] = True  # ran too far already; pass for good
                continue
            cap = state.max_buy_lamports(mint)
            if cap < STAKE_LAMPORTS:
                continue  # size cap too small; retry on a later batch
            if free < STAKE_LAMPORTS + tx:
                break  # out of cash; stop scanning entries this batch
            orders.append(
                {
                    "side": "buy",
                    "mint": mint,
                    "quote_lamports": STAKE_LAMPORTS,
                    "max_slippage_bps": SLIPPAGE_BPS,
                }
            )
            decided[mint] = True
            entry_price[mint] = price
            peak_price[mint] = price
            entry_slot[mint] = state.slot
            free -= STAKE_LAMPORTS + tx
            slots -= 1

    return orders


def on_done(state, done):
    # Positions the harness flattens at the end are its closes, not ours.
    # Nothing to write: the bot speaks only in replies to batches.
    return None


if __name__ == "__main__":
    makefun_bot.run(on_batch, on_done=on_done)
