SYSTEM = """Parse a natural-language description of an upstream data change
into a structured event. Supported change types: column_rename,
column_type_change, column_added, column_removed, enum_value_change,
table_renamed.

Return JSON only. No prose outside JSON."""

USER_TEMPLATE = """DESCRIPTION:
{description}

SOURCE SCHEMA:
{schema_json}

Respond with JSON matching this schema:
{schema_json_output}
"""
