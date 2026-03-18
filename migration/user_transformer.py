import re

# Control characters (except common whitespace)
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean_string(value: str) -> str:
    """Remove control characters from a string."""
    if not value:
        return value
    return _CONTROL_CHAR_RE.sub("", value).strip()


def _split_real_name(real_name: str) -> tuple[str, str]:
    """
    Split realName into (firstName, lastName).
    - 1 word  → (word, "")
    - 2+ words → (first_word, rest)
    """
    parts = real_name.strip().split(None, 1)
    if not parts:
        return ("", "")
    if len(parts) == 1:
        return (parts[0], "")
    return (parts[0], parts[1])


def transform_user(doc: dict) -> dict:
    """
    Transform a MongoDB user document into a Keycloak user creation payload.

    Returns a dict suitable for POST /admin/realms/{realm}/users.
    """
    mongo_id = doc.get("_id", "")
    email = doc.get("emailAddress", "")
    real_name = _clean_string(doc.get("realName", ""))

    first_name, last_name = _split_real_name(real_name)

    payload = {
        "username": mongo_id,
        "email": email,
        "firstName": first_name,
        "lastName": last_name,
        "enabled": True,
        "emailVerified": False,
        "requiredActions": [],
        "attributes": {
            "mongo_migrated": ["true"],
            "mongo_id": [mongo_id],
        },
    }

    return payload
