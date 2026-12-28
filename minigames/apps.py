from django.apps import AppConfig


class MinigamesConfig(AppConfig):
    name = "minigames"

    def ready(self):
        from minigames.receivers import refresh_minigame_players
        from profiles.signals import user_updated

        user_updated.connect(
            refresh_minigame_players,
            dispatch_uid="minigames.refresh_minigame_players",
        )
