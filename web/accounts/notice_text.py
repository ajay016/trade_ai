"""Convert the supported Quill operations to portable email HTML and plain text."""
import json

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils.html import escape
from django.utils.safestring import mark_safe

MAX_DELTA = 100_000
INLINE = {"bold": "strong", "italic": "em", "underline": "u", "strike": "s"}
validate_url = URLValidator(schemes=["https", "http"])
INVALID = "Some formatting isn't supported. Clear the formatting and preview again."


def read_delta(value):
    if value is None:
        return None
    if len(value) > MAX_DELTA:
        raise ValidationError("Too much formatting. Simplify the message and try again.")
    try:
        ops = json.loads(value)
    except (ValueError, RecursionError):
        raise ValidationError(INVALID) from None
    if not isinstance(ops, list):
        raise ValidationError(INVALID)
    return ops


def _inline(text, attrs):
    html = str(escape(text))
    for key, tag in INLINE.items():
        if key in attrs:
            if attrs[key] is not True:
                raise ValidationError(INVALID)
            html = f"<{tag}>{html}</{tag}>"
    if "link" in attrs:
        url = attrs["link"]
        if not isinstance(url, str) or "\\" in url or not url.lower().startswith(("https://", "http://")):
            raise ValidationError("Use a full http or https link.")
        validate_url(url)
        html = f'<a href="{escape(url)}" rel="noopener noreferrer" style="color:#994117;text-decoration:underline">{html}</a>'
    return html


def render_delta(ops):
    # Accept text inserts only. No client HTML, embedded objects, arbitrary CSS or edits.
    if not isinstance(ops, list) or not ops or len(ops) > 5001:
        raise ValidationError(INVALID)
    html, plain, runs, text = [], [], [], []
    current = None
    number = length = 0
    for op in ops:
        if not isinstance(op, dict) or op.keys() - {"insert", "attributes"}:
            raise ValidationError(INVALID)
        value, attrs = op.get("insert"), op.get("attributes", {})
        if (not isinstance(value, str) or not value or not isinstance(attrs, dict)
                or attrs.keys() - INLINE.keys() - {"link", "list"}
                or any((ord(c) < 32 and c not in "\n\t") or 0xD800 <= ord(c) <= 0xDFFF for c in value)):
            raise ValidationError(INVALID)
        length += len(value)
        if length > 5001:
            raise ValidationError("Enter a message of up to 5,000 characters.")
        group = None
        if "list" in attrs:
            if attrs["list"] not in ("ordered", "bullet") or value.strip("\n") or len(attrs) != 1:
                raise ValidationError(INVALID)
            group = "ol" if attrs["list"] == "ordered" else "ul"
        # Quill attaches list metadata to the newline ending an item, not to its text.
        parts = value.split("\n")
        for index, part in enumerate(parts):
            if part:
                runs.append(_inline(part, attrs))
                text.append(part)
            if index == len(parts) - 1:
                continue
            if group != current:
                if current:
                    html.append(f"</{current}>")
                if group:
                    marker = "decimal" if group == "ol" else "disc"
                    html.append(f'<{group} style="margin:0;padding-left:1.6em;list-style:{marker}">')
                current, number = group, 0
            number += 1
            prefix = f"{number}. " if group == "ol" else "• " if group else ""
            plain.append(prefix + "".join(text))
            tag = "li" if group else "p"
            # Explicit empty paragraphs must survive clients that collapse empty <p>s.
            line = "".join(runs) or "<br>"
            html.append(f'<{tag} style="margin:0;line-height:1.6;white-space:pre-wrap">{line}</{tag}>')
            runs.clear()
            text.clear()
    if current:
        html.append(f"</{current}>")
    if text or not any(op["insert"].strip() for op in ops):
        raise ValidationError("Enter a complete, non-empty message.")
    result = "\n".join(plain)
    if len(result) > 5000 or sum(map(len, html)) > 90_000:
        raise ValidationError("Keep the message within 5,000 characters and simplify the formatting.")
    # All variable content is escaped in _inline. The tags and styles are fixed here.
    return result, mark_safe("".join(html))
