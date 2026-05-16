# RustChain Tool

`RustChainTool` lets LangChain agents query RustChain's public network API and
the RustChain bounty tracker.

```python
from langchain_community.tools.rustchain import RustChainTool

tool = RustChainTool()

health = tool.get_node_health()
epoch = tool.get_current_epoch()
balance = tool.check_balance("scott")
bounties = tool.list_bounties(limit=5)

print(health)
print(epoch)
print(balance)
print(bounties[0]["url"])
```

Agents can call the tool with an action payload:

```python
tool.invoke({"action": "get_node_health"})
tool.invoke({"action": "get_current_epoch"})
tool.invoke({"action": "check_balance", "wallet_id": "scott"})
tool.invoke({"action": "list_bounties", "limit": 10})
```

The default node is `https://rustchain.org`. To use another node:

```python
tool = RustChainTool(base_url="https://50.28.86.131", verify_ssl=False)
```

Open bounties are searched from
`https://github.com/Scottcjn/rustchain-bounties`. If you hit GitHub's anonymous
rate limit, set `GITHUB_TOKEN` or pass `github_token=...`.
