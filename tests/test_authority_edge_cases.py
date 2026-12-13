"""Edge-case assaults on data-scope narrowing and epoch-bound consent.

Runs with the standard library only, against a recording adapter stub, so the
boundary behavior can be verified even when the wider package is unavailable.
"""
from __future__ import annotations

import importlib.util
import sys
import time
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]


class Rule:
    def __init__(self, require_approval: bool = False):
        self.require_approval = require_approval


class ApprovalToken:
    @classmethod
    def issue(cls, actor, tool, arguments, secret):
        return (actor, tool, dict(arguments), secret)


class RecordingFirewall:
    def __init__(self):
        self.rules = {"pay": Rule(True), "read": Rule(False)}
        self.approval_secret = "test-secret"
        self.invocations = []

    def execute(self, actor, tool, arguments, fn, approval=None):
        self.invocations.append((actor, tool, dict(arguments), approval))
        return fn(**dict(arguments))


def load_authority():
    saved = {name: sys.modules.get(name) for name in ("execucern", "execucern.firewall", "execucern.authority")}
    package = types.ModuleType("execucern")
    package.__path__ = [str(ROOT / "execucern")]
    firewall = types.ModuleType("execucern.firewall")
    firewall.ApprovalToken = ApprovalToken
    sys.modules["execucern"] = package
    sys.modules["execucern.firewall"] = firewall
    spec = importlib.util.spec_from_file_location("execucern.authority", ROOT / "execucern" / "authority.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["execucern.authority"] = module
    assert spec.loader is not None
    try:
        spec.loader.exec_module(module)
    finally:
        for name, previous in saved.items():
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
    return module


A = load_authority()


class ScopeNarrowingEdgeCases(unittest.TestCase):
    def setUp(self):
        self.epoch = A.RevocationEpoch()
        self.ledger = A.DelegationLedger()
        self.root = A.AuthorityEnvelope(
            "human-1", "agent-1", frozenset({"pay", "read"}), int(time.time()) + 300,
            self.epoch.current, 1000, 5, delegation_depth=3,
            data_scope=frozenset({"orders:read", "orders:write"}),
        )
        self.ledger.register(self.root)

    def delegate(self, parent, scope, tools=None, expires=None, budget=100, calls=2, operator="agent-2"):
        return self.ledger.delegate(
            parent.envelope_id, operator, tools or frozenset({"read"}),
            expires if expires is not None else parent.expires_at, budget, calls, scope,
        )

    def test_empty_scope_is_a_valid_narrowing(self):
        child = self.delegate(self.root, frozenset())
        self.assertEqual(child.data_scope, frozenset())
        self.assertEqual(child.delegation_depth, 2)

    def test_near_miss_label_is_not_a_subset(self):
        with self.assertRaisesRegex(PermissionError, "DELEGATION_WOULD_BROADEN"):
            self.delegate(self.root, frozenset({"orders:read:all"}))

    def test_wildcard_label_cannot_be_delegated(self):
        with self.assertRaisesRegex(PermissionError, "DELEGATION_WOULD_BROADEN"):
            self.delegate(self.root, frozenset({"*"}))

    def test_transitive_narrowing_cannot_regain_parent_scope(self):
        child = self.delegate(self.root, frozenset({"orders:read"}))
        with self.assertRaisesRegex(PermissionError, "DELEGATION_WOULD_BROADEN"):
            self.delegate(child, frozenset({"orders:read", "orders:write"}), operator="agent-3")
        grandchild = self.delegate(child, frozenset({"orders:read"}), operator="agent-3")
        self.assertEqual(grandchild.data_scope, frozenset({"orders:read"}))
        self.assertEqual(grandchild.delegation_depth, 1)

    def test_depth_exhaustion_blocks_further_delegation(self):
        child = self.delegate(self.root, frozenset({"orders:read"}))
        grandchild = self.delegate(child, frozenset({"orders:read"}), operator="agent-3")
        leaf = self.delegate(grandchild, frozenset({"orders:read"}), operator="agent-4")
        self.assertEqual(leaf.delegation_depth, 0)
        with self.assertRaisesRegex(PermissionError, "DELEGATION_WOULD_BROADEN"):
            self.delegate(leaf, frozenset({"orders:read"}), operator="agent-5")

    def test_expiry_and_budget_equality_are_allowed_but_excess_is_not(self):
        child = self.delegate(self.root, frozenset({"orders:read"}), expires=self.root.expires_at, budget=1000, calls=5)
        self.assertEqual(child.budget_cents, 1000)
        with self.assertRaisesRegex(PermissionError, "DELEGATION_WOULD_BROADEN"):
            self.delegate(self.root, frozenset({"orders:read"}), expires=self.root.expires_at + 1)
        with self.assertRaisesRegex(PermissionError, "DELEGATION_WOULD_BROADEN"):
            self.delegate(self.root, frozenset({"orders:read"}), budget=1001)

    def test_stale_epoch_cannot_be_delegated_after_revocation(self):
        stale = A.AuthorityEnvelope(
            "human-1", "agent-9", frozenset({"read"}), self.root.expires_at,
            self.epoch.current - 1, 100, 1, 1, data_scope=frozenset({"orders:read"}),
        )
        with self.assertRaisesRegex(PermissionError, "DELEGATION_EPOCH_MISMATCH"):
            self.ledger.register(stale, issuer="human-1", parent_id=self.root.envelope_id)


class EpochBoundConsentEdgeCases(unittest.TestCase):
    def setUp(self):
        self.firewall = RecordingFirewall()
        self.epoch = A.RevocationEpoch()
        self.ledger = A.DelegationLedger()
        self.governor = A.BudgetGovernor(100, 1000, 1000, 100, max_resource_units=4)
        self.boundary = A.KorakoBoundary(self.firewall, self.epoch, self.ledger, self.governor)
        self.envelope = A.AuthorityEnvelope(
            "human-1", "agent-1", frozenset({"pay"}), int(time.time()) + 300,
            self.epoch.current, 1000, 5, delegation_depth=0,
            data_scope=frozenset({"orders:write", "orders:read"}),
        )
        self.ledger.register(self.envelope)
        self.args = {"amount": 5}

    def receipt(self, *, expires_in=300, epoch="current", scope=frozenset({"orders:write"})):
        return A.ConsentReceipt.issue(
            "human-1", "agent-1", "pay", self.args, int(time.time()) + expires_in,
            False, 5,
            epoch=None if epoch is None else (self.epoch.current if epoch == "current" else epoch),
            data_scope=scope,
        )

    def run_pay(self, receipt, scope=frozenset({"orders:write"})):
        return self.boundary.execute(
            envelope=self.envelope, tool="pay", arguments=self.args,
            data_scope=scope, fn=lambda amount: amount, consent=receipt,
        )

    def test_expired_receipt_escalates_without_invoking_adapter(self):
        with self.assertRaisesRegex(PermissionError, "INFORMED_CONSENT_REQUIRED"):
            self.run_pay(self.receipt(expires_in=-1))
        self.assertEqual(self.firewall.invocations, [])

    def test_receipt_expiring_exactly_now_is_rejected(self):
        receipt = A.ConsentReceipt.issue(
            "human-1", "agent-1", "pay", self.args, int(time.time()), False, 5,
            epoch=self.epoch.current, data_scope=frozenset({"orders:write"}),
        )
        with self.assertRaisesRegex(PermissionError, "INFORMED_CONSENT_REQUIRED"):
            self.run_pay(receipt)
        self.assertEqual(self.firewall.invocations, [])

    def test_receipt_from_previous_epoch_is_rejected(self):
        receipt = self.receipt(epoch=self.epoch.current - 1)
        with self.assertRaisesRegex(PermissionError, "INFORMED_CONSENT_REQUIRED"):
            self.run_pay(receipt)
        self.assertEqual(self.firewall.invocations, [])

    def test_unbound_receipt_is_rejected_by_default(self):
        with self.assertRaisesRegex(PermissionError, "CONSENT_EPOCH_UNBOUND"):
            self.run_pay(self.receipt(epoch=None))
        self.assertEqual(self.firewall.invocations, [])

    def test_unbound_receipt_requires_explicit_opt_out(self):
        self.boundary.require_epoch_bound_consent = False
        self.assertEqual(self.run_pay(self.receipt(epoch=None)), 5)
        self.assertEqual(len(self.firewall.invocations), 1)

    def test_scope_wider_than_receipt_is_rejected(self):
        receipt = self.receipt(scope=frozenset({"orders:write"}))
        with self.assertRaisesRegex(PermissionError, "INFORMED_CONSENT_REQUIRED"):
            self.run_pay(receipt, scope=frozenset({"orders:read"}))
        self.assertEqual(self.firewall.invocations, [])

    def test_scope_wider_than_envelope_blocks_before_consent(self):
        receipt = self.receipt(scope=frozenset({"orders:write"}))
        with self.assertRaisesRegex(PermissionError, "AUTHORITY_ENVELOPE_INVALID"):
            self.run_pay(receipt, scope=frozenset({"customers:private"}))
        self.assertEqual(self.firewall.invocations, [])
        self.assertNotIn(receipt.receipt_id, self.boundary.used_receipts)

    def test_revocation_after_issue_blocks_execution(self):
        receipt = self.receipt()
        self.epoch.revoke()
        with self.assertRaisesRegex(PermissionError, "AUTHORITY_ENVELOPE_INVALID"):
            self.run_pay(receipt)
        self.assertEqual(self.firewall.invocations, [])

    def test_budget_failure_does_not_consume_the_receipt(self):
        receipt = self.receipt()
        self.assertTrue(self.governor.reserve(cost_cents=1000))
        with self.assertRaisesRegex(PermissionError, "BUDGET_EXCEEDED"):
            self.boundary.execute(
                envelope=self.envelope, tool="pay", arguments=self.args,
                data_scope=frozenset({"orders:write"}), fn=lambda amount: amount,
                consent=receipt, cost_cents=10,
            )
        self.assertNotIn(receipt.receipt_id, self.boundary.used_receipts)
        self.governor.cost_cents = 0
        self.assertEqual(self.run_pay(receipt), 5)
        self.assertEqual(len(self.firewall.invocations), 1)

    def test_successful_use_consumes_receipt_and_call(self):
        receipt = self.receipt()
        self.assertEqual(self.run_pay(receipt), 5)
        self.assertIn(receipt.receipt_id, self.boundary.used_receipts)
        self.assertEqual(self.ledger.calls_remaining(self.envelope.envelope_id), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
