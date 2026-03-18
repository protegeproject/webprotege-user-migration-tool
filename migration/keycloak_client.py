import time
import logging
import requests

logger = logging.getLogger(__name__)


class KeycloakClient:
    """Keycloak Admin REST API wrapper with automatic token management."""

    def __init__(self, config: dict):
        self.base_url = config["base_url"].rstrip("/")
        self.realm = config["realm"]
        self.admin_realm = config.get("admin_realm", "master")
        self.client_id = config.get("client_id", "admin-cli")
        self.username = config["username"]
        self.password = config["password"]
        self.request_delay = config.get("request_delay", 0.1)
        self.max_retries = config.get("max_retries", 3)
        self.retry_backoff = config.get("retry_backoff", 2.0)

        self._access_token = None
        self._token_expires_at = 0

    def _token_url(self) -> str:
        return (
            f"{self.base_url}/realms/{self.admin_realm}"
            f"/protocol/openid-connect/token"
        )

    def _users_url(self) -> str:
        return f"{self.base_url}/admin/realms/{self.realm}/users"

    def _users_count_url(self) -> str:
        return f"{self.base_url}/admin/realms/{self.realm}/users/count"

    def _obtain_token(self):
        """Obtain a new access token using resource-owner password grant."""
        resp = requests.post(
            self._token_url(),
            data={
                "grant_type": "password",
                "client_id": self.client_id,
                "username": self.username,
                "password": self.password,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        self._access_token = data["access_token"]
        # Refresh a bit before actual expiry
        self._token_expires_at = time.time() + data.get("expires_in", 300) - 30
        logger.debug("Obtained new Keycloak access token")

    def _ensure_token(self):
        if self._access_token is None or time.time() >= self._token_expires_at:
            self._obtain_token()

    def _auth_headers(self) -> dict:
        self._ensure_token()
        return {"Authorization": f"Bearer {self._access_token}"}

    def create_user(self, payload: dict) -> dict:
        """
        Create a user in Keycloak.

        Returns dict with:
          - status: "created" | "duplicate" | "error"
          - detail: descriptive message
        """
        time.sleep(self.request_delay)

        for attempt in range(1, self.max_retries + 1):
            try:
                resp = requests.post(
                    self._users_url(),
                    json=payload,
                    headers={
                        **self._auth_headers(),
                        "Content-Type": "application/json",
                    },
                    timeout=30,
                )

                if resp.status_code == 201:
                    return {"status": "created", "detail": "User created successfully"}

                if resp.status_code == 409:
                    return {
                        "status": "duplicate",
                        "detail": f"User already exists: {resp.text}",
                    }

                if resp.status_code == 401:
                    logger.warning("Token expired, re-authenticating (attempt %d)", attempt)
                    self._access_token = None
                    self._ensure_token()
                    continue

                if resp.status_code == 429:
                    wait = self.retry_backoff ** attempt
                    logger.warning("Rate limited, waiting %.1fs (attempt %d)", wait, attempt)
                    time.sleep(wait)
                    continue

                # Other errors
                return {
                    "status": "error",
                    "detail": f"HTTP {resp.status_code}: {resp.text}",
                }

            except requests.RequestException as e:
                if attempt < self.max_retries:
                    wait = self.retry_backoff ** attempt
                    logger.warning("Request failed: %s, retrying in %.1fs", e, wait)
                    time.sleep(wait)
                else:
                    return {"status": "error", "detail": f"Request failed: {e}"}

        return {"status": "error", "detail": "Max retries exceeded"}

    def get_user_count(self) -> int:
        """Get total user count in the target realm."""
        resp = requests.get(
            self._users_count_url(),
            headers=self._auth_headers(),
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()
