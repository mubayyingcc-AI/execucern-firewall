"""Korako Yolawani authority-boundary reference primitives.

These primitives are intentionally small and local. A production deployment
should replace in-memory state with independently protected identity, ledger,
and accounting services.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import secrets
from typing import Any, Mapping

from .firewall import ApprovalToken


def _now() -> int:
    return int(datetime.now(timezone.utc).timestamp())


def _digest(value: Any) -> str:
    body = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


@dataclass(frozen=True)
class AuthorityEnvelope:
    holder: str
    operator: str
    tools: frozenset[str]
    expires_at: int
    epoch: int
    budget_cents: int
    max_calls: int
    delegation_depth: int = 0
    envelope_id: str = field(default_factory=lambda: secrets.token_urlsafe(12))

    def active(self, now: int | None = None, epoch: int | None = None) -> bool:
        return (now or _now()) < self.expires_at and (epoch is None or epoch == self.epoch)

    def can_delegate(self, tools: frozenset[str], expires_at: int, budget_cents: int, max_calls: int, depth: int) -> bool:
        return (
            self.delegation_depth > 0
            and tools.issubset(self.tools)
            and expires_at <= self.expires_at
            and budget_cents <= self.budget_cents
            and max_calls <= self.max_calls
            and depth < self.delegation_depth
        )


@dataclass(frozen=True)
class ConsentReceipt:
    holder: str
    operator: str
    tool: str
    arguments_digest: str
    expires_at: int
    irreversible: bool
    estimated_cost_cents: int
    receipt_id: str = field(default_factory=lambda: secrets.token_urlsafe(12))

    @classmethod
    def issue(cls, holder: str, operator: str, tool: str, arguments: Mapping[str, Any], expires_at: int, irreversible: bool, estimated_cost_cents: int) -> "ConsentReceipt":
        return cls(holder, operator, tool, _digest(dict(arguments)), expires_at, irreversible, estimated_cost_cents)

    def matches(self, holder: str, operator: str, tool: str, arguments: Mapping[str, Any], now: int | None = None) -> bool:
        return (now or _now()) < self.expires_at and (holder, operator, tool) == (self.holder, self.operator, self.tool) and _digest(dict(arguments)) == self.arguments_digest


@dataclass
class RevocationEpoch:
    current: int = 1

    def revoke(self) -> int:
        self.current += 1
        return self.current

    def valid(self, epoch: int) -> bool:
        return epoch == self.current


@dataclass
class DelegationLedger:
    envelopes: dict[str, AuthorityEnvelope] = field(default_factory=dict)

    def register(self, envelope: AuthorityEnvelope) -> None:
        self.envelopes[envelope.envelope_id] = envelope

    def delegate(self, parent_id: str, operator: str, tools: frozenset[str], expires_at: int, budget_cents: int, max_calls: int) -> AuthorityEnvelope:
        parent = self.envelopes[parent_id]
        depth = parent.delegation_depth - 1
        if not parent.can_delegate(tools, expires_at, budget_cents, max_calls, depth):
            raise PermissionError("BLOCK: DELEGATION_WOULD_BROADEN_AUTHORITY")
        child = AuthorityEnvelope(parent.holder, operator, tools, expires_at, parent.epoch, budget_cents, max_calls, depth)
        self.register(child)
        return child


@dataclass
class BudgetGovernor:
    max_tokens: int
    max_cost_cents: int
    max_time_ms: int
    max_energy_mwh: int
    tokens: int = 0
    cost_cents: int = 0
    time_ms: int = 0
    energy_mwh: int = 0

    def reserve(self, *, tokens: int = 0, cost_cents: int = 0, time_ms: int = 0, energy_mwh: int = 0) -> bool:
        proposed = (self.tokens + tokens, self.cost_cents + cost_cents, self.time_ms + time_ms, self.energy_mwh + energy_mwh)
        if proposed[0] > self.max_tokens or proposed[1] > self.max_cost_cents or proposed[2] > self.max_time_ms or proposed[3] > self.max_energy_mwh:
            return False
        self.tokens, self.cost_cents, self.time_ms, self.energy_mwh = proposed
        return True


@dataclass
class KorakoBoundary:
    firewall: Any
    epoch: RevocationEpoch
    ledger: DelegationLedger
    governor: BudgetGovernor
    used_receipts: set[str] = field(default_factory=set)

    def execute(self, *, envelope: AuthorityEnvelope, tool: str, arguments: Mapping[str, Any], fn: Any, consent: ConsentReceipt | None = None, tokens: int = 0, cost_cents: int = 0, time_ms: int = 0, energy_mwh: int = 0) -> Any:
        if envelope.envelope_id not in self.ledger.envelopes or not envelope.active(epoch=self.epoch.current) or tool not in envelope.tools:
            raise PermissionError("BLOCK: AUTHORITY_ENVELOPE_INVALID")
        approval = None
        rule = self.firewall.rules.get(tool)
        if rule and rule.require_approval:
            if consent is None or consent.receipt_id in self.used_receipts or not consent.matches(envelope.holder, envelope.operator, tool, arguments):
                raise PermissionError("ESCALATE: INFORMED_CONSENT_REQUIRED")
            self.used_receipts.add(consent.receipt_id)
            approval = ApprovalToken.issue(envelope.operator, tool, arguments, self.firewall.approval_secret)
        if not self.governor.reserve(tokens=tokens, cost_cents=cost_cents, time_ms=time_ms, energy_mwh=energy_mwh):
            raise PermissionError("BLOCK: BUDGET_EXCEEDED")
        return self.firewall.execute(envelope.operator, tool, arguments, fn, approval=approval)
