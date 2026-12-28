from django.apps import AppConfig


class LeaderboardsConfig(AppConfig):
    name = "leaderboards"

    def ready(self):
        from leaderboards.receivers import (
            create_memberships_for_new_user,
            refresh_memberships,
        )
        from profiles.signals import osu_user_created, user_updated

        user_updated.connect(
            refresh_memberships, dispatch_uid="leaderboards.refresh_memberships"
        )
        osu_user_created.connect(
            create_memberships_for_new_user,
            dispatch_uid="leaderboards.create_memberships_for_new_user",
        )
