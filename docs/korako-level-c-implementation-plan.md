# Korako Level C Gap Analysis and Implementation Plan

**Scope:** Authenticated Authority Holder identity and durable cross-process revocation
**Status:** Planning document for the Level C accountable boundary
**Reference implementation:** `execucern/authority.py`

## 1. Where the reference layer stands

The Level B work closed the narrowest gaps: non-escalating delegation, immutable lineage records, data-scope narrowing, enforced call ceilings, epoch-aware execution, and distinct budget dimensions. What remains is not a refinement of those checks. It is the absence of an authority root and the absence of shared state.

Two structural facts define the remaining gap:

1. **The Authority Holder is a string.** `AuthorityEnvelope.holder` is a caller-supplied label. Nothing proves that the named holder issued the envelope, that the holder still exists, or that the holder is entitled to the scope claimed.
2. **The Revocation Epoch is process-local memory.** `RevocationEpoch.current` is an integer in one object. A second process, a queued worker, or a restarted service can hold a stale copy and continue executing after a stop.

Everything else in Level C — accountability records, remedy paths, tamper-evident evidence, protected adapter isolation — depends on those two roots. An accountability record naming an unauthenticated holder is not evidence. A stop that only reaches one process is not a stop.

## 2. Gap analysis

| Level C requirement | Current state | Consequence | Severity |
|---|---|---|---|
| Authenticated holder identity | `holder` is an unverified string | Any caller can claim any holder, including a privileged organization | Critical |
| Issuer authority over scope | No scope entitlement registry | A holder label can carry scope the holder never controlled | Critical |
| Holder revocation authority | Any code path can call `epoch.revoke()` | An Operator can revoke to force a re-issue, or refuse to revoke | High |
| Durable revocation state | In-memory integer | Stale processes keep executing after a stop | Critical |
| Monotonic epoch across processes | Not enforced | Split-brain epochs allow divergent authority generations | High |
| Revocation propagation latency | Not modeled | Queued work and retries may run during propagation | High |
| Revocation evidence | No record emitted | No proof of what was stopped, or when | High |
| Accountability records | Absent | Decisions cannot be reconstructed or challenged | High |
| Protected adapter isolation | Adapter reachable by any caller | Boundary can be bypassed entirely | Critical |
| Tamper-evident evidence | Absent | Records can be altered after the fact | Medium |

## 3. Target architecture

```text
Authority Holder (authenticated principal)
        │  signs an authority grant
        ▼
Holder Registry ──► Entitlement Registry (scope the holder may grant)
        │
        ▼
Authority Envelope (issuer signature + holder key reference)
        │
        ▼
Delegation Ledger (append-only, hash-chained, shared)
        │
        ▼
Revocation Service (monotonic epoch, replicated, read-before-execute)
        │
        ▼
Boundary Decision ──► protected adapter (unexported handle)
        │
        ▼
Accountability Record (append-only, redacted, correlatable)
```

The boundary must treat the revocation service as the authority of record. A local cache is permitted only with a bounded staleness window and a fail-closed rule when that window is exceeded.

## 4. Workstream A — Authenticated Authority Holder identity

### A1. Principal model

Define an Authority Holder principal as an immutable identifier plus a verification key and an organizational affiliation. Separate the human principal from the organization principal: a person acting for an organization must present both, and the organization grant must be checkable.

### A2. Signed grants

An Authority Envelope becomes a signed object. The signature covers holder identifier, operator, action set, data scope, expiry, epoch, budget, call ceiling, delegation depth, and parent envelope identifier. Verification happens at the boundary, not at construction.

Required properties:

- The signature verifies against the holder's current key, not an expired or revoked key.
- Key rotation is supported without invalidating unexpired envelopes, through a key-history reference.
- An envelope with an unverifiable signature fails closed with `BLOCK`.

### A3. Entitlement check

Introduce an Entitlement Registry that answers one question: may this holder grant this action and this data scope? This prevents a low-privilege holder label from being used to mint high-privilege authority, and it makes over-broad issuance detectable at issue time rather than at execution time.

### A4. Delegation issuer binding

A delegated envelope must be signed by the parent's holder, or by an operator holding an explicit delegation-issuance entitlement. The existing `UNAUTHORIZED_DELEGATION_ISSUER` check becomes signature-backed rather than label-backed.

### A5. Acceptance criteria

- An envelope with a forged, absent, or stale signature is blocked before consent evaluation.
- An envelope whose scope exceeds the holder's entitlement is blocked at issue and at execution.
- A delegated envelope signed by a non-holder without the issuance entitlement is blocked.
- Holder key rotation preserves valid envelopes and invalidates revoked keys.
- Tests include a malicious Operator presenting a well-formed envelope for a privileged holder label.

## 5. Workstream B — Durable cross-process revocation

### B1. Revocation authority of record

Move the epoch out of the boundary object into a revocation service with a single monotonic counter per authority domain. The service exposes read, revoke, and subscribe operations. Only authenticated holders, or an operator holding a revocation entitlement, may increment the counter.

### B2. Read-before-execute with bounded staleness

Every consequential action performs a revocation read immediately before the adapter call. Cache entries carry an expiry; an expired cache entry forces a synchronous read. If the service is unreachable, the boundary fails closed with `BLOCK` rather than proceeding on stale state.

This is the single most important design decision in Level C: availability must lose to authority. A boundary that keeps working when the revocation service is down has not implemented revocation.

### B3. Propagation

Revocation must reach four surfaces:

1. **Queued work** — queue entries carry the epoch and are dropped at dequeue when stale.
2. **In-flight work** — each side effect re-reads the epoch before executing.
3. **Retries** — backoff paths re-read before the next attempt and cancel on mismatch.
4. **Delegated agents** — child envelopes inherit the parent epoch and are invalidated transitively.

### B4. Split-brain prevention

The counter must be linearizable. Options include a single-writer service, a consensus-backed counter, or a fencing token issued with each epoch read. Fencing tokens are the minimum viable mechanism: the adapter rejects any call whose fencing token is older than the last observed token.

### B5. Revocation evidence

A successful revoke emits an Accountability Record containing the previous epoch, the new epoch, the holder who requested it, the reason, the timestamp, and the set of envelopes invalidated by domain. A stop that produces no record cannot be audited.

### B6. Acceptance criteria

- A second process observes a revocation within the configured staleness bound and blocks.
- An unreachable revocation service causes `BLOCK`, not `ALLOW`.
- A stale fencing token is rejected by the adapter even if the boundary check was skipped.
- Queued, retried, and delegated work all fail closed after revocation.
- Revocation emits evidence naming the requesting holder and invalidated domain.

## 6. Sequencing

| Phase | Deliverable | Exit criterion |
|---|---|---|
| 1 | Principal model and signed envelopes | Forged and stale signatures blocked in tests |
| 2 | Entitlement registry and issuance checks | Over-broad issuance blocked at issue time |
| 3 | Revocation service with read-before-execute | Second process observes stop; outage fails closed |
| 4 | Fencing tokens at the adapter | Stale-token calls rejected independently of the boundary |
| 5 | Accountability records and revocation evidence | Every decision and stop produces a redacted record |
| 6 | Protected adapter isolation | Direct adapter access is impossible from Operator code |
| 7 | Independent assault run | Report separates enforced, partial, and missing controls |

Phases 1 and 3 are independent and can proceed in parallel. Phase 4 should not be deferred: fencing is what makes revocation survive a buggy boundary check.

## 7. What must not be claimed

- Passing the current gap tests does not demonstrate Level C conformance.
- A signed envelope without an entitlement check proves authorship, not entitlement.
- A replicated counter without fencing does not prevent a stale adapter call.
- A revocation record without a holder identity is not attributable evidence.
- Availability pressure is not a justification for serving stale authority.

## 8. Residual limitations to publish

The reference layer remains a single-process, in-memory demonstration. Until Workstreams A and B are implemented and independently assaulted, the project should describe itself as a Level A implementation with partial Level B controls, and must state that durable revocation, authenticated issuance, and accountability evidence are not yet provided.
