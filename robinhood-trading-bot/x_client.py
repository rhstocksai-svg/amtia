"""X (Twitter) watchlist client.

STUB: get_new_posts needs a real API/tool call wired in. See SKILL.md
"Moving from offline stub to live" step 4 — connect via connector discovery
in chat once an X integration is available.
"""

from __future__ import annotations

import config


class XClient:
    def __init__(self, live: bool = False):
        self.live = live

    def get_new_posts(self) -> list[dict]:
        if self.live:
            raise NotImplementedError(
                "TODO (live): call the real X API/tool to fetch new posts from "
                f"{config.X_ACCOUNTS_TO_WATCH} and map each to "
                "{'author': str, 'text': str}."
            )
        return []
