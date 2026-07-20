import re

_PATTERNS = (
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "[PHONE]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    (re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), "[ID_CARD]"),
    (
        re.compile(r"(?i)(api[_-]?key|authorization|token)(\s*[:=]\s*)([^\s,;]+)"),
        r"\1\2[REDACTED]",
    ),
)


def redact_sensitive(value: str) -> str:
    """Redact common credentials and Chinese personal identifiers before logging."""
    result = value
    for pattern, replacement in _PATTERNS:
        result = pattern.sub(replacement, result)
    return result
