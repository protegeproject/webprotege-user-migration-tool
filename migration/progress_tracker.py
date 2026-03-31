import json
import os
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class ProgressTracker:
    """Tracks migration progress via a JSON state file for resume capability."""

    def __init__(self, state_file: str):
        self.state_file = state_file
        self._state = {
            "last_processed_id": None,
            "total_processed": 0,
            "total_created": 0,
            "total_disabled": 0,
            "total_skipped": 0,
            "total_failed": 0,
            "total_duplicates": 0,
            "started_at": None,
            "updated_at": None,
        }
        self._load()

    def _load(self):
        if os.path.exists(self.state_file):
            with open(self.state_file, "r") as f:
                saved = json.load(f)
            self._state.update(saved)
            logger.info(
                "Loaded progress state: %d processed, last_id=%s",
                self._state["total_processed"],
                self._state["last_processed_id"],
            )

    def save(self):
        """Atomic write: write to temp file then rename."""
        self._state["updated_at"] = datetime.now(timezone.utc).isoformat()
        if self._state["started_at"] is None:
            self._state["started_at"] = self._state["updated_at"]

        tmp_file = self.state_file + ".tmp"
        with open(tmp_file, "w") as f:
            json.dump(self._state, f, indent=2)
        os.replace(tmp_file, self.state_file)

    @property
    def last_processed_id(self) -> str | None:
        return self._state["last_processed_id"]

    def update_batch(
        self,
        last_id: str,
        created: int,
        disabled: int,
        skipped: int,
        failed: int,
        duplicates: int,
    ):
        self._state["last_processed_id"] = last_id
        self._state["total_processed"] += created + disabled + skipped + failed + duplicates
        self._state["total_created"] += created
        self._state["total_disabled"] += disabled
        self._state["total_skipped"] += skipped
        self._state["total_failed"] += failed
        self._state["total_duplicates"] += duplicates
        self.save()

    def reset(self):
        """Reset progress to start fresh."""
        self._state = {
            "last_processed_id": None,
            "total_processed": 0,
            "total_created": 0,
            "total_disabled": 0,
            "total_skipped": 0,
            "total_failed": 0,
            "total_duplicates": 0,
            "started_at": None,
            "updated_at": None,
        }
        self.save()
        logger.info("Progress state reset")

    def summary(self) -> dict:
        return dict(self._state)
