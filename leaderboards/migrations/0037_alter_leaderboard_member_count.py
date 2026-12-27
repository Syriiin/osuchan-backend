from django.db import migrations, models


def backfill_member_count(apps, schema_editor):
    Leaderboard = apps.get_model("leaderboards", "Leaderboard")
    for leaderboard in Leaderboard.objects.filter(member_count__isnull=True):
        leaderboard.member_count = leaderboard.memberships.count()
        leaderboard.save(update_fields=["member_count"])


class Migration(migrations.Migration):

    dependencies = [
        ("leaderboards", "0036_alter_leaderboard_slug"),
    ]

    operations = [
        migrations.RunPython(backfill_member_count, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="leaderboard",
            name="member_count",
            field=models.IntegerField(),
        ),
    ]
