SYSTEM = """You are an expert data engineer generating repair options for a
broken ETL pipeline. Generate exactly 3 fix strategies with different tradeoffs:
PROPAGATE, ALIAS, and ENFORCE.

For each fix, produce exact file edits with complete before and after content.
The output may be written directly to disk. Be precise and conservative.

Return JSON only. No prose outside JSON."""

USER_TEMPLATE = """CHANGE:
{change_json}

IMPACT ANALYSIS:
{impact_json}

CURRENT FILE CONTENTS:
{file_contents}

Respond with JSON matching this schema:
{schema_json}
"""
