"""Presentation data for the public homepage and packages page.

Everything shown to visitors (names, prices, allowances, profit-share terms and
trial length) is read from the published catalogue here, so the marketing
pages can never advertise terms the billing services would not honour.
"""
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.staticfiles import finders
from django.templatetags.static import static

# Owner-supplied hero background. The page shows a texture until this exists.
HERO_IMAGE = 'portal/public/hero-chart-study.jpg'
CENT = Decimal('0.01')


def money(value):
    """Whole amounts print without cents ("110"); others keep two places ("41.67")."""
    value = Decimal(value).quantize(CENT, ROUND_HALF_UP)
    return f'{value:,.0f}' if value == value.to_integral_value() else f'{value:,.2f}'


def number(value):
    """Percentages such as 20.00 or 12.50 print as "20" and "12.5"."""
    text = f'{Decimal(value).normalize():f}'
    return text


def symbol(currency):
    return '$' if currency == 'USD' else f'{currency} '


def monthly_card(offer):
    card = {'pk': str(offer.pk), 'name': offer.name, 'mode': offer.mode, 'size': offer.bundle_size,
            'price': money(offer.effective_price), 'symbol': symbol(offer.currency), 'currency': offer.currency,
            'quote_package':offer, 'description': offer.description}
    if offer.mode == 'fixed':
        # The slot strip is a ten-cell gauge; larger allowances simply fill it.
        card['slots'] = [index < offer.bundle_size for index in range(10)]
        card['per_account'] = money(offer.effective_price / offer.bundle_size)
    return card


def align_terms(offer):
    share, minimum = Decimal(offer.share_percent), Decimal(offer.minimum_profit)
    # Worked example: a day comfortably above the minimum. The fee is charged on
    # the whole day's net, not only the part above the minimum.
    example = minimum + 32
    return {'pk': str(offer.pk), 'name': offer.name, 'price': money(offer.effective_price), 'symbol': symbol(offer.currency),
            'currency': offer.currency, 'quote_package':offer, 'description': offer.description, 'share': number(share), 'minimum': money(minimum),
            'existing_quote': getattr(offer, 'existing_quote', None), 'minimum_raw': str(minimum), 'share_raw': str(share), 'accounts': offer.bundle_size,
            'example_net': money(example), 'example_fee': money(example * share / 100)}


def catalogue(plans, trial_days):
    monthly = [p for p in plans if p.billing_type == 'monthly']
    align = next((p for p in plans if p.billing_type == 'profit_share'), None)
    return {'monthly_cards': [monthly_card(p) for p in monthly],
            'align': align_terms(align) if align else None,
            'trial_days': trial_days,
            'hero_image': static(HERO_IMAGE) if finders.find(HERO_IMAGE) else None}
