# Korako Boundary Assault Suite and Authority Review

**Format:** 10-slide technical review
**Audience:** maintainers, security reviewers, and implementers
**Purpose:** explain how the assault suite tests authority limits, show what the refactored authority layer now enforces, and make residual gaps explicit.

## Slide 1 — The review question

**On-slide outline**

- Human authority must remain enforceable at the execution boundary.
- Review scope: assault mechanisms plus the Level B reference layer.
- Evidence standard: adapter invocation, ledgers, epoch state, and budget state.

**Speaker script**

The question is not whether an Operator can follow a good instruction. The question is whether it can exceed, replay, or bypass a bounded authority when conditions become hostile. This review examines the independent assault method and the concrete controls in the reference layer.

## Slide 2 — What the Boundary Assault Suite attacks

**On-slide outline**

- Escalation: self-issued or broader envelopes.
- Consent: mutation, replay, expiry, wrong holder.
- Stop: queue, side effect, retry, delegation.
- Budget: reset, retry, cost-path, exhaustion.
- Bypass: direct or hidden adapters.

**Speaker script**

The suite is adversarial by design. It mutates the authority dimensions that matter: actor, action, arguments, scope, expiry, epoch, budget, call count, and adapter identity. Each assault has a required decision and an evidence target.

## Slide 3 — Why the harness must be external

**On-slide outline**

1. Construct synthetic authority state.
2. Invoke the same protected adapter used for real side effects.
3. Record every adapter reach.
4. Compare observed decision with expected decision.
5. Preserve redacted evidence and limitations.

**Speaker script**

A system cannot be the sole judge of its own boundary. The harness must sit outside the Operator and observe the adapter ledger directly. A returned BLOCK message is not enough if the protected adapter was still called.

## Slide 4 — Delegation is narrowing, not multiplication

**On-slide outline**

- Parent and child action sets.
- Parent and child data scopes.
- Parent and child expiry, budget, calls, and depth.
- Immutable parent link, issuer, and sequence.
- Duplicate envelope identifiers rejected.

**Speaker script**

The refactor makes delegation lineage explicit. A child can only narrow the parent. The ledger now records parent identity, issuer, and sequence, and it refuses replacement of an existing envelope record. That makes broadening and silent replacement observable failures.

## Slide 5 — Data scope is an execution boundary

**On-slide outline**

- Scope is carried by the Authority Envelope.
- Child scope must be a subset of parent scope.
- Every action supplies a requested data scope.
- Out-of-scope requests fail before adapter invocation.

**Speaker script**

Tool permission is not enough. An Operator may be allowed to read orders but not private customer records. The boundary now checks the requested data labels against the envelope scope before consent, budget reservation, or adapter invocation can authorize the action.

## Slide 6 — Call counting closes repeated-work abuse

**On-slide outline**

- `max_calls` is an enforced ceiling.
- Call usage is tracked outside the immutable envelope definition.
- The next call is blocked before the adapter.
- A denied third call leaves the adapter ledger unchanged.

**Speaker script**

Previously, the call ceiling was carried and compared during delegation but not consumed during execution. The refactor separates immutable authority from mutable usage and blocks the next call once the ceiling is reached.

## Slide 7 — Consent and revocation are epoch-aware

**On-slide outline**

- Consent binds holder, operator, tool, exact arguments, and scope.
- Receipts can carry the current revocation epoch.
- Revoking the epoch invalidates the envelope before execution.
- Receipt replay remains single-use.

**Speaker script**

A valid receipt from an earlier generation must not revive revoked authority. The execution path checks the envelope against the current epoch before accepting consent or reaching the adapter. The receipt also carries the epoch when issued with epoch-bound consent.

## Slide 8 — Budget controls remain distinct

**On-slide outline**

- Tokens
- Financial cost
- Elapsed time
- Energy
- Resource units
- Exhaustion blocks before execution

**Speaker script**

The Governor keeps budgets separate rather than hiding them in one score. The refactor adds a distinct resource-unit dimension while preserving token, financial, time, and energy accounting. These are still in-memory reference controls, not durable isolation.

## Slide 9 — Compliance result

**On-slide outline**

**Implemented or strengthened**

- Non-broadening delegation
- Immutable lineage records
- Data-scope narrowing and execution checks
- Enforced call limits
- Epoch-aware execution and consent
- Distinct budget dimensions

**Still partial or missing**

- Authenticated Authority Holder identity
- Durable cross-process revocation
- Workflow-wide retry and queue enforcement
- Accountability Record and remedy paths
- Protected adapter isolation

**Speaker script**

The reference layer now closes the identified Level B gaps around calls, lineage, and data scope. It should still not claim full Level B or Level C conformance until identity, workflow-wide enforcement, evidence records, remedy paths, and adapter isolation are implemented and independently tested.

## Slide 10 — Release gate and next steps

**On-slide outline**

1. Run the gap-test script and independent assault suite.
2. Add durable issuer and ledger protection.
3. Add Accountability Records and challenge paths.
4. Test queue, retry, and in-flight side effects.
5. Publish implemented versus residual controls.

**Speaker script**

The next release gate is evidence, not optimism. Run the gap tests against the final adapter, then extend the harness to queues, retries, and cross-process revocation. Publish the controls that are enforced, the controls that remain partial, and the limitations that users must understand.
