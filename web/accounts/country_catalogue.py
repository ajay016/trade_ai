import json
from pathlib import Path


def seed_countries(model, database='default'):
    """Load the bundled ISO 3166-1 list and the names used by our local flag set."""
    countries = json.loads(Path(__file__).with_name('countries.json').read_text(encoding='utf-8'))
    model.objects.using(database).bulk_create(
        [model(code=code, name=name) for code, name in countries.items()],
        update_conflicts=True, unique_fields=['code'], update_fields=['name'],
    )
    return len(countries)
