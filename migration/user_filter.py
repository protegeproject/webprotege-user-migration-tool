import logging

from migration.filters import builtin_filters, custom_filters

logger = logging.getLogger(__name__)

# Migration action constants
MIGRATE = "migrate"
DISABLE = "disable"
SKIP = "skip"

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
    Disable filters: user is migrated but disabled if ANY enabled disable filter matches.
    Include filters: user must pass ALL enabled include filters to be kept.

    Evaluation order: exclude → disable → include.
    Precedence: exclude > disable > include (most restrictive wins).
    """

    def __init__(self, filter_configs: list[dict], duplicate_email_map: dict | None = None):
        self.exclude_filters = []
        self.disable_filters = []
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
            elif filter_type == "disable":
                self.disable_filters.append(entry)
            else:
                self.include_filters.append(entry)

        logger.info(
            "Filter engine initialized: %d exclude, %d disable, %d include filters",
            len(self.exclude_filters),
            len(self.disable_filters),
            len(self.include_filters),
        )

    def apply(self, doc: dict) -> tuple[str, str, str]:
        """
        Apply all filters to a user document.

        Returns:
            (action, filter_name, reason)
            - action: MIGRATE (enabled), DISABLE (migrated but disabled), or SKIP (not migrated)
        """
        # 1. Exclude filters (OR): any match → skip
        for entry in self.exclude_filters:
            matched, reason = entry["fn"](doc, entry["params"])
            if matched:
                return (SKIP, entry["name"], reason)

        # 2. Disable filters (OR): any match → flag for disable
        disable_match = None
        for entry in self.disable_filters:
            matched, reason = entry["fn"](doc, entry["params"])
            if matched and disable_match is None:
                disable_match = (entry["name"], reason)

        # 3. Include filters (AND): must pass all
        for entry in self.include_filters:
            matched, reason = entry["fn"](doc, entry["params"])
            if not matched:
                return (SKIP, entry["name"], f"Did not match include filter '{entry['name']}'")

        # 4. Final outcome
        if disable_match:
            return (DISABLE, disable_match[0], disable_match[1])

        return (MIGRATE, "", "")
