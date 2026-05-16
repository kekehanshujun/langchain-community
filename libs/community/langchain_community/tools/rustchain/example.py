"""Example agent loop for the RustChain tool.

Run with:

    python -m langchain_community.tools.rustchain.example
"""

from __future__ import annotations

import logging
import os

from langchain_community.tools.rustchain import RustChainTool

logger = logging.getLogger(__name__)


def pick_bounty_to_claim(bounties: list[dict]) -> dict | None:
    """Pick the highest advertised RTC bounty from a small candidate list."""
    if not bounties:
        return None
    return max(bounties, key=lambda bounty: bounty.get("reward_rtc", 0.0))


def main() -> None:
    wallet_id = os.getenv("RUSTCHAIN_WALLET_ID", "scott")
    tool = RustChainTool()

    health = tool.get_node_health()
    epoch = tool.get_current_epoch()
    balance = tool.check_balance(wallet_id)
    bounties = tool.list_bounties(limit=10)
    selected = pick_bounty_to_claim(bounties)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logger.info("RustChain healthy: %s", health.get("ok"))
    logger.info("Current epoch: %s", epoch.get("epoch"))
    logger.info("%s balance: %s RTC", wallet_id, balance)
    if selected:
        logger.info(
            "Suggested bounty: "
            "#%s (%s RTC) %s",
            selected["issue_number"],
            selected["reward_rtc"],
            selected["url"],
        )


if __name__ == "__main__":
    main()
