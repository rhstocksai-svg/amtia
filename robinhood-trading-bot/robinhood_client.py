"""Robinhood Agentic Trading MCP client.

STUB: place_order / get_account_state / get_quote need real MCP tool calls
wired in before this can run live. See SKILL.md "Moving from offline stub
to live" for the exact steps — Robinhood has not published a stable public
schema, so confirm actual tool names and parameters (dollar notional vs.
share quantity) before wiring these up.
"""

from __future__ import annotations


class RobinhoodClient:
    def __init__(self, live: bool = False):
        self.live = live

    def get_account_state(self) -> dict:
        if self.live:
            raise NotImplementedError(
                "TODO (live): call the robinhood-trading MCP tool for account "
                "state and map its response to {'account_value': float}."
            )
        return {"account_value": 100_000.0}

    def get_quote(self, ticker: str) -> dict:
        if self.live:
            raise NotImplementedError(
                "TODO (live): call the robinhood-trading MCP tool for a quote "
                "and map its response to {'price': float, 'todays_volume_dollars': float}."
            )
        return {"price": 100.0, "todays_volume_dollars": 10_000_000.0}

    def place_order(self, ticker: str, dollars: float, side: str) -> dict:
        if self.live:
            raise NotImplementedError(
                "TODO (live): call the robinhood-trading MCP tool to place an "
                "order. Confirm whether it expects dollar notional or share "
                "quantity before wiring this up, and map its response to "
                "{'fill_price': float}."
            )
        return {"fill_price": 100.0}
