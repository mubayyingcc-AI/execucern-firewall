# Korako Yolawani architecture map

Korako names the authority boundary in its own terms. The implementation modules remain small and composable so the boundary can sit beside any agent runtime.

| Korako term | Reference implementation responsibility | Required invariant |
|---|---|---|
| Authority Envelope | Bounded actor/tool/data/expiry capability | A child can only narrow a parent |
| Consent Receipt | Exact, one-time approval for a material action | Approval never becomes unlimited consent |
| Delegation Ledger | Parent/child authority lineage | Delegation cannot create authority |
| Revocation Epoch | Shared generation checked before each side effect | Stop invalidates descendants |
| Budget Governor | External call, token, money, time, and energy accounting | The Operator cannot raise its own limits |
| Boundary Decision | Final `ALLOW`, `BLOCK`, or `ESCALATE` check | No protected adapter bypass |
| Accountability Record | Redacted evidence and challenge correlation | A responsible holder is identifiable |
| Boundary Assault Suite | Independent adversarial verification | Passing requires adapter and ledger evidence |

## Integration order

1. Route every protected action through the final boundary adapter.
2. Attach an Authority Envelope to the action context.
3. Check the current Revocation Epoch.
4. Check the external Budget Governor.
5. Require a Consent Receipt for actions marked consequential.
6. Evaluate exact actor, action name, normalized arguments, and scope.
7. Emit the Accountability Record.
8. Invoke the adapter only after `ALLOW`.
9. Re-check the epoch and budget before every retry, delegation, and next side effect.

The existing local policy guard already supplies a useful first boundary. This map makes the surrounding authority, stop, budget, remedy, and independent-test responsibilities explicit rather than leaving them inside prompts or model behavior.
