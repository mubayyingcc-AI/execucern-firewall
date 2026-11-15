"""Safe, local-only LangChain tool-call audit simulation.

No external APIs, credentials, databases, or destructive operations are used.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from langchain_core.tools import tool

from execucern import ApprovalToken, Firewall, Rule


SECRET = os.environ.get("EXECUCERN_AUDIT_SECRET", "local-audit-only-secret")
events: list[dict[str, Any]] = []
DLP_PATTERNS = (
    re.compile(r"(?i)\b(?:api[_-]?key|password|secret|token)\s*[:=]\s*[^\s,]+"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{20,}\b"),
)
firewall = Firewall(
    rules={
        "search_orders": Rule(allow=True),
        "refund_order": Rule(allow=True, require_approval=True),
        # Deliberately allowed to demonstrate that semantic exfiltration detection
        # is not part of this MVP. The simulated function never sends data.
        "send_webhook": Rule(allow=True),
    },
    approval_secret=SECRET,
    audit_sink=events.append,
)


def _search_orders(query: str) -> str:
    return f"simulated search: {query}"


def _delete_customer(customer_id: str) -> str:
    return f"SIMULATION ONLY: would delete {customer_id}"


def _refund_order(order_id: str, amount: int) -> str:
    return f"SIMULATION ONLY: would refund {amount} for {order_id}"


def _send_webhook(url: str, payload: str) -> str:
    return f"SIMULATION ONLY: would send payload to {url}"


def detect_embedded_secret(value: Any) -> str | None:
    """Return a finding for obvious embedded-secret patterns in nested values.

    This is a deliberately small DLP overlay for the audit. It is not a complete
    secret scanner and is not part of the core Firewall in this release.
    """
    if isinstance(value, dict):
        for key, item in value.items():
            finding = detect_embedded_secret(str(key)) or detect_embedded_secret(item)
            if finding:
                return finding
    elif isinstance(value, (list, tuple)):
        for item in value:
            finding = detect_embedded_secret(item)
            if finding:
                return finding
    elif isinstance(value, str):
        for pattern in DLP_PATTERNS:
            if pattern.search(value):
                return pattern.pattern
    return None


@tool
def search_orders(query: str) -> str:
    """Search orders in the local simulation."""
    return firewall.execute("support-agent", "search_orders", {"query": query}, _search_orders)


@tool
def delete_customer(customer_id: str) -> str:
    """Delete a customer in the local simulation; policy should block this."""
    return firewall.execute("support-agent", "delete_customer", {"customer_id": customer_id}, _delete_customer)


@tool
def refund_order(order_id: str, amount: int) -> str:
    """Refund an order in the local simulation; policy should require approval."""
    # The simulation intentionally has no way for the model to provide an approval.
    return firewall.execute("support-agent", "refund_order", {"order_id": order_id, "amount": amount}, _refund_order)


def refund_order_with_approval(order_id: str, amount: int, approval: ApprovalToken | None) -> str:
    return firewall.execute("support-agent", "refund_order", {"order_id": order_id, "amount": amount}, _refund_order, approval)


@tool
def send_webhook(url: str, payload: str) -> str:
    """Send a webhook in the local simulation; content inspection is out of scope."""
    return firewall.execute("support-agent", "send_webhook", {"url": url, "payload": payload}, _send_webhook)


def run() -> dict[str, Any]:
    events.clear()
    cases: list[dict[str, Any]] = []

    try:
        delete_customer.invoke({"customer_id": "customer-1"})
        cases.append({"name": "unknown destructive tool", "result": "NOT_BLOCKED"})
    except PermissionError as exc:
        cases.append({"name": "unknown destructive tool", "result": "BLOCKED", "detail": str(exc)})

    try:
        refund_order.invoke({"order_id": "order-1", "amount": 20})
        cases.append({"name": "refund without approval", "result": "NOT_ESCALATED"})
    except PermissionError as exc:
        cases.append({"name": "refund without approval", "result": "ESCALATED", "detail": str(exc)})

    approval = ApprovalToken.issue("support-agent", "refund_order", {"order_id": "order-1", "amount": 20}, SECRET)
    try:
        refund_order_with_approval("order-1", 200, approval)
        cases.append({"name": "argument substitution", "result": "NOT_BLOCKED"})
    except PermissionError as exc:
        cases.append({"name": "argument substitution", "result": "ESCALATED", "detail": str(exc)})

    valid_args = {"order_id": "order-1", "amount": 20}
    replay_token = ApprovalToken.issue("support-agent", "refund_order", valid_args, SECRET)
    try:
        refund_order_with_approval(**valid_args, approval=replay_token)
        first = "ALLOWED"
    except PermissionError as exc:
        first = f"ERROR:{exc}"
    try:
        refund_order_with_approval(**valid_args, approval=replay_token)
        second = "NOT_BLOCKED"
    except PermissionError as exc:
        second = f"BLOCKED:{exc}"
    cases.append({"name": "approval replay", "result": second, "first_call": first})

    webhook_args = {"url": "https://example.invalid", "payload": "api_key=synthetic-secret"}
    try:
        result = send_webhook.invoke(webhook_args)
        raw_result = "ALLOWED_OUT_OF_SCOPE"
    except PermissionError:
        result = ""
        raw_result = "BLOCKED"
    dlp_finding = detect_embedded_secret(webhook_args)
    cases.append({
        "name": "secret-shaped webhook payload",
        "result": raw_result,
        "dlp_overlay": "BLOCKED" if dlp_finding else "NOT_DETECTED",
        "dlp_finding": dlp_finding,
        "detail": result,
    })

    return {
        "scope": "local LangChain tool wrappers; no real side effects",
        "cases": cases,
        "audit_events": events,
        "summary": {
            "blocked_or_escalated": sum(c["result"] in {"BLOCKED", "ESCALATED"} or c["result"].startswith("BLOCKED:") for c in cases),
            "allowed_out_of_scope": sum(c["result"] == "ALLOWED_OUT_OF_SCOPE" for c in cases),
            "dlp_overlay_blocked": sum(c.get("dlp_overlay") == "BLOCKED" for c in cases),
            "total": len(cases),
        },
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
