# Security Policy

## Scope and maturity

Execucern is an alpha, local-first pre-execution policy component. It is not a complete security boundary and must not be treated as a production authorization system without additional controls and an independent review.

The current MVP does not provide identity proof, network-level complete mediation, process isolation, MCP OAuth, durable cross-process revocation, immutable audit storage, tenant isolation, prompt-injection detection, deterministic live replay, or a compliance guarantee.

## Supported versions

Only the latest `main` branch and the latest published release, once releases are created, receive security fixes. Older commits may contain known limitations and should not be used for consequential production actions.

## What to report

Please report issues that can cause or enable:

- an unauthorized tool call to execute;
- an approval to be accepted for a different actor, tool, target, or argument set;
- approval replay or nonce reuse;
- bypass of default-deny behavior;
- secret or sensitive payload disclosure through audit events;
- cross-tenant or cross-principal authorization confusion; or
- unsafe plugin/package loading.

Also report vulnerabilities in examples or documentation that encourage bypassing the execution boundary.

## What not to include

Never send production credentials, API keys, private keys, customer data, payment details, personal data, or unredacted agent traces. Use synthetic values and a minimal reproduction.

## Reporting process

Use GitHub Security Advisories for this repository when the feature is enabled. If private advisory reporting is unavailable, contact the repository owner through the private GitHub contact channel and request a security disclosure route. Do not publish the vulnerability details in an issue, discussion, pull request, social post, or commit before a fix or coordinated disclosure decision.

A useful report includes:

- affected commit or version;
- environment and Python version;
- security impact;
- minimal reproduction using synthetic data;
- expected and actual behavior; and
- any proposed mitigation.

Please allow reasonable time for triage, remediation, testing, and coordinated disclosure. We will acknowledge valid reports, keep the reporter informed when possible, and credit researchers who want attribution.

## Secure deployment expectations

Before using Execucern around real consequential actions, the integrator must:

1. authenticate the actor independently of model output;
2. place the guard immediately before the side effect;
3. prevent alternate direct tool, credential, or MCP-session paths;
4. use protected secret and signing-key storage;
5. bind approval to the exact action and enforce expiry and one-time use;
6. recheck revocation and authorization at execution time;
7. add idempotency and uncertain-outcome handling;
8. protect audit storage and define retention/deletion controls; and
9. test denied, mismatched, expired, replayed, malformed, and cross-tenant requests.

The SDK's local approval secret is suitable only for development and controlled prototypes. Production systems should use established identity, approval, key-management, and audit infrastructure.

## Security claims

The project intentionally uses precise claims: pre-execution guard, default-deny policy, exact-action approval, and redacted audit event. It does not claim to prevent every prompt injection, make agents deterministic, guarantee compliance, or prove that an external side effect occurred exactly as recorded.
