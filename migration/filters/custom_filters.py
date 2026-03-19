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

# Keycloak username rejects these characters
_KC_USERNAME_BAD_CHARS_RE = re.compile(r"[,;|'/<>=`#!\\*\[\]{}()^~\"&\x00-\x1f\x7f]")


def keycloak_invalid_username_chars(doc: dict, params: dict) -> tuple[bool, str]:
    """Exclude users whose _id (used as Keycloak username) contains rejected characters."""
    username = doc.get("_id", "")
    if not username:
        return (False, "")

    if _KC_USERNAME_BAD_CHARS_RE.search(username):
        char = _KC_USERNAME_BAD_CHARS_RE.search(username).group()
        return (True, f"Username contains Keycloak-rejected character '{char}': {username}")

    return (False, "")
