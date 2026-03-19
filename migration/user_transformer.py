def transform_user(doc: dict) -> dict:
    """
    Transform a MongoDB user document into a Keycloak user creation payload.

    Returns a dict suitable for POST /admin/realms/{realm}/users.
    """
    mongo_id = doc.get("_id", "")
    email = doc.get("emailAddress", "")

    payload = {
        "username": email,
        "email": email,
        "firstName": "",
        "lastName": "",
        "enabled": True,
        "emailVerified": False,
        "requiredActions": [],
        "attributes": {
            "mongo_migrated": ["true"],
            "mongo_id": [mongo_id],
        },
    }

    return payload
