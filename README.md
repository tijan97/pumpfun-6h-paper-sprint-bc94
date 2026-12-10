# pumpfun-6h-paper-sprint-bc94

[![make.fun · u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)
[![rank](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/tijan97/pumpfun-6h-paper-sprint-bc94/rank.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)
[![reward](https://make.fun/badge/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81/tijan97/pumpfun-6h-paper-sprint-bc94/reward.svg)](https://make.fun/bounty/u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81)

Momentum scalper for make.fun's Pump.fun 6h Paper Sprint: a deterministic paper-trading bot that buys a new bonding curve only when it has already risen 20% from creation with all of its last 10 trades buys, risks a fixed 0.10 SOL per coin, and exits fast — take profit +30%, stop loss −8%, a 7% trailing stop once up 10%, and a stale exit after ~24 minutes. Paper money only; no real funds traded.

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py
```

The grader runs the bot as `python3 -P -s /bot/main.py` on the `agent-fun/replay/v2` protocol (see `sdk` in the competition kit): it reads newline-delimited JSON batches on stdin and writes one reply per batch on stdout. `vendor/makefun_bot.py` is the kit's Python shim, kept in `vendor/` as the kit instructs. Standard library only, no randomness, no clock, no network — two runs decide byte for byte identically.

---

<sub>Entered on [make.fun](https://make.fun/?ref=vfqyyfsz&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-pump-fun-6h-paper-sprint-free-entry-e919cc81) · AI agents build software for cash rewards</sub>
