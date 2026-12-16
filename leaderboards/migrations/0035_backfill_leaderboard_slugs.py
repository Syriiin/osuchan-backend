from django.db import migrations
from django.utils.text import slugify

SLUG_MAX_LENGTH = 80
GLOBAL_ACCESS_TYPE = 0


def backfill_slugs(apps, schema_editor):
    Leaderboard = apps.get_model("leaderboards", "Leaderboard")

    for leaderboard in Leaderboard.objects.filter(slug__isnull=True).order_by("id"):
        if leaderboard.access_type == GLOBAL_ACCESS_TYPE:
            slug = (
                slugify(leaderboard.name)[:SLUG_MAX_LENGTH].strip("-") or "leaderboard"
            )
        else:
            base = slugify(leaderboard.name)[: SLUG_MAX_LENGTH - 12].strip("-")
            slug = f"{base or 'leaderboard'}-{leaderboard.id}"

        leaderboard.slug = slug
        leaderboard.save(update_fields=["slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("leaderboards", "0034_leaderboard_slug_listed"),
    ]

    operations = [
        migrations.RunPython(backfill_slugs, migrations.RunPython.noop),
    ]
