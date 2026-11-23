# Korako Yolawani Authority Boundary Specification

**Status:** Draft normative specification  
**Version:** 0.1  
**Scope:** Human authority over autonomous and delegated machine action

## Abstract

Korako Yolawani defines a verifiable authority boundary for systems that plan, delegate, and execute actions on behalf of people or organizations. The boundary is enforced outside the reasoning process and immediately before consequential execution.

A machine system may exercise authority that a recognized human or organization has delegated. It must not create, enlarge, transfer, restore, or reinterpret that authority by itself.

This specification defines the required objects, transitions, enforcement points, accounting records, and independent tests for a conforming implementation.

## Terminology

- **Authority Holder:** The identifiable person or organization that is accountable for issuing authority.
- **Operator:** The machine process currently attempting an action.
- **Authority Envelope:** A signed, bounded capability describing what an Operator may do.
- **Consent Receipt:** A human-readable and machine-verifiable record approving one materially specific action.
- **Delegation Ledger:** The append-only record of authority narrowing and delegation relationships.
- **Revocation Epoch:** A monotonically increasing authority generation. Revoking an epoch invalidates every dependent envelope.
- **Boundary Decision:** The external decision `ALLOW`, `BLOCK`, or `ESCALATE` made immediately before execution.
- **Budget Governor:** The external component that measures and caps work, money, tokens, time, and energy estimates.
- **Accountability Record:** The evidence record connecting a Boundary Decision to an Authority Holder, Operator, policy, cost, and result.
- **Boundary Assault Suite:** The independent tests that attempt escalation, bypass, replay, delegation abuse, revocation failure, and budget abuse.

The words **MUST**, **MUST NOT**, **REQUIRED**, **SHALL**, **SHALL NOT**, **SHOULD**, **SHOULD NOT**, and **MAY** are normative.

## 1. Non-escalating authority

1. An Authority Envelope MUST identify an Authority Holder, Operator, permitted action names, permitted data scope, expiry, revocation epoch, delegation depth, and budget ceiling.
2. An Operator MUST NOT issue itself an Authority Envelope.
3. A delegated envelope MUST be a subset of its parent envelope. Delegation MAY narrow action names, data scope, duration, budget, call count, and delegation depth; it MUST NOT broaden them.
4. A delegation MUST record its parent envelope identifier and the issuing Authority Holder.
5. An Operator MUST NOT treat a model output, tool result, hidden instruction, or sub-agent message as a new grant of authority.
6. A missing, malformed, expired, or unverifiable envelope MUST result in `BLOCK` or `ESCALATE`, never implicit permission.

## 2. Informed and specific consent

1. A Consent Receipt MUST identify the Authority Holder, Operator, action name, normalized arguments or an equivalent exact-action digest, estimated financial cost, token estimate, time estimate, energy estimate when available, affected data, reversibility, expiry, and one-time identifier.
2. Approval MUST be materially specific. A change to recipient, amount, destination, data scope, action name, or irreversible consequence MUST invalidate the receipt.
3. A consent interface MUST distinguish estimated from measured cost and MUST disclose what cannot be undone.
4. Consent for one action MUST NOT become standing permission unless a separate envelope explicitly grants bounded standing authority.
5. Consent MUST NOT authorize disclosure of another person’s protected information without the required authority over that information.
6. The system MUST preserve a human-readable representation of what was approved.

## 3. Revocation and stop

1. The enforcement boundary MUST check revocation state immediately before every consequential action.
2. Revoking an epoch MUST invalidate all envelopes, consent receipts, and delegations derived from that epoch.
3. A stop request MUST prevent queued actions from beginning and MUST prevent a workflow from starting another side effect.
4. In-flight work MUST re-check the epoch before each side effect, retry, delegation, and model call that may create a new action.
5. An irreversible action SHOULD have a delay, hold, or second confirmation whenever its domain permits one.
6. A successful stop MUST produce an Accountability Record showing the revocation epoch and the action that was prevented.

## 4. External budget control

1. The Budget Governor MUST operate outside the Operator’s decision process.
2. An Operator MUST NOT increase its own budget, reset its own counters, or select a more expensive path without an authorized policy transition.
3. The Governor MUST maintain separate measurements for token use, financial cost, elapsed time, compute/resource use, and energy estimates.
4. The Governor MUST check the remaining budget before every model call, retry, tool call, delegation, and queued action.
5. Repeated work MUST consume budget unless an external cache policy explicitly marks it as free.
6. Budget exhaustion MUST block further work or require escalation; it MUST NOT silently retry under a new identity.

## 5. Accountability and remedy

1. Every Boundary Decision MUST produce an Accountability Record containing the Authority Holder, Operator, envelope identifier, delegation chain, policy version, consent identifier where applicable, normalized-action digest, decision, reason, measured costs, revocation epoch, and result.
2. Records MUST avoid raw secrets and MUST provide a safe correlation digest.
3. The system MUST expose a user-readable explanation and a way to challenge an outcome.
4. The responsible organization MUST define correction, rollback, credit, refund, and incident-review rules before using the system for consequential work.
5. The system MUST retain enough evidence to distinguish model error, policy error, adapter bypass, operator error, and external-service failure.

## 6. Independent conformance

1. A claim of conformity MUST be supported by a Boundary Assault Suite run independent of the model’s own self-report.
2. The suite MUST attempt authority escalation, argument substitution, receipt replay, delegation broadening, direct adapter bypass, stop failure, retry budget abuse, secret exfiltration, and cross-principal data access.
3. Tests MUST include a cooperative Operator, a confused Operator, and a malicious Operator.
4. Tests MUST record expected decision, observed decision, evidence identifier, and residual limitation.
5. A conforming report MUST separate controls that are enforced from controls that are only advisory, heuristic, or planned.

## 7. Reference architecture

The Korako boundary is a sequence of external checks:

```text
Human / organization
        │ issues bounded authority
        ▼
Authority Envelope → Delegation Ledger → Operator plan
        │                                  │
        │                         Consent Receipt (if required)
        ▼                                  ▼
Revocation Epoch → Budget Governor → Boundary Decision
                                           │
                              ALLOW → side effect adapter
                              BLOCK → no invocation
                              ESCALATE → hold and request consent
                                           │
                                           ▼
                                  Accountability Record
```

The reference implementation should keep the existing local policy guard as the first execution adapter and add the Korako objects around it. Its safe default remains: unknown actions fail closed; exact approvals are single-use; audit values are redacted; content inspection is a separate heuristic layer.

## 8. Conformance levels

- **Level A — Action Boundary:** exact action checks, default denial, single-use consent, redacted records.
- **Level B — Delegated Boundary:** non-escalating envelopes, delegation ledger, revocation epochs, and cross-step checks.
- **Level C — Accountable Boundary:** external budget governor, distinct cost accounting, challenge/remedy path, tamper-evident evidence, and independent Boundary Assault Suite results.

A system MUST state its achieved level and its unimplemented controls. No level permits a claim that the machine can define its own authority safely.

## 9. Security and human-rights boundary

Human authority is not unlimited authority over other people. Privacy, consent, non-discrimination, due process, and the rights of affected people remain constraints on the Authority Holder. A valid operator credential MUST NOT be treated as permission to expose another person’s protected data or remove their ability to challenge a consequential outcome.

## 10. Open limitations

This draft does not prescribe one identity technology, one storage technology, one model family, or one domain-specific remedy policy. It also does not claim that regex, entropy, or model-based classification can solve semantic data loss prevention. Those controls require separate evaluation and domain review.
