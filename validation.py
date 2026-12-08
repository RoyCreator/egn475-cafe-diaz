import math
CATEGORIES = ('Coffee', 'Food', 'Pastries')

def validate_item(form):
    errors = []
    name = form.get('name', '').strip()
    price = form.get('price', type=float)
    if not name:
        errors.append('Name is required.')
    elif len(name) > 80:
        errors.append('Name must be at most 80 characters.')
    if price is None or not math.isfinite(price) or not 0 < price <= 50 or round(price * 100) < 1:
        errors.append('Price must be between $0.01 and $50.')
    if form.get('category') not in CATEGORIES:
        errors.append('Choose a valid category.')
    return errors
