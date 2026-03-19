"""
Custom site-specific filters.

Add your own filter functions here. Each function must follow this signature:

    def my_filter(doc: dict, params: dict) -> tuple[bool, str]:
        ...

Then reference it in config.yaml:

    filters:
      - name: my_filter
        enabled: true
        type: exclude   # or "include"
        params:
          key: value

The function name must match the 'name' field in config.yaml.
"""

import re

# --- Keycloak-specific validation filters ---

# Characters that Keycloak rejects in email fields
_KC_EMAIL_BAD_CHARS_RE = re.compile(r"[,;|<>:`\\\"&ุ]")

# Keycloak rejects these patterns in emails
_KC_EMAIL_BAD_PATTERNS = [
    re.compile(r"\.\."),           # consecutive dots
    re.compile(r"\.\s*@"),         # dot immediately before @
    re.compile(r"@\s*\."),         # dot immediately after @
    re.compile(r"\.$"),            # trailing dot
    re.compile(r"^mailto:", re.IGNORECASE),  # mailto: prefix
    re.compile(r"_.*@.*_"),        # underscores in both local and domain parts
    re.compile(r"(?<=@).*-(?=\.|$)"),  # domain label ending with hyphen (RFC 952)
]

# Keycloak username rejects these characters
_KC_USERNAME_BAD_CHARS_RE = re.compile(r"[,;|'/<>=`#!\\*\[\]{}()^~\"&\x00-\x1f\x7f]")


def keycloak_invalid_email(doc: dict, params: dict) -> tuple[bool, str]:
    """Exclude emails that pass basic validation but are rejected by Keycloak."""
    email = doc.get("emailAddress", "").strip()
    if not email:
        return (False, "")  # handled by invalid_email filter

    if _KC_EMAIL_BAD_CHARS_RE.search(email):
        char = _KC_EMAIL_BAD_CHARS_RE.search(email).group()
        return (True, f"Email contains Keycloak-rejected character '{char}': {email}")

    for pattern in _KC_EMAIL_BAD_PATTERNS:
        if pattern.search(email):
            return (True, f"Email matches Keycloak-rejected pattern ({pattern.pattern}): {email}")

    # Check for non-ASCII characters in email (e.g. Thai characters)
    try:
        email.encode("ascii")
    except UnicodeEncodeError:
        return (True, f"Email contains non-ASCII characters: {email}")

    return (False, "")


def keycloak_invalid_username_chars(doc: dict, params: dict) -> tuple[bool, str]:
    """Exclude users whose _id (used as Keycloak username) contains rejected characters."""
    username = doc.get("_id", "")
    if not username:
        return (False, "")

    if _KC_USERNAME_BAD_CHARS_RE.search(username):
        char = _KC_USERNAME_BAD_CHARS_RE.search(username).group()
        return (True, f"Username contains Keycloak-rejected character '{char}': {username}")

    return (False, "")
