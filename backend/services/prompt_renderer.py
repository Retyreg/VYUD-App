"""Jinja2-based prompt renderer for VYUD Publisher.

Supports {{variable}} syntax and {% if var %}...{% endif %} blocks.
Unknown variables render as empty string (not an error).
"""

import re
from jinja2 import Environment, Undefined, meta

_env = Environment(
    variable_start_string="{{",
    variable_end_string="}}",
    block_start_string="{%",
    block_end_string="%}",
    undefined=Undefined,
    keep_trailing_newline=True,
)


def render_prompt(template: str, variables: dict) -> str:
    """Render a Jinja2 prompt template with the given variables.

    Unknown variables resolve to empty string.
    Raises jinja2.TemplateSyntaxError on malformed template.
    """
    tmpl = _env.from_string(template)
    rendered = tmpl.render(**variables)
    # Collapse triple+ blank lines left by empty conditional blocks
    rendered = re.sub(r"\n{3,}", "\n\n", rendered)
    return rendered.strip()


def list_variables(template: str) -> list[str]:
    """Return all {{variable}} names referenced in the template (for UI hints)."""
    ast = _env.parse(template)
    return sorted(meta.find_undeclared_variables(ast))
