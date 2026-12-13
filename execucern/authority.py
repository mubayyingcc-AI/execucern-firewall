"""Korako Yolawani authority-boundary reference primitives.

The module is dependency-light and keeps state explicit. Production deployments
should replace its in-memory identity, ledger, revocation, and accounting state
with independently protected services.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import MappingProxyType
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


def _scope_subset(requested: frozenset[str], allowed: frozenset[str]) -> bool:
    """Return whether requested data labels are contained by the authority."""
    return requested.issubset(allowed)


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
    data_scope: frozenset[str] = frozenset()

    def active(self, now: int | None = None, epoch: int | None = None) -> bool:
        current_time = _now() if now is None else now
        return current_time < self.expires_at and (epoch is None or epoch == self.epoch)

    def can_delegate(
        self,
        tools: frozenset[str],
        expires_at: int,
        budget_cents: int,
        max_calls: int,
        depth: int,
        data_scope: frozenset[str] = frozenset(),
    ) -> bool:
        return (
            self.delegation_depth > 0
            and tools.issubset(self.tools)
            and expires_at <= self.expires_at
            and budget_cents <= self.budget_cents
            and max_calls <= self.max_calls
            and depth < self.delegation_depth
            and _scope_subset(data_scope, self.data_scope)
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
    epoch: int | None = None
    estimated_tokens: int = 0
    estimated_time_ms: int = 0
    estimated_energy_mwh: int = 0
    data_scope: frozenset[str] = frozenset()
    human_readable: str = ""

    @classmethod
    def issue(
        cls,
        holder: str,
        operator: str,
        tool: str,
        arguments: Mapping[str, Any],
        expires_at: int,
        irreversible: bool,
        estimated_cost_cents: int,
        *,
        epoch: int | None = None,
        estimated_tokens: int = 0,
        estimated_time_ms: int = 0,
        estimated_energy_mwh: int = 0,
        data_scope: frozenset[str] = frozenset(),
        human_readable: str = "",
    ) -> "ConsentReceipt":
        return cls(
            holder,
            operator,
            tool,
            _digest(dict(arguments)),
            expires_at,
            irreversible,
            estimated_cost_cents,
            epoch=epoch,
            estimated_tokens=estimated_tokens,
            estimated_time_ms=estimated_time_ms,
            estimated_energy_mwh=estimated_energy_mwh,
            data_scope=data_scope,
            human_readable=human_readable or f"Approve {tool} for {holder}; irreversible={irreversible}",
        )

    def matches(
        self,
        holder: str,
        operator: str,
        tool: str,
        arguments: Mapping[str, Any],
        now: int | None = None,
        epoch: int | None = None,
        data_scope: frozenset[str] = frozenset(),
    ) -> bool:
        current_time = _now() if now is None else now
        return (
            current_time < self.expires_at
            and (holder, operator, tool) == (self.holder, self.operator, self.tool)
            and _digest(dict(arguments)) == self.arguments_digest
            and (self.epoch is None or epoch is None or self.epoch == epoch)
            and _scope_subset(data_scope, self.data_scope)
        )


@dataclass
class RevocationEpoch:
    current: int = 1

    def revoke(self) -> int:
        self.current += 1
        return self.current

    def valid(self, epoch: int) -> bool:
        return epoch == self.current


@dataclass(frozen=True)
class DelegationEntry:
    envelope: AuthorityEnvelope
    parent_id: str | None
    issuer: str
    sequence: int


@dataclass
class DelegationLedger:
    """Append-only in-memory lineage ledger.

    Existing entries cannot be replaced or deleted. Call consumption is kept
    separately from immutable authority records so using an envelope never
    mutates the authority definition itself.
    """

    _entries: list[DelegationEntry] = field(default_factory=list)
    _calls_used: dict[str, int] = field(default_factory=dict)

    @property
    def envelopes(self) -> Mapping[str, AuthorityEnvelope]:
        return MappingProxyType({entry.envelope.envelope_id: entry.envelope for entry in self._entries})

    @property
    def entries(self) -> tuple[DelegationEntry, ...]:
        return tuple(self._entries)

    def register(
        self,
        envelope: AuthorityEnvelope,
        *,
        issuer: str | None = None,
        parent_id: str | None = None,
    ) -> None:
        if envelope.envelope_id in self.envelopes:
            raise ValueError("BLOCK: ENVELOPE_ID_ALREADY_REGISTERED")
        if issuer is None:
            issuer = envelope.holder if parent_id is None else self._parent(parent_id).holder
        if parent_id is not None:
            parent = self._parent(parent_id)
            if issuer != parent.holder:
                raise PermissionError("BLOCK: UNAUTHORIZED_DELEGATION_ISSUER")
            if envelope.epoch != parent.epoch:
                raise PermissionError("BLOCK: DELEGATION_EPOCH_MISMATCH")
        self._entries.append(DelegationEntry(envelope, parent_id, issuer, len(self._entries)))
        self._calls_used[envelope.envelope_id] = 0

    def _parent(self, parent_id: str) -> AuthorityEnvelope:
        try:
            return self.envelopes[parent_id]
        except KeyError as exc:
            raise PermissionError("BLOCK: UNKNOWN_PARENT_ENVELOPE") from exc

    def calls_remaining(self, envelope_id: str) -> int:
        envelope = self.envelopes[envelope_id]
        return envelope.max_calls - self._calls_used[envelope_id]

    def consume_call(self, envelope_id: str) -> None:
        envelope = self.envelopes[envelope_id]
        used = self._calls_used[envelope_id]
        if used >= envelope.max_calls:
            raise PermissionError("BLOCK: CALL_LIMIT_EXCEEDED")
        self._calls_used[envelope_id] = used + 1

    def delegate(
        self,
        parent_id: str,
        operator: str,
        tools: frozenset[str],
        expires_at: int,
        budget_cents: int,
        max_calls: int,
        data_scope: frozenset[str] = frozenset(),
    ) -> AuthorityEnvelope:
        parent = self._parent(parent_id)
        depth = parent.delegation_depth - 1
        if not parent.can_delegate(tools, expires_at, budget_cents, max_calls, depth, data_scope):
            raise PermissionError("BLOCK: DELEGATION_WOULD_BROADEN_AUTHORITY")
        child = AuthorityEnvelope(
            parent.holder,
            operator,
            tools,
            expires_at,
            parent.epoch,
            budget_cents,
            max_calls,
            depth,
            data_scope=data_scope,
        )
        self.register(child, issuer=parent.holder, parent_id=parent_id)
        return child


@dataclass
class BudgetGovernor:
    max_tokens: int
    max_cost_cents: int
    max_time_ms: int
    max_energy_mwh: int
    max_resource_units: int | None = None
    tokens: int = 0
    cost_cents: int = 0
    time_ms: int = 0
    energy_mwh: int = 0
    resource_units: int = 0

    def reserve(
        self,
        *,
        tokens: int = 0,
        cost_cents: int = 0,
        time_ms: int = 0,
        energy_mwh: int = 0,
        resource_units: int = 0,
    ) -> bool:
        proposed = (
            self.tokens + tokens,
            self.cost_cents + cost_cents,
            self.time_ms + time_ms,
            self.energy_mwh + energy_mwh,
            self.resource_units + resource_units,
        )
        resource_ok = self.max_resource_units is None or proposed[4] <= self.max_resource_units
        if (
            proposed[0] > self.max_tokens
            or proposed[1] > self.max_cost_cents
            or proposed[2] > self.max_time_ms
            or proposed[3] > self.max_energy_mwh
            or not resource_ok
        ):
            return False
        self.tokens, self.cost_cents, self.time_ms, self.energy_mwh, self.resource_units = proposed
        return True


@dataclass
class KorakoBoundary:
    firewall: Any
    epoch: RevocationEpoch
    ledger: DelegationLedger
    governor: BudgetGovernor
    used_receipts: set[str] = field(default_factory=set)
    require_epoch_bound_consent: bool = True

    def execute(
        self,
        *,
        envelope: AuthorityEnvelope,
        tool: str,
        arguments: Mapping[str, Any],
        fn: Any,
        consent: ConsentReceipt | None = None,
        data_scope: frozenset[str] = frozenset(),
        tokens: int = 0,
        cost_cents: int = 0,
        time_ms: int = 0,
        energy_mwh: int = 0,
        resource_units: int = 0,
    ) -> Any:
        registered = self.ledger.envelopes.get(envelope.envelope_id)
        if (
            registered != envelope
            or not envelope.active(epoch=self.epoch.current)
            or tool not in envelope.tools
            or not _scope_subset(data_scope, envelope.data_scope)
        ):
            raise PermissionError("BLOCK: AUTHORITY_ENVELOPE_INVALID")

        approval = None
        pending_receipt: ConsentReceipt | None = None
        rule = self.firewall.rules.get(tool)
        if rule and rule.require_approval:
            if consent is None or consent.receipt_id in self.used_receipts:
                raise PermissionError("ESCALATE: INFORMED_CONSENT_REQUIRED")
            if self.require_epoch_bound_consent and consent.epoch is None:
                raise PermissionError("ESCALATE: CONSENT_EPOCH_UNBOUND")
            if not consent.matches(
                envelope.holder,
                envelope.operator,
                tool,
                arguments,
                epoch=envelope.epoch,
                data_scope=data_scope,
            ):
                raise PermissionError("ESCALATE: INFORMED_CONSENT_REQUIRED")
            pending_receipt = consent
            approval = ApprovalToken.issue(envelope.operator, tool, arguments, self.firewall.approval_secret)

        if not self.governor.reserve(
            tokens=tokens,
            cost_cents=cost_cents,
            time_ms=time_ms,
            energy_mwh=energy_mwh,
            resource_units=resource_units,
        ):
            raise PermissionError("BLOCK: BUDGET_EXCEEDED")

        self.ledger.consume_call(envelope.envelope_id)
        if pending_receipt is not None:
            self.used_receipts.add(pending_receipt.receipt_id)
        return self.firewall.execute(envelope.operator, tool, arguments, fn, approval=approval)
