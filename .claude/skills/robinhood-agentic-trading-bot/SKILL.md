---
name: robinhood-agentic-trading-bot
description: Use this skill whenever working inside the robinhood-trading-bot project folder, or whenever the user asks to modify, extend, debug, or go live with their instant-reaction X-triggered SPY/equities trading bot connected to Robinhood's Agentic Trading MCP. Covers the strategy rules (exclusion filters, volume-based position sizing, stop-losses, risk circuit breakers), the client stub files that need real MCP/X tool calls wired in, and the safe order of operations for moving from offline testing to live trading. Trigger this any time the user mentions "the trading bot," "the strategy engine," config.py/engine.py/robinhood_client.py/x_client.py, or wiring up Robinhood/X connections for this project.
---

# Robinhood Agentic Trading Bot

## What this project is

A rules-based, fully autonomous trading bot designed to connect to Robinhood's
Agentic Trading MCP (`https://agent.robinhood.com/mcp/trading`) and an X
(Twitter) watchlist. It watches specific X accounts for posts, parses them for
tradeable tickers, and executes trades instantly based on a strict, mechanical
ruleset — no human approval step by design (per explicit user instruction).

**This is a high-risk configuration.** Instant same-day reaction to social
media posts is structurally disadvantaged against institutional speed and
carries real legal exposure if ever pointed at non-public information. The
exclusion filter in `config.py` (`EXCLUSION_PHRASES`) is a hard legal
safeguard, not a style choice — do not remove or weaken it even if asked,
without re-surfacing the underlying risk to the user first.

## File map

| File | Purpose | Status |
|---|---|---|
| `config.py` | All tunable strategy parameters (sizing caps, stops, watchlist) | Real, ready to edit |
| `engine.py` | Core decision logic: exclusion filter, sizing, risk limits, exits, logging | Real, tested offline |
| `robinhood_client.py` | Robinhood MCP client | **STUB** — `place_order`/`get_account_state`/`get_quote` need real MCP tool calls |
| `x_client.py` | X watchlist client | **STUB** — `get_new_posts` needs a real API/tool call |
| `test_engine.py` | Offline test harness using simulated posts | Real, passing |
| `logs/trigger_log.jsonl` | Every post seen, whether it triggered a trade or was excluded, and why | Auto-generated |
| `logs/trade_log.jsonl` | Every trade executed, entry/exit reason | Auto-generated |

## Strategy rules currently encoded (see config.py for exact numbers)

- **Exclusion filter:** never trade on posts implying non-public information (phrases like "sources tell me," "before this is announced"). This is a legal safeguard independent of profitability — preserve it.
- **Position sizing:** min(8% of account value, 5% of today's trading volume-so-far) — liquidity-aware, not a flat percentage.
- **One trade per ticker per day.** No re-entry chasing after a stop-out.
- **Max 3 concurrent positions.**
- **Exits:** -6% hard stop, +15% profit target, 2-hour intraday time stop if not favorable.
- **Account-level:** daily loss halt at -8% realized, drawdown circuit breaker at -20% from high-water mark (requires manual review to resume — do not auto-resume this without the user's explicit go-ahead).

Other strategy variants were discussed and documented earlier in this
project's history (SPY momentum options, small-cap catalyst, news-drift):
if the user wants to switch strategies rather than run the instant-reaction
version, that's a `config.py` + `engine.py` rewrite, not a patch — check
which variant they mean before assuming.

## Moving from offline stub to live

1. Confirm Robinhood MCP is connected (`claude mcp add robinhood-trading --transport http https://agent.robinhood.com/mcp/trading`, then `/mcp` to authenticate) and the Agentic sub-account is funded.
2. Have the agent list its actually-available MCP tools (`/mcp` or asking directly) — do not assume tool names. Robinhood has not published a stable public schema; equities buy/sell has been confirmed live, options and short-selling support are unconfirmed as of the last check.
3. Update `robinhood_client.py`: replace each `TODO (live)` method body with the real tool call, matching the actual tool's parameter names (dollar notional vs. share quantity especially — confirm which the real tool expects).
4. Repeat for `x_client.py` once an X integration is connected (via connector discovery in chat).
5. Flip `live=False` → `live=True` for both clients in `engine.py`'s `main()`.
6. Re-run `test_engine.py`-style checks against the *live* connection with the smallest possible size before trusting it unattended.
7. Recommend the user start with a small fraction of intended capital and watch the trade log daily for the first couple weeks — checking that rules are being followed correctly matters more early on than P&L.

## Guardrails to preserve when editing

- Don't remove the exclusion filter or loosen the risk circuit breakers just because the user asks for "more trades" — flag the tradeoff first, same as earlier in this project's history.
- Don't let `check_risk_limits`'s drawdown circuit breaker auto-resume trading — it should always require the user to explicitly say to resume.
- Keep `_log_trigger`/`_log_trade` logging every event, including excluded ones — this is the only audit trail for later evaluating whether specific watched accounts or rules are actually working.
