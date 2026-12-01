"""The secret guard: text that looks like a key, password, token, one-time code or card number is never stored.

The language model is told never to remember secrets; this is the safety net under that instruction (D69).
"""

from __future__ import annotations

import re

_PATTERNS = [
    re.compile(r"\b(?:sk|pk|rk|gsk|xai|ghp|gho|github_pat|glpat|hf|AIza|AKIA|ya29)[-_A-Za-z0-9]{12,}"),  # API keys
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}"),  # JWT tokens
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:password|passwd|pwd|passcode|pin|otp|api[_ -]?key|secret|token)\b\s*[:=is]+\s*\S{4,}", re.I),
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),  # card-like digit runs
    re.compile(r"\b(?=[A-Za-z0-9_\-]{32,}\b)(?=[^\s]*\d)(?=[^\s]*[A-Za-z])[A-Za-z0-9_\-]{32,}\b"),  # long random strings
]


def looks_secret(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in _PATTERNS)


def redact(text: str) -> str:
    """The text with anything secret-looking replaced by [hidden] (for logs and summaries)."""
    for pattern in _PATTERNS:
        text = pattern.sub("[hidden]", text or "")
    return text
