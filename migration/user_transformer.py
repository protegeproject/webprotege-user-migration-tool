def transform_user(doc: dict, *, user_enabled: bool = True) -> dict:
    """
    Transform a MongoDB user document into a Keycloak user creation payload.

    Returns a dict suitable for POST /admin/realms/{realm}/users.
    """
    webprotege_username = doc.get("_id", "")
    email = doc.get("emailAddress", "")

    payload = {
        "username": email,
        "email": email,
        "firstName": "",
        "lastName": "",
        "enabled": user_enabled,
        "emailVerified": False,
        "requiredActions": [],
        "attributes": {
            "mongo_migrated": ["true"],
            "webprotege_username": [webprotege_username],
        },
    }

    return payload
