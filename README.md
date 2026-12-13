# Execucern Execution Firewall

Execucern is a small, model-agnostic **pre-execution policy guard for AI-agent tool calls**.

It sits at the last trusted boundary before a function, HTTP request, database mutation, MCP call, or other side effect runs. It evaluates the exact actor, tool name, and normalized arguments, then returns one of three outcomes:

- `ALLOW` — the call matches policy and may execute.
- `BLOCK` — the call is not permitted, has exceeded a limit, or attempts to reuse an approval.
- `ESCALATE` — the call may be valid in principle but requires an independently authenticated approval for this exact action.

Execucern is intentionally a narrow open-source developer wedge. It does not replace an identity provider, MCP authorization server, network policy, sandbox runtime, immutable audit service, or production control plane. It does not make an LLM deterministic and it does not, by itself, prevent prompt injection. The host must ensure that protected tools cannot bypass the guard.

## Why it exists

AI agents can move from language to consequential actions: sending email, issuing refunds, changing records, deploying code, or calling external APIs. Frameworks and protocols help agents discover and invoke tools, but the application still needs an enforcement point that checks whether a specific actor is allowed to perform a specific action with specific arguments.

Execucern provides that enforcement point as a local Python library. It is designed to work beside LangGraph, OpenAI Agents, CrewAI, PydanticAI, custom Python agents, HTTP adapters, and MCP clients rather than requiring a new agent framework.

## Requirements

- Python 3.10 or newer
- No runtime dependencies
- A host application that can route protected tool calls through the guard

## Installation

### Install from a local checkout

```bash
git clone https://github.com/mubayyingcc-AI/execucern-firewall.git
cd execucern-firewall
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[test]'
```

On Windows PowerShell:

```powershell
git clone https://github.com/mubayyingcc-AI/execucern-firewall.git
cd execucern-firewall
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[test]"
```

### Verify the installation

```bash
pytest -q
python examples/basic.py
```

The current test suite covers unknown-tool denial, exact argument binding, approval replay protection, secret redaction, and call limits.

## Five-minute integration

Create a firewall with an explicit allowlist and pass the protected callable through `execute`:

```python
from execucern import Firewall, Rule


def search_orders(query: str):
    # Your real implementation can call a database, service, or MCP client.
    return {"query": query, "matches": []}


firewall = Firewall(
    rules={
        "search_orders": Rule(allow=True),
    },
    approval_secret="load-this-from-a-secret-manager",
)

result = firewall.execute(
    actor="support-agent",
    tool="search_orders",
    arguments={"query": "late shipment"},
    fn=search_orders,
)

print(result)
```

Unknown tools fail closed:

```python
firewall.execute(
    actor="support-agent",
    tool="delete_customer",
    arguments={"customer_id": "cus_123"},
    fn=delete_customer,
)
# Raises PermissionError: BLOCK: TOOL_NOT_ALLOWED
```

The callable is not invoked when the decision is `BLOCK` or `ESCALATE`.

## Policy rules

A `Rule` is deliberately small in the first release:

```python
from execucern import Firewall, Rule

firewall = Firewall(
    rules={
        # Read-only or low-risk operation.
        "get_order": Rule(allow=True),

        # Consequential operation requiring exact approval.
        "refund_order": Rule(allow=True, require_approval=True),

        # Bounded operation: no more than 10 successful decisions per process.
        "add_internal_note": Rule(allow=True, max_calls=10),
    },
    approval_secret="use-a-random-secret-from-your-secret-manager",
)
```

The default behavior is deny. There is no wildcard allow rule in the MVP. This makes an accidental new tool visible during development instead of silently trusted.

## Exact-action approvals

For a consequential tool, an approval must be bound to:

- the actor identity;
- the exact tool name;
- the canonicalized argument object;
- an expiration time; and
- a one-time nonce signed with the approval secret.

Issue the approval only after an independently authenticated human or policy service has reviewed the action:

```python
from execucern import ApprovalToken

arguments = {
    "order_id": "order_123",
    "amount": 20,
    "currency": "USD",
}

approval = ApprovalToken.issue(
    actor="support-agent",
    tool="refund_order",
    arguments=arguments,
    secret=approval_secret,
    ttl_seconds=300,
)

result = firewall.execute(
    actor="support-agent",
    tool="refund_order",
    arguments=arguments,
    fn=refund_order,
    approval=approval,
)
```

Changing the amount, order ID, tool, actor, or expiry invalidates the approval. Reusing the same approval token is blocked. Treat `ESCALATE` as a stop; do not ask the model to self-approve the action.

A minimal approval service should display the exact normalized action and record who approved it. The SDK's local HMAC token is a prototype mechanism. Production deployments should use an established identity system, protected key custody, short-lived authorization artifacts, revocation, and an approval store that is independent from the agent process.

## Decisions and errors

`Firewall.evaluate` returns a structured `Decision` without invoking the tool:

```python
decision = firewall.evaluate(
    actor="support-agent",
    tool="refund_order",
    arguments=arguments,
    approval=approval,
)

print(decision.decision)       # ALLOW, BLOCK, or ESCALATE
print(decision.reason)         # POLICY_MATCH, TOOL_NOT_ALLOWED, ...
print(decision.event_id)       # Correlates with an audit event
print(decision.arguments_hash) # Safe correlation value
```

`Firewall.execute` invokes the callable only when the decision is `ALLOW`. For a blocked or escalated operation it raises `PermissionError`, allowing the host to convert the result into its framework's tool-error or approval workflow.

## Redacted audit events

Pass an `audit_sink` to receive a structured event for every evaluated call:

```python
events = []
firewall = Firewall(
    rules={"send_email": Rule(allow=True)},
    approval_secret=approval_secret,
    audit_sink=events.append,
)
```

An event includes a timestamp, event ID, actor, tool, decision, reason, argument hash, and redacted arguments. Keys containing values such as `token`, `secret`, `password`, `api_key`, or `authorization` are replaced with `[REDACTED]`.

The built-in sink is a callback so the host can send events to its existing logger, OpenTelemetry pipeline, SIEM, or database. The MVP does not claim immutable storage or tamper-proof evidence. Do not log raw credentials or sensitive customer payloads.

## Agent Plugin package

This repository also includes a portable Agent Plugin package shape:

```text
execucern-firewall/
├── plugin.json
└── skills/
    └── execucern-firewall/
        └── SKILL.md
```

`plugin.json` identifies the package and the skill teaches a compatible agent client when and how to use the guard. The plugin package provides instructions; enforcement still happens in the host application's Python execution path.

The portable manifest is:

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
  "name": "execucern-firewall",
  "description": "Pre-execution policy checks for AI agent tool calls with exact-action approvals and redacted audit events.",
  "version": "0.1.0",
  "skills": ["skills/execucern-firewall/SKILL.md"]
}
```

To use the skill manually, copy or reference the repository's `plugin.json` and `skills/execucern-firewall/SKILL.md` in an Agent Plugin-compatible client. Client-specific discovery and presentation behavior is outside the plugin package itself.

## Framework and MCP integration pattern

Execucern does not require a framework-specific dependency. Wrap the function that your framework or MCP adapter would otherwise call:

```python
def guarded_tool_call(actor, tool_name, tool_arguments, tool_function, approval=None):
    return firewall.execute(
        actor=actor,
        tool=tool_name,
        arguments=tool_arguments,
        fn=tool_function,
        approval=approval,
    )
```

For MCP, the guard belongs between the agent's tool-dispatch code and the MCP client's `call_tool` operation. The MCP server's own OAuth and authorization requirements remain necessary. Execucern adds application-specific action policy; it does not replace MCP transport authorization.

Example shape:

```python
def call_mcp_tool(actor, name, arguments, approval=None):
    return firewall.execute(
        actor=actor,
        tool=f"mcp:{name}",
        arguments=arguments,
        fn=lambda **kwargs: mcp_session.call_tool(name, kwargs),
        approval=approval,
    )
```

The host must also prevent the agent from obtaining a second unguarded MCP session or direct credential path.

## Documentation

- [LangChain quick-start](docs/quickstart-langchain.md) — wrap LangChain tools with the firewall and add exact-action approvals.
- [Launch announcement](LAUNCH_ANNOUNCEMENT.md) — project positioning and the first developer CTA.
- [X/Twitter thread](TWITTER_THREAD.md) — short-form launch copy.
- [Contributing guide](CONTRIBUTING.md) — local setup, testing, review, and security-sensitive change expectations.
- [Security policy](SECURITY.md) — scope, reporting, disclosure, and deployment limitations.
- [Fact-check and product plan](FACT_CHECK_AND_PRODUCT_PLAN.md) — evidence, competitive positioning, and roadmap rationale.
- [LangChain security audit](SECURITY_AUDIT_LANGCHAIN.md) — local malicious-call simulation and honest coverage report.
- [Optional DLP overlay](docs/dlp-overlay.md) — custom regex patterns, nested argument scanning, and entropy analysis.
- [Korako Yolawani standard](docs/korako/README.md) — normative authority boundary, architecture map, and independent Boundary Assault Suite.
- [PyPI Trusted Publishing guide](docs/pypi-trusted-publishing.md) — exact GitHub and PyPI configuration for this repository.
- [Changelog](CHANGELOG.md) and [v0.1.0 release notes](RELEASE_NOTES_v0.1.0.md).

GitHub Actions run the test suite, LangChain audit simulation, package build, and distribution checks. The PyPI workflow publishes only from version tags after the test/build job passes and requires PyPI Trusted Publishing to be configured for the repository's `pypi` environment.

## Security model and limitations

Execucern is useful only when it is placed at the last trusted boundary before the side effect. It is not a complete security system. In particular, the MVP does not provide:

- identity proof or user authentication;
- network-level complete mediation;
- process or VM isolation;
- MCP OAuth or token management;
- durable revocation across multiple processes;
- transactional exactly-once behavior across external systems;
- immutable or independently anchored audit storage;
- tenant isolation;
- prompt-injection detection;
- deterministic LLM execution or live-state replay; or
- a production security certification or compliance guarantee.

Before connecting consequential production actions, add an established identity provider, protected execution adapters, secret-manager integration, approval authentication, revocation, idempotency, rate limits, tenant isolation, durable audit retention, monitoring, backup/restore procedures, and an independent threat review.

## Development

Install development dependencies and run checks:

```bash
pip install -e '.[test]'
pytest -q
python examples/basic.py
```

The project is intentionally dependency-light. New dependencies should have a clear security and operational reason. Changes to authorization logic should include positive, negative, expiry, replay, malformed-input, and bypass-path tests.

## Roadmap

1. Add a policy-file format and a CLI validator.
2. Add framework adapters based on real user requests.
3. Add redacted recorded tool-result fixtures for offline regression testing.
4. Add a protected server-side approval and revocation adapter.
5. Integrate signed receipts and budgets from the related ActBound research prototype.
6. Add optional control-plane integration with authority envelopes and evidence workflows.

The project will use measured adoption and integration requests to decide which enterprise features belong in a hosted product.

## Related repositories

- [ActBound](https://github.com/mubayyingcc-AI/ActBound) — high-consequence action enforcement research prototype with signed receipts, budgets, and simulated payment controls.
- [Envarith-System](https://github.com/mubayyingcc-AI/Envarith-System) — AI authority and governance control-plane prototype.
- [White Mirror Box](https://github.com/mubayyingcc-AI/white-mirror-box) — separate intent-integrity and execution-governance architecture.

## License

Apache-2.0.

## Live security console

The repository also includes a dependency-free browser console for inspecting execution-boundary decisions before an adapter is reached. It is served by the Node entry point and listens on `PORT` (default `3000`).

```bash
npm start
```

Open `http://localhost:3000`. The console simulates allow, block, escalation, replay, and data-loss findings locally; it does not invoke external side effects.

### Railway deployment

Railway can deploy this repository directly. The service uses `npm start` and exposes `/health.txt` for health checks. No runtime secret is required for the demo console.
