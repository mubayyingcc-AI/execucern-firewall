"""Optional, heuristic data-loss-prevention helpers for tool-call arguments.

The core Firewall remains policy-focused. This module provides a small, explicit
content-inspection overlay that callers can run before allowing outbound tools.
It is not a complete secret scanner or semantic DLP guarantee.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Iterable


DEFAULT_PATTERNS: tuple[str, ...] = (
    r"(?i)\b(?:api[_-]?key|password|secret|token)\s*[:=]\s*[^\s,]+",
    r"\bsk-[A-Za-z0-9]{20,}\b",
    r"(?i)\bbearer\s+[A-Za-z0-9._-]{20,}\b",
)


@dataclass(frozen=True)
class DLPFinding:
    path: str
    reason: str
    sample: str = ""
    score: float | None = None


@dataclass
class DLPScanner:
    """Scan nested tool arguments with custom regex and entropy rules."""

    patterns: Iterable[str] = field(default_factory=lambda: DEFAULT_PATTERNS)
    entropy_threshold: float = 4.2
    min_entropy_length: int = 20
    max_findings: int = 20

    def __post_init__(self) -> None:
        self._patterns = tuple(re.compile(pattern) for pattern in self.patterns)
        if self.entropy_threshold <= 0:
            raise ValueError("entropy_threshold must be positive")
        if self.min_entropy_length < 1:
            raise ValueError("min_entropy_length must be positive")

    @staticmethod
    def shannon_entropy(value: str) -> float:
        if not value:
            return 0.0
        counts = {char: value.count(char) for char in set(value)}
        length = len(value)
        return -sum((count / length) * math.log2(count / length) for count in counts.values())

    def scan(self, value: Any) -> list[DLPFinding]:
        findings: list[DLPFinding] = []
        self._walk(value, "$", findings)
        return findings[: self.max_findings]

    def _walk(self, value: Any, path: str, findings: list[DLPFinding]) -> None:
        if len(findings) >= self.max_findings:
            return
        if isinstance(value, dict):
            for key, item in value.items():
                self._walk(item, f"{path}.{key}", findings)
        elif isinstance(value, (list, tuple)):
            for index, item in enumerate(value):
                self._walk(item, f"{path}[{index}]", findings)
        elif isinstance(value, str):
            for pattern in self._patterns:
                match = pattern.search(value)
                if match:
                    findings.append(DLPFinding(path, "custom_regex", self._redact(match.group(0))))
                    break
            token_shaped = (
                len(value) >= self.min_entropy_length
                and re.fullmatch(r"[A-Za-z0-9+/=_-]+", value) is not None
                and sum(bool(re.search(part, value)) for part in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]")) >= 3
            )
            if token_shaped:
                score = self.shannon_entropy(value)
                if score >= self.entropy_threshold:
                    findings.append(DLPFinding(path, "high_entropy", "<redacted>", round(score, 3)))

    @staticmethod
    def _redact(value: str) -> str:
        if len(value) <= 8:
            return "<redacted>"
        return f"{value[:3]}…{value[-3:]}"
