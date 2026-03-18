import logging

from migration.filters import builtin_filters, custom_filters

logger = logging.getLogger(__name__)

# Registry: maps filter name → callable
_FILTER_REGISTRY: dict[str, callable] = {}


def _build_registry():
    """Build filter registry from builtin and custom filter modules."""
    for module in [builtin_filters, custom_filters]:
        for name in dir(module):
            obj = getattr(module, name)
            if callable(obj) and not name.startswith("_"):
                _FILTER_REGISTRY[name] = obj


_build_registry()


class UserFilter:
    """
    Configurable filter engine.

    Exclude filters: user is excluded if ANY enabled exclude filter matches.
    Include filters: user must pass ALL enabled include filters to be kept.
    """

    def __init__(self, filter_configs: list[dict], duplicate_email_map: dict | None = None):
        self.exclude_filters = []
        self.include_filters = []

        for fc in filter_configs:
            if not fc.get("enabled", False):
                continue

            name = fc["name"]
            filter_type = fc.get("type", "exclude")
            params = dict(fc.get("params", {}) or {})

            if name not in _FILTER_REGISTRY:
                logger.warning("Filter '%s' not found in registry, skipping", name)
                continue

            # Inject duplicate map for the duplicate_email filter
            if name == "duplicate_email" and duplicate_email_map is not None:
                params["_duplicate_map"] = duplicate_email_map

            entry = {
                "name": name,
                "fn": _FILTER_REGISTRY[name],
                "params": params,
            }

            if filter_type == "exclude":
                self.exclude_filters.append(entry)
            else:
                self.include_filters.append(entry)

        logger.info(
            "Filter engine initialized: %d exclude filters, %d include filters",
            len(self.exclude_filters),
            len(self.include_filters),
        )

    def apply(self, doc: dict) -> tuple[bool, str, str]:
        """
        Apply all filters to a user document.

        Returns:
            (should_migrate, filter_name, reason)
            - should_migrate=True means user passes all filters
            - should_migrate=False means user was filtered out
        """
        # Check exclude filters first
        for entry in self.exclude_filters:
            matched, reason = entry["fn"](doc, entry["params"])
            if matched:
                return (False, entry["name"], reason)

        # Check include filters (all must match)
        for entry in self.include_filters:
            matched, reason = entry["fn"](doc, entry["params"])
            if not matched:
                return (False, entry["name"], f"Did not match include filter '{entry['name']}'")

        return (True, "", "")
