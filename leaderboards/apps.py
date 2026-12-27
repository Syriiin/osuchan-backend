from django.apps import AppConfig


class LeaderboardsConfig(AppConfig):
    name = "leaderboards"

    def ready(self):
        from leaderboards.receivers import refresh_memberships
        from profiles.signals import user_updated

        user_updated.connect(
            refresh_memberships, dispatch_uid="leaderboards.refresh_memberships"
        )
