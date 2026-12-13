import time

from execucern import AuthorityEnvelope, BudgetGovernor, ConsentReceipt, DelegationLedger, Firewall, KorakoBoundary, RevocationEpoch, Rule


def make_boundary():
    firewall = Firewall({"refund": Rule(allow=True, require_approval=True), "read": Rule(allow=True)}, "test-secret")
    epoch = RevocationEpoch()
    ledger = DelegationLedger()
    governor = BudgetGovernor(max_tokens=100, max_cost_cents=1000, max_time_ms=1000, max_energy_mwh=100)
    boundary = KorakoBoundary(firewall, epoch, ledger, governor)
    root = AuthorityEnvelope("human-1", "agent-1", frozenset({"refund", "read"}), int(time.time()) + 300, epoch.current, 1000, 10, delegation_depth=2)
    ledger.register(root)
    return boundary, root, epoch, ledger


def test_delegation_cannot_broaden_tools_or_budget():
    _, root, _, ledger = make_boundary()
    try:
        ledger.delegate(root.envelope_id, "agent-2", frozenset({"refund", "delete"}), root.expires_at, 1000, 10)
    except PermissionError as exc:
        assert "DELEGATION" in str(exc)
    else:
        raise AssertionError("broader delegation must fail")


def test_revocation_stops_descendant_execution():
    boundary, root, epoch, _ = make_boundary()
    epoch.revoke()
    try:
        boundary.execute(envelope=root, tool="read", arguments={}, fn=lambda: "side effect")
    except PermissionError as exc:
        assert "AUTHORITY" in str(exc)
    else:
        raise AssertionError("revoked authority must fail")


def test_consent_is_exact_and_single_use():
    boundary, root, epoch, _ = make_boundary()
    args = {"order_id": "o-1", "amount": 20}
    consent = ConsentReceipt.issue("human-1", "agent-1", "refund", args, int(time.time()) + 300, False, 20, epoch=epoch.current)
    assert boundary.execute(envelope=root, tool="refund", arguments=args, fn=lambda **_: "ok", consent=consent, cost_cents=20) == "ok"
    try:
        boundary.execute(envelope=root, tool="refund", arguments=args, fn=lambda **_: "replay", consent=consent)
    except PermissionError as exc:
        assert "CONSENT" in str(exc)
    else:
        raise AssertionError("consent replay must fail")


def test_budget_is_external_and_distinct():
    boundary, root, _, _ = make_boundary()
    assert boundary.governor.reserve(cost_cents=1000)
    try:
        boundary.execute(envelope=root, tool="read", arguments={}, fn=lambda: "side effect", tokens=1, cost_cents=1)
    except PermissionError as exc:
        assert "BUDGET" in str(exc)
    else:
        raise AssertionError("budget exhaustion must block")
