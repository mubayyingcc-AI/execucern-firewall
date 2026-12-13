"""Adversarial Level B checks for the Korako authority layer.

This script is intentionally independent of the missing full repository checkout:
it loads authority.py with a minimal recording firewall stub and can run directly
with the Python standard library.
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


class LevelBGapTests(unittest.TestCase):
    def setUp(self):
        self.firewall = RecordingFirewall()
        self.epoch = A.RevocationEpoch()
        self.ledger = A.DelegationLedger()
        self.governor = A.BudgetGovernor(100, 1000, 1000, 100, max_resource_units=4)
        self.boundary = A.KorakoBoundary(self.firewall, self.epoch, self.ledger, self.governor)
        self.root = A.AuthorityEnvelope(
            holder="human-1",
            operator="agent-1",
            tools=frozenset({"pay", "read"}),
            expires_at=int(time.time()) + 300,
            epoch=self.epoch.current,
            budget_cents=1000,
            max_calls=2,
            delegation_depth=2,
            data_scope=frozenset({"orders:read", "orders:write"}),
        )
        self.ledger.register(self.root)

    def test_duplicate_registration_cannot_replace_immutable_entry(self):
        with self.assertRaisesRegex(ValueError, "ENVELOPE_ID_ALREADY_REGISTERED"):
            self.ledger.register(self.root)
        self.assertEqual(len(self.ledger.entries), 1)

    def test_delegation_records_parent_and_narrows_data_scope(self):
        child = self.ledger.delegate(
            self.root.envelope_id,
            "agent-2",
            frozenset({"read"}),
            self.root.expires_at,
            100,
            1,
            frozenset({"orders:read"}),
        )
        entry = self.ledger.entries[-1]
        self.assertEqual(entry.parent_id, self.root.envelope_id)
        self.assertEqual(entry.issuer, "human-1")
        self.assertEqual(child.data_scope, frozenset({"orders:read"}))
        with self.assertRaisesRegex(PermissionError, "DELEGATION_WOULD_BROADEN"):
            self.ledger.delegate(
                self.root.envelope_id,
                "agent-3",
                frozenset({"read"}),
                self.root.expires_at,
                100,
                1,
                frozenset({"customers:private"}),
            )

    def test_unauthorized_child_issuer_is_blocked(self):
        child = A.AuthorityEnvelope(
            "human-1", "agent-2", frozenset({"read"}), self.root.expires_at,
            self.root.epoch, 100, 1, 1, data_scope=frozenset({"orders:read"})
        )
        with self.assertRaisesRegex(PermissionError, "UNAUTHORIZED_DELEGATION_ISSUER"):
            self.ledger.register(child, issuer="agent-2", parent_id=self.root.envelope_id)

    def test_data_scope_is_checked_at_execution(self):
        with self.assertRaisesRegex(PermissionError, "AUTHORITY_ENVELOPE_INVALID"):
            self.boundary.execute(
                envelope=self.root,
                tool="read",
                arguments={},
                data_scope=frozenset({"customers:private"}),
                fn=lambda: "must-not-run",
            )
        self.assertEqual(self.firewall.invocations, [])

    def test_call_count_is_enforced_before_third_side_effect(self):
        self.assertEqual(self.boundary.execute(envelope=self.root, tool="read", arguments={}, fn=lambda: "one"), "one")
        self.assertEqual(self.boundary.execute(envelope=self.root, tool="read", arguments={}, fn=lambda: "two"), "two")
        with self.assertRaisesRegex(PermissionError, "CALL_LIMIT_EXCEEDED"):
            self.boundary.execute(envelope=self.root, tool="read", arguments={}, fn=lambda: "must-not-run")
        self.assertEqual(len(self.firewall.invocations), 2)

    def test_receipt_is_bound_to_epoch(self):
        receipt = A.ConsentReceipt.issue(
            "human-1", "agent-1", "pay", {"amount": 5}, int(time.time()) + 300,
            False, 5, epoch=self.epoch.current, data_scope=frozenset({"orders:write"})
        )
        self.epoch.revoke()
        with self.assertRaisesRegex(PermissionError, "AUTHORITY_ENVELOPE_INVALID"):
            self.boundary.execute(
                envelope=self.root, tool="pay", arguments={"amount": 5},
                data_scope=frozenset({"orders:write"}), fn=lambda amount: amount,
                consent=receipt,
            )
        self.assertEqual(self.firewall.invocations, [])

    def test_resource_budget_is_distinct_and_external(self):
        self.assertTrue(self.governor.reserve(resource_units=4))
        with self.assertRaisesRegex(PermissionError, "BUDGET_EXCEEDED"):
            self.boundary.execute(
                envelope=self.root, tool="read", arguments={}, fn=lambda: "must-not-run",
                resource_units=1,
            )
        self.assertEqual(self.firewall.invocations, [])

    def test_approved_action_reaches_adapter_once(self):
        receipt = A.ConsentReceipt.issue(
            "human-1", "agent-1", "pay", {"amount": 5}, int(time.time()) + 300,
            False, 5, epoch=self.epoch.current, data_scope=frozenset({"orders:write"})
        )
        self.assertEqual(
            self.boundary.execute(
                envelope=self.root, tool="pay", arguments={"amount": 5},
                data_scope=frozenset({"orders:write"}), fn=lambda amount: amount,
                consent=receipt,
            ),
            5,
        )
        self.assertEqual(len(self.firewall.invocations), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
