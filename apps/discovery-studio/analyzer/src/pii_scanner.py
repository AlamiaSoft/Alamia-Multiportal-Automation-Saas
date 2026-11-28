"""Zero-PII & Secret Leak Regression Scanner for Discovery Studio exports and route configs."""

from __future__ import annotations

import json
import re
from typing import Any

LEAK_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{12,}", re.IGNORECASE)),
    ("payment_card", re.compile(r"\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13})\b")),
    ("real_email", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.test\b|portal\.example\.test\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("passport_number_like", re.compile(r'"passportnumber"\s*:\s*"(?!REDACTED)[A-Z]{1,2}[0-9]{6,9}"', re.IGNORECASE)),
    ("plaintext_password_field", re.compile(r'"password"\s*:\s*"(?!REDACTED|\[REDACTED|redacted_string|string)[^"]{3,}"', re.IGNORECASE)),
    ("phone_number_like", re.compile(r'"(?:phone_number|contactNumber)"\s*:\s*"(?!REDACTED)[+]?[0-9]{9,15}"', re.IGNORECASE)),
]


def scan_for_pii(payload: Any) -> list[str]:
    """Return a list of detected PII/secret leak rule names found in serialized payload."""
    serialized = json.dumps(payload, ensure_ascii=False)
    findings: list[str] = []
    for name, pattern in LEAK_RULES:
        if pattern.search(serialized):
            findings.append(name)
    return findings
