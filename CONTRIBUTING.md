# Contributing to Execucern

Thank you for helping improve Execucern. The project is an alpha, security-sensitive developer component. Contributions should make the enforcement boundary clearer, harder to bypass, easier to adopt, or more honest about its limitations.

## Before you start

Read the README and the fact-check/product plan. Open an issue before large changes so the scope and repository responsibility are clear. Small documentation fixes and focused tests can be submitted directly as pull requests.

Do not include customer data, production traces, credentials, private keys, access tokens, or sensitive incident details in issues, tests, examples, commits, or pull requests.

## Local setup

```bash
git clone https://github.com/mubayyingcc-AI/execucern-firewall.git
cd execucern-firewall
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -q
python examples/basic.py
```

The runtime package intentionally has no dependencies. Keep new dependencies minimal and explain their security and operational value in the pull request.

## Development expectations

Every behavior change should include tests appropriate to the risk. Authorization changes should cover at least the allowed path, denied path, mismatched arguments, expired approval, approval replay, malformed input, and any alternate or bypass path introduced by the change.

Keep policy evaluation separate from side effects. The tool must not run before the final decision. Preserve default-deny behavior for unknown tools. Never turn a client-supplied claim of approval into an authenticated approval without verifying it independently.

Audit changes must avoid logging secrets or unnecessary sensitive payloads. If a new field can contain user data, document its redaction and retention expectations.

Documentation must distinguish implemented behavior from planned behavior. Do not describe the project as a complete security boundary, deterministic runtime, compliance solution, or prompt-injection prevention system without narrowly scoped evidence and an updated threat model.

## Pull requests

A good pull request includes:

- a focused problem statement;
- the smallest implementation that solves it;
- tests and their command output;
- documentation updates for user-visible behavior;
- security and privacy considerations;
- compatibility or migration notes when needed; and
- an honest status statement if the change is experimental or incomplete.

Keep commits focused and avoid unrelated formatting changes. Reviewers may request an issue or design note before accepting changes to policy semantics, approval binding, audit fields, package boundaries, or plugin metadata.

## Security-sensitive changes

Changes involving authorization, approval tokens, identity, revocation, side-effect dispatch, secrets, audit records, or package loading require extra review. Explain the trust boundary, the attacker capability, the fail-closed behavior, and how the tests demonstrate that a bypass is not introduced.

Do not add a network call to the default local enforcement path without documenting failure behavior, timeout handling, privacy impact, and whether the path fails open or closed. The default for high-impact actions should remain fail closed.

## Reporting a vulnerability

Do not open a public issue for an undisclosed vulnerability. Follow [SECURITY.md](SECURITY.md) and provide a minimal reproduction without real secrets or customer data.

## License

By contributing, you agree that your contribution may be distributed under the repository's Apache-2.0 license.
