from decimal import Decimal, InvalidOperation
CATEGORIES = ('Coffee', 'Food', 'Pastries')

def parse_price_cents(raw):
    try:
        price = Decimal(raw)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError('Price must be between $0.01 and $50.')
    if not price.is_finite() or not Decimal('0.01') <= price <= Decimal('50'):
        raise ValueError('Price must be between $0.01 and $50.')
    cents = price * 100
    if cents != cents.to_integral_value():
        raise ValueError('Price must have no more than two decimal places.')
    return int(cents)

def validate_item(form):
    errors = []
    name = form.get('name', '').strip()
    if not name:
        errors.append('Name is required.')
    elif len(name) > 80:
        errors.append('Name must be at most 80 characters.')
    try:
        parse_price_cents(form.get('price', ''))
    except ValueError as error:
        errors.append(str(error))
    if form.get('category') not in CATEGORIES:
        errors.append('Choose a valid category.')
    return errors
