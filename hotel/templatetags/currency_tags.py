from decimal import Decimal, InvalidOperation
from django import template

register = template.Library()

# Current conversion rate: 1 USD = 92.08 INR
USD_TO_INR_RATE = Decimal('92.08')


@register.filter(name='money')
def format_money(amount, currency='INR'):
    if amount is None or amount == '':
        return ''
    try:
        val = Decimal(str(amount))
    except (InvalidOperation, ValueError, TypeError):
        return amount

    curr = (currency or 'INR').upper()
    if curr == 'USD':
        converted = val / USD_TO_INR_RATE
        return f"${converted:,.2f}"
    return f"₹{val:,.2f}"