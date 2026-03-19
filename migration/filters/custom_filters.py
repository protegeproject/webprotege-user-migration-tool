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

