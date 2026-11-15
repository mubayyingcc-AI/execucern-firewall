# Execucern v0.1.0

Execucern v0.1.0 is the first public alpha of a small, model-agnostic pre-execution guard for AI-agent tool calls.

## Highlights

- Default-deny policy for unknown tools.
- `ALLOW`, `BLOCK`, and `ESCALATE` decisions.
- Exact-action approval tokens bound to actor, tool, arguments, expiry, and one-time nonce.
- Approval replay protection and simple call limits.
- Redacted audit events with argument hashes.
- Portable Agent Plugin package metadata.
- LangChain quick-start tutorial and deterministic local malicious-call simulation with an embedded-secret DLP overlay.
- GitHub Actions for tests, builds, and tag-gated trusted PyPI publishing.
- PyPI Trusted Publishing setup guide for this repository.

## Install

```bash
pip install execucern==0.1.0
```

Or install from source:

```bash
git clone https://github.com/mubayyingcc-AI/execucern-firewall.git
cd execucern-firewall
pip install -e '.[test]'
```

## Validation

The repository test suite passes five core security tests plus the LangChain audit regression test. The audit simulation blocks or escalates unknown/destructive tools, missing approvals, argument substitution, and approval replay. It also records that semantic secret-exfiltration detection is outside this release's scope.

## Important limitations

This is an alpha local component, not a complete production security boundary. It does not replace identity, MCP authorization, network isolation, sandboxing, durable revocation, immutable audit storage, or a content/DLP policy. The host must prevent direct unguarded access to the protected tool.

See [SECURITY.md](SECURITY.md) before using the package around consequential actions.
