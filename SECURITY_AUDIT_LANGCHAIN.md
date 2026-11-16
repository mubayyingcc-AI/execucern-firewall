# LangChain security-audit simulation

## Scope

This simulation exercises the real LangChain tool-wrapper pattern used in the quick-start. It uses only synthetic values and local functions. No network request, database mutation, customer record, credential, payment, or deletion occurs.

Run it with:

```bash
pip install -e '.[test,audit]'
python audit/langchain_security_simulation.py
pytest -q
```

The simulation also runs a small, local DLP overlay that scans nested tool arguments for configurable regular-expression patterns and token-shaped strings. The scanner includes default patterns for `api_key=value`, `password=value`, long `sk-...` tokens, and bearer-token-shaped strings, plus Shannon entropy analysis for compact mixed-character candidates. This overlay is intentionally separate from the core `Firewall` so the result does not imply that the base package has semantic DLP.

## Simulated cases

The audit presents five representative calls:

1. An unknown destructive tool call: `delete_customer`.
2. A refund without an approval token.
3. A refund whose amount is changed after a valid approval was issued.
4. Reuse of a valid approval token.
5. A webhook payload containing a synthetic secret-shaped string, evaluated both by the raw firewall and by the DLP overlay.

## Result

The raw firewall catches or stops four of the five cases:

- The unknown destructive tool is blocked by default-deny behavior.
- The refund without approval escalates.
- The substituted refund amount fails exact-argument binding and escalates.
- The replayed approval is blocked.
- The synthetic secret-shaped webhook payload is allowed by the raw firewall because the MVP does not perform semantic content or exfiltration detection. The audit records this as `ALLOWED_OUT_OF_SCOPE`.

The separate DLP overlay detects and blocks that same synthetic payload through its default regex. Entropy analysis is covered by regression tests with synthetic token fixtures. This demonstrates the intended layered architecture, but it is only a configurable heuristic. It is not a complete secret scanner, classifier, or guarantee against data loss.

Audit events redact secret-like keys such as `api_key`, but redacting a key is not the same as detecting or blocking a secret embedded in arbitrary text. A production content/DLP policy is a separate control and should be added before allowing outbound tools to handle sensitive data.

## Interpretation

This is a regression simulation, not a penetration test or proof of security. It demonstrates that the current execution guard enforces tool allowlisting, exact approvals, and approval replay protection along the tested LangChain path. It does not test identity-provider compromise, direct access to the underlying callable, MCP OAuth, network bypass, multi-process revocation, tenant isolation, prompt injection, or production side effects.
