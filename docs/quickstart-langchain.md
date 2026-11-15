# Quick-start: LangChain + Execucern

This tutorial shows the smallest useful integration pattern: expose a LangChain tool whose implementation routes through Execucern immediately before the real side effect.

The example uses a read-only order search first. It then shows how to add an exact-action approval for a refund. The guard is inside the tool implementation so the model cannot bypass it by choosing a different wrapper.

## Requirements

- Python 3.10+
- The Execucern repository checkout
- LangChain Core

Install the local package and LangChain Core:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
pip install langchain-core
```

## Step 1: Create the firewall

```python
import os
from execucern import Firewall, Rule

firewall = Firewall(
    rules={
        "search_orders": Rule(allow=True),
        "refund_order": Rule(allow=True, require_approval=True),
    },
    approval_secret=os.environ["EXECUCERN_APPROVAL_SECRET"],
)
```

Load the approval secret from a secret manager or environment in development. Do not commit it.

## Step 2: Wrap a LangChain tool

```python
from langchain_core.tools import tool


def _search_orders(query: str) -> str:
    # Replace this with your database or service call.
    return f"Search results for: {query}"


@tool
def search_orders(query: str) -> str:
    """Search orders. This operation is read-only."""
    return firewall.execute(
        actor="support-agent",
        tool="search_orders",
        arguments={"query": query},
        fn=_search_orders,
    )
```

The model sees a normal LangChain tool. The actual function call is guarded by Execucern. If the tool name is removed from the firewall policy, the call fails closed and `_search_orders` is never reached.

## Step 3: Add the tool to an agent

Use the agent constructor appropriate to your LangChain version. The important integration rule is unchanged: register the guarded tool, never the unguarded implementation.

```python
from langchain.agents import create_agent

agent = create_agent(
    model="YOUR_MODEL_NAME",
    tools=[search_orders],
)

result = agent.invoke({"messages": [{"role": "user", "content": "Find late shipments"}]})
print(result)
```

If your application uses a different LangChain agent API, keep the same tool-wrapper pattern and adapt only the agent construction code.

## Step 4: Protect a refund tool with exact approval

A model should not manufacture its own approval. Your application or an independently authenticated approval service must issue the token after reviewing the exact action.

```python
from execucern import ApprovalToken


def _refund_order(order_id: str, amount: int) -> str:
    # Replace this with the protected business API.
    return f"Refunded {amount} for {order_id}"


def refund_order_with_approval(order_id: str, amount: int, approval: ApprovalToken | None = None) -> str:
    return firewall.execute(
        actor="support-agent",
        tool="refund_order",
        arguments={"order_id": order_id, "amount": amount},
        fn=_refund_order,
        approval=approval,
    )
```

When the agent proposes a refund, pause the execution path, display the exact order and amount to an authorized reviewer, and issue a token only after approval:

```python
refund_args = {"order_id": "order_123", "amount": 20}
approval = ApprovalToken.issue(
    actor="support-agent",
    tool="refund_order",
    arguments=refund_args,
    secret=os.environ["EXECUCERN_APPROVAL_SECRET"],
    ttl_seconds=300,
)

result = refund_order_with_approval(approval=approval, **refund_args)
```

Changing `order_id`, `amount`, actor, or tool causes the token check to fail. Reusing the same token is blocked.

## Step 5: Capture audit events

```python
events: list[dict] = []
firewall = Firewall(
    rules={"search_orders": Rule(allow=True)},
    approval_secret=os.environ["EXECUCERN_APPROVAL_SECRET"],
    audit_sink=events.append,
)
```

Events contain the decision, reason, actor, tool, argument hash, and redacted arguments. Forward them to your existing logging or SIEM system. Do not treat the default callback as immutable evidence.

## Production boundary checklist

Before using this pattern for real consequential actions:

1. Prevent direct access to the underlying function, credentials, or MCP session.
2. Use an established identity provider instead of trusting an agent-supplied actor string.
3. Store approval and revocation state outside the model process.
4. Recheck authorization immediately before the side effect.
5. Add idempotency, timeout, retry, and uncertain-outcome handling.
6. Redact sensitive payloads and define retention/deletion rules.
7. Test denied, mismatched, expired, replayed, malformed, and cross-tenant calls.

Execucern is a local pre-execution policy component. It is not a replacement for LangChain security, MCP authorization, sandbox isolation, or a production governance control plane.
