"""Seed the two conditions a copy can be in (2026-11-30).

`name` keeps the Spanish label, as in every other lookup of the catalogue, and
`name_en` carries the English one; the screens pick by the active language and
fall back to `name`.

Existing rows are kept: a condition with the same Spanish name is reused and its
English label filled in only when it was empty. The reverse is a no-op — a copy
may point at these rows, and deleting them on an unapply would take it away.
"""

from django.db import migrations

#: (Spanish, English)
CONDITIONS = (
    ("Nuevo", "New"),
    ("Usado", "Used"),
)


def seed(apps, schema_editor):
    ConditionType = apps.get_model("condition_types_api", "ConditionType")
    for name, name_en in CONDITIONS:
        condition, created = ConditionType.objects.get_or_create(
            name=name, defaults={"name_en": name_en}
        )
        if not created and not condition.name_en:
            condition.name_en = name_en
            condition.save(update_fields=["name_en"])


class Migration(migrations.Migration):

    dependencies = [
        ("condition_types_api", "0002_conditiontype_name_en"),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
