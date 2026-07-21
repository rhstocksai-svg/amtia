"""Core decision logic: exclusion filter, sizing, risk limits, exits, logging."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import config

CASHTAG_RE = re.compile(r"\$([A-Z]{1,5})\b")


def contains_exclusion_phrase(text: str) -> str | None:
    lowered = text.lower()
    for phrase in config.EXCLUSION_PHRASES:
        if phrase.lower() in lowered:
            return phrase
    return None


def extract_tickers(text: str) -> set[str]:
    found = {m.group(1) for m in CASHTAG_RE.finditer(text)}
    return found & config.ALLOWED_TICKERS


def compute_position_size_dollars(account_value: float, todays_volume_dollars: float) -> float:
    return min(
        account_value * config.MAX_POSITION_PCT_OF_ACCOUNT,
        todays_volume_dollars * config.MAX_POSITION_PCT_OF_TODAY_VOLUME,
    )


@dataclass
class Position:
    ticker: str
    entry_price: float
    dollars: float
    opened_at: datetime

    def pct_change(self, current_price: float) -> float:
        return (current_price - self.entry_price) / self.entry_price

    def exit_reason(self, current_price: float, now: datetime) -> str | None:
        pct = self.pct_change(current_price)
        if pct <= config.STOP_LOSS_PCT:
            return "stop_loss"
        if pct >= config.PROFIT_TARGET_PCT:
            return "profit_target"
        if pct <= 0 and now - self.opened_at >= timedelta(hours=config.TIME_STOP_HOURS):
            return "time_stop"
        return None


@dataclass
class RiskState:
    high_water_mark: float
    realized_pnl_today: float = 0.0
    halted_for_day: bool = False
    circuit_breaker_tripped: bool = False

    def register_realized_pnl(self, pnl_dollars: float, account_value: float) -> None:
        self.realized_pnl_today += pnl_dollars
        self.high_water_mark = max(self.high_water_mark, account_value)

    def check_limits(self, account_value: float) -> str | None:
        if self.circuit_breaker_tripped:
            return "circuit_breaker_tripped"
        if self.halted_for_day:
            return "daily_loss_halt"
        if self.realized_pnl_today / self.high_water_mark <= config.DAILY_LOSS_HALT_PCT:
            self.halted_for_day = True
            return "daily_loss_halt"
        drawdown = (account_value - self.high_water_mark) / self.high_water_mark
        if drawdown <= config.DRAWDOWN_CIRCUIT_BREAKER_PCT:
            self.circuit_breaker_tripped = True
            return "circuit_breaker_tripped"
        return None

    def resume_after_circuit_breaker(self, confirmed_by_user: bool) -> None:
        if not confirmed_by_user:
            raise PermissionError("Circuit breaker resume requires explicit user confirmation.")
        self.circuit_breaker_tripped = False


def _append_jsonl(path: str, record: dict) -> None:
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    record = {"ts": datetime.now(timezone.utc).isoformat(), **record}
    with open(path, "a") as f:
        f.write(json.dumps(record) + "\n")


def log_trigger(**fields) -> None:
    _append_jsonl(config.TRIGGER_LOG_PATH, fields)


def log_trade(**fields) -> None:
    _append_jsonl(config.TRADE_LOG_PATH, fields)


class Engine:
    def __init__(self, robinhood_client, x_client, risk_state: RiskState):
        self.robinhood = robinhood_client
        self.x = x_client
        self.risk = risk_state
        self.open_positions: dict[str, Position] = {}
        self.traded_tickers_today: set[str] = set()

    def reset_day(self) -> None:
        self.traded_tickers_today.clear()
        self.risk.realized_pnl_today = 0.0
        self.risk.halted_for_day = False

    def handle_post(self, post: dict, now: datetime | None = None) -> None:
        now = now or datetime.now(timezone.utc)
        text = post.get("text", "")
        author = post.get("author", "")

        excluded_phrase = contains_exclusion_phrase(text)
        if excluded_phrase:
            log_trigger(author=author, text=text, action="excluded", reason=f"exclusion_phrase:{excluded_phrase}")
            return

        tickers = extract_tickers(text)
        if not tickers:
            log_trigger(author=author, text=text, action="ignored", reason="no_watched_ticker")
            return

        account = self.robinhood.get_account_state()
        limit_hit = self.risk.check_limits(account["account_value"])
        if limit_hit:
            log_trigger(author=author, text=text, action="blocked", reason=limit_hit)
            return

        for ticker in tickers:
            if len(self.open_positions) >= config.MAX_CONCURRENT_POSITIONS:
                log_trigger(author=author, text=text, ticker=ticker, action="blocked", reason="max_concurrent_positions")
                continue
            if config.ONE_TRADE_PER_TICKER_PER_DAY and ticker in self.traded_tickers_today:
                log_trigger(author=author, text=text, ticker=ticker, action="blocked", reason="one_trade_per_ticker_per_day")
                continue

            quote = self.robinhood.get_quote(ticker)
            dollars = compute_position_size_dollars(account["account_value"], quote["todays_volume_dollars"])
            if dollars <= 0:
                log_trigger(author=author, text=text, ticker=ticker, action="blocked", reason="zero_size")
                continue

            order = self.robinhood.place_order(ticker=ticker, dollars=dollars, side="buy")
            self.open_positions[ticker] = Position(
                ticker=ticker, entry_price=order["fill_price"], dollars=dollars, opened_at=now
            )
            self.traded_tickers_today.add(ticker)

            log_trigger(author=author, text=text, ticker=ticker, action="triggered", reason="entry")
            log_trade(ticker=ticker, side="buy", dollars=dollars, price=order["fill_price"], reason="entry")

    def check_exits(self, now: datetime | None = None) -> None:
        now = now or datetime.now(timezone.utc)
        for ticker in list(self.open_positions):
            position = self.open_positions[ticker]
            quote = self.robinhood.get_quote(ticker)
            reason = position.exit_reason(quote["price"], now)
            if reason is None:
                continue

            order = self.robinhood.place_order(ticker=ticker, dollars=position.dollars, side="sell")
            pnl = position.pct_change(order["fill_price"]) * position.dollars
            account = self.robinhood.get_account_state()
            self.risk.register_realized_pnl(pnl, account["account_value"])

            log_trade(ticker=ticker, side="sell", dollars=position.dollars, price=order["fill_price"], reason=reason, pnl=pnl)
            del self.open_positions[ticker]


def main(live: bool = False) -> None:
    from robinhood_client import RobinhoodClient
    from x_client import XClient

    robinhood = RobinhoodClient(live=live)
    x = XClient(live=live)

    account = robinhood.get_account_state()
    risk = RiskState(high_water_mark=account["account_value"])
    engine = Engine(robinhood, x, risk)

    while True:
        for post in x.get_new_posts():
            engine.handle_post(post)
        engine.check_exits()
        time.sleep(5)


if __name__ == "__main__":
    main(live=config.ROBINHOOD_LIVE)
