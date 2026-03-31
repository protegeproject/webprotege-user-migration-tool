"""
Built-in filter functions for the migration.

Each filter function takes (doc, params) and returns:
  - (True, reason)  if the user should be EXCLUDED (for exclude filters)
                     or INCLUDED (for include filters)
  - (False, "")     otherwise

The filter engine interprets the return value based on filter type.
"""

import re

# Precompiled patterns for XSS detection
_XSS_PATTERNS = [
    re.compile(r"<\s*script", re.IGNORECASE),
    re.compile(r"<\s*img\b", re.IGNORECASE),
    re.compile(r"<\s*svg\b", re.IGNORECASE),
    re.compile(r"<\s*iframe\b", re.IGNORECASE),
    re.compile(r"<\s*object\b", re.IGNORECASE),
    re.compile(r"<\s*embed\b", re.IGNORECASE),
    re.compile(r"<\s*link\b", re.IGNORECASE),
    re.compile(r"on\w+\s*=", re.IGNORECASE),
    re.compile(r"javascript\s*:", re.IGNORECASE),
    re.compile(r"<\s*/?\s*h[1-6]\b", re.IGNORECASE),
    re.compile(r"<\s*/?\s*div\b", re.IGNORECASE),
    re.compile(r"<\s*/?\s*span\b", re.IGNORECASE),
    re.compile(r'"\s*/?\s*>', re.IGNORECASE),
]

# Basic email structure
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Characters that are invalid in email addresses
_EMAIL_BAD_CHARS_RE = re.compile(r"[,;|<>:`\\\"&]")

# Structural patterns that make an email invalid
_EMAIL_BAD_PATTERNS = [
    re.compile(r"\.\."),                      # consecutive dots
    re.compile(r"\.\s*@"),                    # dot immediately before @
    re.compile(r"@\s*\."),                    # dot immediately after @
    re.compile(r"\.$"),                       # trailing dot
    re.compile(r"^mailto:", re.IGNORECASE),   # mailto: prefix
    re.compile(r"(?<=@).*-(?=\.|$)"),         # domain label ending with hyphen
]


def xss_injection(doc: dict, params: dict) -> tuple[bool, str]:
    """Detect HTML/script injection patterns in username, realName, or email."""
    fields_to_check = [
        doc.get("_id", ""),
        doc.get("realName", ""),
        doc.get("emailAddress", ""),
    ]
    for field_value in fields_to_check:
        for pattern in _XSS_PATTERNS:
            if pattern.search(field_value):
                return (True, f"XSS pattern detected: {pattern.pattern}")
    return (False, "")


def invalid_email(doc: dict, params: dict) -> tuple[bool, str]:
    """Exclude users with empty or structurally invalid email addresses."""
    email = doc.get("emailAddress", "").strip()
    if not email:
        return (True, "Empty email address")
    if not _EMAIL_RE.match(email):
        return (True, f"Invalid email format: {email}")
    if _EMAIL_BAD_CHARS_RE.search(email):
        char = _EMAIL_BAD_CHARS_RE.search(email).group()
        return (True, f"Email contains invalid character '{char}': {email}")
    for pattern in _EMAIL_BAD_PATTERNS:
        if pattern.search(email):
            return (True, f"Email matches invalid pattern ({pattern.pattern}): {email}")
    try:
        email.encode("ascii")
    except UnicodeEncodeError:
        return (True, f"Email contains non-ASCII characters: {email}")
    return (False, "")


def username_too_long(doc: dict, params: dict) -> tuple[bool, str]:
    """Exclude usernames exceeding a configurable max length."""
    max_length = params.get("max_length", 255)
    username = doc.get("_id", "")
    if len(username) > max_length:
        return (True, f"Username length {len(username)} exceeds max {max_length}")
    return (False, "")


def regex_username_blocklist(doc: dict, params: dict) -> tuple[bool, str]:
    """Exclude usernames matching any pattern in the blocklist."""
    patterns = params.get("patterns", [])
    username = doc.get("_id", "")
    for pattern in patterns:
        if re.search(pattern, username):
            return (True, f"Username matches blocklist pattern: {pattern}")
    return (False, "")


def duplicate_email(doc: dict, params: dict) -> tuple[bool, str]:
    """
    Exclude duplicate emails, keeping the user with the most projects.

    Ties are broken alphabetically. Requires params["_duplicate_map"] to be
    pre-populated by the filter engine with a mapping of lowered_email -> list
    of usernames sorted by project count descending, then alphabetically.
    """
    dup_map = params.get("_duplicate_map", {})
    email = doc.get("emailAddress", "").strip().lower()
    username = doc.get("_id", "")

    if email in dup_map:
        winners = dup_map[email]
        if winners and username != winners[0]:
            return (True, f"Duplicate email '{email}', keeping '{winners[0]}' (most projects)")
    return (False, "")



# --- Include filters ---

def email_domain_whitelist(doc: dict, params: dict) -> tuple[bool, str]:
    """Include only users whose email domain is in the whitelist."""
    domains = [d.lower() for d in params.get("domains", [])]
    email = doc.get("emailAddress", "").strip().lower()
    if "@" in email:
        domain = email.split("@", 1)[1]
        if domain in domains:
            return (True, f"Email domain '{domain}' is whitelisted")
    return (False, "")


def username_regex_whitelist(doc: dict, params: dict) -> tuple[bool, str]:
    """Include only usernames matching the configured regex pattern."""
    pattern = params.get("pattern", "")
    if not pattern:
        return (True, "No pattern configured, including all")
    username = doc.get("_id", "")
    if re.search(pattern, username):
        return (True, f"Username matches whitelist pattern")
    return (False, "")
