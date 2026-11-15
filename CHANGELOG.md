# Changelog

All notable changes to Execucern are documented here.

## [0.1.0] - 2026-11-15

### Added

- Initial zero-dependency Python SDK for pre-execution agent tool-call policy.
- Default-deny rules for unknown tools.
- `ALLOW`, `BLOCK`, and `ESCALATE` decisions.
- Exact-action `ApprovalToken` binding actor, tool, normalized arguments, expiry, and nonce.
- One-time approval replay protection.
- Per-tool call limits.
- Redacted audit events with argument hashes.
- Portable Agent Plugin manifest and skill instructions.
- LangChain quick-start tutorial and local security-audit simulation.
- Embedded-secret DLP overlay simulation that reports pattern-based findings separately from the core firewall.
- GitHub Actions workflows for testing, package builds, and tag-gated trusted PyPI publishing.
- Step-by-step PyPI Trusted Publishing configuration guide.
- Contribution and security policies.

### Security boundaries

This alpha release does not provide identity proof, network isolation, process sandboxing, MCP OAuth, durable cross-process revocation, immutable audit storage, tenant isolation, prompt-injection detection, deterministic live replay, or a compliance guarantee. Do not connect it directly to production payment rails, destructive infrastructure, or sensitive customer data without additional controls and independent review.
