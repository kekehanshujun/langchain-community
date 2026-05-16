"""Tool for querying the RustChain public node and bounty tracker."""

from __future__ import annotations

import os
import re
from typing import Any, Literal, Optional, Type, Union

import requests
from langchain_core.callbacks import CallbackManagerForToolRun
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

DEFAULT_NODE_URL = "https://rustchain.org"
DEFAULT_BOUNTIES_API = "https://api.github.com/search/issues"
DEFAULT_BOUNTIES_QUERY = (
    "repo:Scottcjn/rustchain-bounties state:open author:Scottcjn RTC"
)


class RustChainInput(BaseModel):
    """Input schema for the RustChain tool."""

    action: Literal[
        "check_balance",
        "list_bounties",
        "get_node_health",
        "get_current_epoch",
    ] = Field(description="RustChain action to run.")
    wallet_id: Optional[str] = Field(
        default=None,
        description="RustChain miner id or wallet id, required for check_balance.",
    )
    limit: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Maximum number of bounties to return for list_bounties.",
    )


class RustChainTool(BaseTool):
    """LangChain tool for the RustChain API.

    The tool exposes convenience methods for direct Python use and an action
    dispatcher for agents:

    - ``check_balance(wallet_id: str) -> float``
    - ``list_bounties(limit: int = 10) -> list[dict]``
    - ``get_node_health() -> dict``
    - ``get_current_epoch() -> dict``
    """

    name: str = "rustchain"
    description: str = (
        "Query RustChain network data. Actions: check_balance, list_bounties, "
        "get_node_health, get_current_epoch. Use wallet_id with check_balance."
    )
    args_schema: Type[BaseModel] = RustChainInput
    base_url: str = Field(default=DEFAULT_NODE_URL)
    bounties_api_url: str = Field(default=DEFAULT_BOUNTIES_API)
    timeout: float = Field(default=20.0, gt=0)
    verify_ssl: bool = Field(default=True)
    github_token: Optional[str] = Field(default=None, repr=False)
    user_agent: str = Field(default="langchain-community-rustchain/0.1")

    def check_balance(self, wallet_id: str) -> float:
        """Return the RTC balance for a RustChain miner id or wallet id."""
        wallet_id = wallet_id.strip()
        if not wallet_id:
            raise ValueError("wallet_id is required")

        data = self._get_node_json("/wallet/balance", params={"miner_id": wallet_id})
        if "amount_rtc" not in data:
            raise ValueError(f"RustChain balance response missing amount_rtc: {data}")
        return float(data["amount_rtc"])

    def list_bounties(self, limit: int = 10) -> list[dict[str, Any]]:
        """Return open RustChain bounties from the GitHub Issues tracker."""
        limit = min(max(limit, 1), 100)
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": self.user_agent,
        }
        token = self.github_token or os.getenv("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"

        response = requests.get(
            self.bounties_api_url,
            params={
                "q": DEFAULT_BOUNTIES_QUERY,
                "per_page": limit,
            },
            headers=headers,
            timeout=self.timeout,
            verify=self.verify_ssl,
        )
        response.raise_for_status()

        bounties: list[dict[str, Any]] = []
        for issue in response.json().get("items", []):
            if "pull_request" in issue:
                continue
            title = issue.get("title", "")
            if "claim" in title.lower():
                continue
            labels = [label.get("name", "") for label in issue.get("labels", [])]
            reward_rtc = self._extract_reward_rtc(title, labels)
            if reward_rtc <= 0 and "bounty" not in title.lower():
                continue
            bounties.append(
                {
                    "issue_number": issue.get("number"),
                    "title": title,
                    "reward_rtc": reward_rtc,
                    "status": issue.get("state"),
                    "url": issue.get("html_url"),
                    "labels": labels,
                }
            )
        return bounties

    def get_node_health(self) -> dict[str, Any]:
        """Return RustChain node health from ``GET /health``."""
        return self._get_node_json("/health")

    def get_current_epoch(self) -> dict[str, Any]:
        """Return current RustChain epoch data from ``GET /epoch``."""
        return self._get_node_json("/epoch")

    def _run(
        self,
        action: str,
        wallet_id: Optional[str] = None,
        limit: int = 10,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> Union[float, list[dict[str, Any]], dict[str, Any]]:
        """Dispatch RustChain actions for LangChain agents."""
        if action == "check_balance":
            if wallet_id is None:
                raise ValueError("wallet_id is required for check_balance")
            return self.check_balance(wallet_id)
        if action == "list_bounties":
            return self.list_bounties(limit=limit)
        if action == "get_node_health":
            return self.get_node_health()
        if action == "get_current_epoch":
            return self.get_current_epoch()
        raise ValueError(f"Unsupported RustChain action: {action}")

    def _get_node_json(
        self, path: str, params: Optional[dict[str, Any]] = None
    ) -> dict[str, Any]:
        url = f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"
        response = requests.get(
            url,
            params=params,
            headers={"Accept": "application/json", "User-Agent": self.user_agent},
            timeout=self.timeout,
            verify=self.verify_ssl,
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError(f"RustChain endpoint returned non-object JSON: {data}")
        return data

    @staticmethod
    def _extract_reward_rtc(title: str, labels: list[str]) -> float:
        """Extract a reward amount from issue title or labels."""
        text = " ".join([title, *labels])
        match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:-|to)?\s*(\d+(?:\.\d+)?)?\s*RTC",
            text,
            re.IGNORECASE,
        )
        if not match:
            return 0.0
        if match.group(2):
            return float(match.group(2))
        return float(match.group(1))
