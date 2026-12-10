"""Allowed markup shared by the owner’s Quill editors and their public readers."""
from html import unescape

import nh3
from django.core.exceptions import ValidationError
from django.utils.html import strip_tags


BLOCK_CLASSES = {'ql-align-center', 'ql-align-right', 'ql-align-justify', 'ql-direction-rtl'} | {
    f'ql-indent-{n}' for n in range(1, 9)
}
CLEANER = nh3.Cleaner(
    tags=set('p br h2 h3 h4 strong em b i u s sup sub span ul ol li blockquote pre code a'.split()),
    attributes={'a': {'href'}, 'span': {'style'}},
    allowed_classes={**{tag: BLOCK_CLASSES for tag in ('p', 'li', 'h2', 'h3', 'h4', 'blockquote')},
                     'span': {'ql-size-small', 'ql-size-large', 'ql-size-huge', 'ql-font-serif', 'ql-font-monospace'}},
    url_schemes={'https', 'http', 'mailto'},
    filter_style_properties={'color', 'background-color'},
)


def clean_card(value):
    if not isinstance(value, str) or len(value) > 24000:
        raise ValidationError('Keep the formatted card description under 24,000 characters.')
    html = CLEANER.clean(value)
    return html if unescape(strip_tags(html)).strip() else ''
