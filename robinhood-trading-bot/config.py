"""Tunable strategy parameters for the instant-reaction X-triggered trading bot."""

# --- Watchlists ---
X_ACCOUNTS_TO_WATCH: list[str] = [
    # e.g. "@example_account"
]

ALLOWED_TICKERS: set[str] = {
    "SPY",
}

# --- Legal safeguard: never trade on posts implying non-public information.
# Do not remove or weaken without re-surfacing the underlying risk to the user first. ---
EXCLUSION_PHRASES: list[str] = [
    "sources tell me",
    "before this is announced",
    "not yet public",
    "hasn't been announced",
    "ahead of the announcement",
    "material non-public",
    "insider",
]

# --- Position sizing (liquidity-aware, not a flat percentage) ---
MAX_POSITION_PCT_OF_ACCOUNT = 0.08
MAX_POSITION_PCT_OF_TODAY_VOLUME = 0.05

# --- Trade frequency limits ---
ONE_TRADE_PER_TICKER_PER_DAY = True
MAX_CONCURRENT_POSITIONS = 3

# --- Exits ---
STOP_LOSS_PCT = -0.06
PROFIT_TARGET_PCT = 0.15
TIME_STOP_HOURS = 2

# --- Account-level risk circuit breakers ---
DAILY_LOSS_HALT_PCT = -0.08
DRAWDOWN_CIRCUIT_BREAKER_PCT = -0.20

# --- Live wiring flags. Flip only per SKILL.md "Moving from offline stub to live". ---
ROBINHOOD_LIVE = False
X_LIVE = False

# --- Logging ---
TRIGGER_LOG_PATH = "logs/trigger_log.jsonl"
TRADE_LOG_PATH = "logs/trade_log.jsonl"
