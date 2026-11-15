# Execucern Execution Firewall is now public

AI agents are becoming good at taking actions. The hard part is deciding whether a particular action should be allowed to run.

Today we are opening [Execucern Execution Firewall](https://github.com/mubayyingcc-AI/execucern-firewall), a small, model-agnostic Python guard for the boundary between an agent and its tools.

Execucern is designed for the moment before a tool call creates a side effect. It can:

- default-deny unknown tools;
- return `ALLOW`, `BLOCK`, or `ESCALATE`;
- bind approval to the exact actor, tool, and arguments;
- prevent approval-token replay;
- enforce simple call limits; and
- emit redacted audit events.

The first integration is intentionally small:

```python
firewall.execute(
    actor="support-agent",
    tool="search_orders",
    arguments={"query": "late shipment"},
    fn=search_orders,
)
```

It works beside existing agent frameworks and MCP clients. It does not require replacing a harness, routing prompts to a hosted service, or adopting a new control plane.

This is an alpha developer component, not a claim of complete security. It does not provide identity, network isolation, MCP OAuth, immutable audit storage, prompt-injection prevention, or deterministic live replay. The host application must place the guard at the last trusted boundary and prevent alternate unguarded paths.

We are looking for developers who are shipping agents that can send email, issue refunds, mutate records, deploy code, or call external APIs. Try wrapping one consequential tool call, tell us which framework you use, and open an issue with the integration shape you need next.

Repository: <https://github.com/mubayyingcc-AI/execucern-firewall>

Quick start:

```bash
git clone https://github.com/mubayyingcc-AI/execucern-firewall.git
cd execucern-firewall
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -q
```

The project is Apache-2.0 licensed. Contributions, threat-model critiques, framework adapters, and real-world failure cases are welcome.
