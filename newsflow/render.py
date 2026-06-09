"""Render the digest to Markdown (and a matching HTML email body)."""
from __future__ import annotations

from .summarize import DigestItem

NOTHING = "**Nothing material.**"


def render_markdown(items: list[DigestItem], date_label: str, cutoff_label: str) -> str:
    header = f"# Daily News Flow — {date_label}\n_As of {cutoff_label}_\n"
    if not items:
        return f"{header}\n{NOTHING}\n"

    by_entity: dict[str, list[DigestItem]] = {}
    for it in items:
        by_entity.setdefault(it.entity, []).append(it)

    blocks = [header]
    for entity in sorted(by_entity):
        blocks.append(f"\n## {entity}")
        for it in by_entity[entity]:
            blocks.append(
                f"- {it.what_happened}\n"
                f"  _Why it matters:_ {it.why_it_matters}\n"
                f"  [{it.source_name}]({it.source_url}) · {it.timestamp_london}"
            )
    return "\n".join(blocks) + "\n"


def render_html(items: list[DigestItem], date_label: str, cutoff_label: str) -> str:
    style = "font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;line-height:1.5"
    head = (
        f'<div style="{style}">'
        f"<h1 style='margin:0 0 4px'>Daily News Flow — {date_label}</h1>"
        f"<p style='color:#666;margin:0 0 16px'>As of {cutoff_label}</p>"
    )
    if not items:
        return head + "<p><strong>Nothing material.</strong></p></div>"

    by_entity: dict[str, list[DigestItem]] = {}
    for it in items:
        by_entity.setdefault(it.entity, []).append(it)

    parts = [head]
    for entity in sorted(by_entity):
        parts.append(f"<h2 style='margin:20px 0 6px'>{entity}</h2><ul style='margin:0;padding-left:18px'>")
        for it in by_entity[entity]:
            parts.append(
                f"<li style='margin-bottom:10px'>{it.what_happened}<br>"
                f"<em>Why it matters:</em> {it.why_it_matters}<br>"
                f"<a href='{it.source_url}'>{it.source_name}</a> "
                f"<span style='color:#888'>· {it.timestamp_london}</span></li>"
            )
        parts.append("</ul>")
    parts.append("</div>")
    return "".join(parts)
