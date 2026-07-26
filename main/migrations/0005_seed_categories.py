from django.db import migrations

DEFAULT_CATEGORIES = [
    'Technology',
    'Lifestyle',
    'Travel',
    'Food',
    'Health',
    'Business',
    'Education',
    'Entertainment',
]


def seed_categories(apps, schema_editor):
    Category = apps.get_model('main', 'Category')
    for name in DEFAULT_CATEGORIES:
        Category.objects.get_or_create(name=name)


def remove_seeded_categories(apps, schema_editor):
    Category = apps.get_model('main', 'Category')
    Category.objects.filter(name__in=DEFAULT_CATEGORIES, posts__isnull=True).distinct().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('main', '0004_tag_post_tags'),
    ]

    operations = [
        migrations.RunPython(seed_categories, remove_seeded_categories),
    ]
