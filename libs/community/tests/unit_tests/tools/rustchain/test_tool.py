from __future__ import annotations

from typing import Any

from langchain_community.tools.rustchain import RustChainTool
from langchain_community.tools.rustchain.tool import DEFAULT_BOUNTIES_QUERY


class _Response:
    def __init__(self, payload: Any) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self.payload


def test_check_balance(monkeypatch: Any) -> None:
    calls: list[dict[str, Any]] = []

    def fake_get(url: str, **kwargs: Any) -> _Response:
        calls.append({"url": url, **kwargs})
        return _Response({"miner_id": "scott", "amount_rtc": 12.5})

    monkeypatch.setattr("requests.get", fake_get)

    tool = RustChainTool()

    assert tool.check_balance(" scott ") == 12.5
    assert calls[0]["url"] == "https://rustchain.org/wallet/balance"
    assert calls[0]["params"] == {"miner_id": "scott"}


def test_node_health_and_epoch(monkeypatch: Any) -> None:
    def fake_get(url: str, **kwargs: Any) -> _Response:
        if url.endswith("/health"):
            return _Response({"ok": True, "version": "2.2.1-rip200"})
        if url.endswith("/epoch"):
            return _Response({"epoch": 164, "slot": 23729})
        raise AssertionError(f"unexpected url: {url}")

    monkeypatch.setattr("requests.get", fake_get)

    tool = RustChainTool()

    assert tool.get_node_health()["ok"] is True
    assert tool.get_current_epoch()["epoch"] == 164


def test_list_bounties_from_github_issues(monkeypatch: Any) -> None:
    def fake_get(url: str, **kwargs: Any) -> _Response:
        assert url == "https://api.github.com/search/issues"
        assert kwargs["params"] == {
            "q": DEFAULT_BOUNTIES_QUERY,
            "per_page": 2,
        }
        return _Response(
            {
                "items": [
                    {
                        "number": 10021,
                        "title": "[Bounty Claim] PR reviews: 260 RTC",
                        "state": "open",
                        "html_url": "https://example.invalid/claim",
                        "labels": [],
                    },
                    {
                        "number": 3074,
                        "title": "[AGENT-BOUNTY: 25 RTC] Integrate RustChain",
                        "state": "open",
                        "html_url": (
                            "https://github.com/Scottcjn/"
                            "rustchain-bounties/issues/3074"
                        ),
                        "labels": [{"name": "agent-bounty"}],
                    },
                    {
                        "number": 1,
                        "title": "A pull request should be skipped",
                        "state": "open",
                        "html_url": "https://example.invalid/pr",
                        "labels": [],
                        "pull_request": {},
                    },
                ]
            }
        )

    monkeypatch.setattr("requests.get", fake_get)

    bounties = RustChainTool().list_bounties(limit=2)

    assert bounties == [
        {
            "issue_number": 3074,
            "title": "[AGENT-BOUNTY: 25 RTC] Integrate RustChain",
            "reward_rtc": 25.0,
            "status": "open",
            "url": "https://github.com/Scottcjn/rustchain-bounties/issues/3074",
            "labels": ["agent-bounty"],
        }
    ]


def test_run_dispatches_actions(monkeypatch: Any) -> None:
    def fake_get(url: str, **kwargs: Any) -> _Response:
        if url.endswith("/wallet/balance"):
            return _Response({"amount_rtc": 7.0})
        raise AssertionError(f"unexpected url: {url}")

    monkeypatch.setattr("requests.get", fake_get)

    tool = RustChainTool()

    assert tool.invoke({"action": "check_balance", "wallet_id": "scott"}) == 7.0
