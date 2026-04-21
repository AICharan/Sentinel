SYSTEM = """Score the confidence of a structured ETL remediation result from 0 to 1.
Be conservative and return JSON only."""

USER_TEMPLATE = """OUTPUT:
{payload_json}

Respond with JSON matching this schema:
{schema_json}
"""
