"""
Convert registry replacement strings to relationships.
"""

from django.db import migrations
from django.db import models

MODEL_NAMES = (
    'extendedlanguagesubtag',
    'language',
    'primarylanguagesubtag',
    'regionsubtag',
    'scriptsubtag',
    'variantsubtag',
)


def link_existing_replacements(apps, schema_editor):
    """
    Resolve previously imported replacements whose targets already exist.
    """
    database = schema_editor.connection.alias
    for name in MODEL_NAMES:
        model = apps.get_model('locales', name)
        rows = model.objects.using(database).order_by('pk')
        if name == 'language':
            rows = rows.select_related(
                'primary_language', 'extlang__language', 'script', 'region'
            ).prefetch_related(
                models.Prefetch(
                    'variant_links',
                    queryset=apps.get_model('locales', 'LanguageVariant')
                    .objects.select_related('variant')
                    .order_by('position'),
                ),
                'extensions',
            )
        elif name == 'extendedlanguagesubtag':
            rows = rows.select_related('language')

        targets = {}
        for row in rows:
            if name == 'language':
                if row.private_use or row.extensions.all():
                    continue
                tag = row.grandfathered_tag or '-'.join(
                    part
                    for part in (
                        row.primary_language.code if row.primary_language_id else '',
                        row.extlang.language.code if row.extlang_id else '',
                        row.script.code if row.script_id else '',
                        row.region.code if row.region_id else '',
                        *(link.variant.code for link in row.variant_links.all()),
                    )
                    if part
                )
            elif name == 'extendedlanguagesubtag':
                tag = row.language.code
            else:
                tag = row.code
            targets.setdefault(tag, row.pk)

        changed = []
        for row in rows:
            target_id = targets.get(row.preferred_value_text)
            if target_id is not None:
                row.preferred_value_id = target_id
                changed.append(row)
        rows.bulk_update(changed, ['preferred_value'])


class Migration(migrations.Migration):
    """
    Adopt nullable self-referential foreign keys for IANA replacement values.
    """

    dependencies = [
        ('locales', '0006_extendedlanguagesubtag_preferred_value_and_more'),
    ]

    operations = [
        *(
            migrations.RenameField(name, 'preferred_value', 'preferred_value_text')
            for name in MODEL_NAMES
        ),
        *(
            migrations.AddField(
                name,
                'preferred_value',
                models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=models.SET_NULL,
                    related_name='+',
                    to=f'locales.{name}',
                ),
            )
            for name in MODEL_NAMES
        ),
        migrations.RunPython(link_existing_replacements, migrations.RunPython.noop),
        *(migrations.RemoveField(name, 'preferred_value_text') for name in MODEL_NAMES),
    ]
