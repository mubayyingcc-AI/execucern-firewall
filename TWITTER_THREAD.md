# X/Twitter launch thread

## Post 1
AI agents can now call tools that send emails, change records, issue refunds, and deploy code.

The missing layer is often simple: a trusted check immediately before the side effect.

Today we’re opening Execucern Execution Firewall.

https://github.com/mubayyingcc-AI/execucern-firewall

## Post 2
Execucern is a small, model-agnostic Python guard for agent tool calls.

It gives every call one of three outcomes:

`ALLOW` · `BLOCK` · `ESCALATE`

No harness migration required.

## Post 3
The default is deny.

Unknown tools do not silently become trusted because a model discovered them, a prompt suggested them, or a new integration was added.

## Post 4
For consequential actions, approvals bind to the exact:

- actor
- tool
- normalized arguments
- expiry
- one-time nonce

Change the amount or target and the approval no longer matches.

## Post 5
The MVP also includes:

- approval replay protection
- simple call limits
- redacted audit events
- a portable Agent Plugin package
- security-focused tests
- a copy-paste example

## Post 6
It works beside LangChain, AutoGen, custom Python agents, HTTP adapters, and MCP clients.

The guard belongs between the agent’s dispatcher and the actual tool implementation.

## Post 7
Important: this is alpha infrastructure, not a magic safety claim.

It does not replace identity, MCP OAuth, network isolation, sandboxing, immutable audit storage, or prompt-injection defense.

The host must prevent unguarded bypass paths.

## Post 8
We want feedback from developers shipping agents that can:

- send email
- issue refunds
- mutate databases
- change tickets
- deploy code
- call external APIs

Which framework and tool boundary should we support first?

## Post 9
Install and try it locally:

```bash
pip install -e '.[test]'
pytest -q
```

Then wrap one tool call and tell us what breaks.

Contributions and threat-model critiques are welcome.
