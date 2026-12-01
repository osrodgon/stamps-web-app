"""Seed the three places a copy can live (2026-11-30).

`name` keeps the Spanish label, as in every other lookup of the catalogue, and
`name_en` carries the English one; the screens pick by the active language and
fall back to `name`.

Existing rows are kept: a location with the same Spanish name is reused and its
English label filled in only when it was empty. The reverse is a no-op — a copy
may point at these rows, and deleting them on an unapply would take it away.
"""

from django.db import migrations

#: (Spanish, English)
LOCATIONS = (
    ("Álbum", "Album"),
    ("Archivador", "Binder"),
    ("Otros", "Other"),
)


def seed(apps, schema_editor):
    Location = apps.get_model("locations_api", "Location")
    for name, name_en in LOCATIONS:
        location, created = Location.objects.get_or_create(
            name=name, defaults={"name_en": name_en}
        )
        if not created and not location.name_en:
            location.name_en = name_en
            location.save(update_fields=["name_en"])


class Migration(migrations.Migration):

    dependencies = [
        ("locations_api", "0002_location_name_en"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
