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

# Keycloak person-name allows: Unicode letters, marks, spaces, hyphens, apostrophes, periods
_KC_VALID_NAME_RE = re.compile(r"^[\w\s.'\-]+$", re.UNICODE)

# Control characters (except common whitespace) that slip through in names
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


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


def keycloak_invalid_name_chars(doc: dict, params: dict) -> tuple[bool, str]:
    """Exclude users whose realName contains characters Keycloak rejects in person names."""
    real_name = doc.get("realName", "").strip()
    if not real_name:
        return (False, "")

    # Clean control characters the same way the transformer does
    real_name = _CONTROL_CHAR_RE.sub("", real_name).strip()
    if not real_name:
        return (False, "")

    # Split the same way user_transformer._split_real_name() does
    parts = real_name.split(None, 1)
    first_name = parts[0] if parts else ""
    last_name = parts[1] if len(parts) > 1 else ""

    for label, name in [("firstName", first_name), ("lastName", last_name)]:
        if not name:
            continue
        if not _KC_VALID_NAME_RE.match(name):
            return (True, f"Keycloak-rejected character in {label}: {name}")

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
