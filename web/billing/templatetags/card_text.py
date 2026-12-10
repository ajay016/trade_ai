from django import template
from django.utils.safestring import mark_safe
from billing.rich_text import CLEANER

register = template.Library()


@register.filter
def card_html(value):
    return mark_safe(CLEANER.clean(value or ''))


@register.simple_tag
def package_price(package, slots=1, public=False, at=None):
    from billing.public_offers import symbol
    discount = package.discount(slots, at)
    amount = discount['total'] if discount else f'{package.list_cost(slots):.2f}'
    whole, cents = amount.split('.')
    unit = 'per month'
    if package.billing_type == 'profit_share':
        unit = 'once to join'
    elif public:
        unit = {'bundle':'per bundle / month', 'per_account':'per account / month'}.get(package.mode, unit)
    card = dict(symbol=symbol(package.currency) if public or package.billing_type == 'profit_share' else package.currency+' ',
                whole=whole, cents=cents, unit=unit, discount=discount, end=package.discount_end)

    if discount:
        # Display the exact totals used by billing, including multi-account quotes.
        occasion = discount['event'].replace('_', '')
        original_whole, original_cents = discount['original'].split('.')
        if package.billing_type == 'profit_share':
            unit_label = 'one-time joining fee'
        elif public and package.mode == 'per_account':
            unit_label = '/ account / month'
        elif public and package.mode == 'bundle':
            size = package.bundle_size
            unit_label = f"/ {size} account{'s' if size != 1 else ''} / month"
        else:
            unit_label = '/ month'
        card.update(package=package, occasion=occasion, scene=f'billing/scenes/{occasion}.html',
                    label='Limited offer' if occasion == 'other' else discount['reason'],
                    festival_year=package.discount_end.year + (package.discount_end.month >= 7),
                    currency=package.currency, display_whole=f'{int(whole):,}',
                    original_whole=f'{int(original_whole):,}', original_cents=original_cents,
                    unit_label=unit_label)
    return card
