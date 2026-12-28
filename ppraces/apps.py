from django.apps import AppConfig


class PPRacesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ppraces"

    def ready(self):
        from ppraces.receivers import refresh_pprace_players
        from profiles.signals import user_updated

        user_updated.connect(
            refresh_pprace_players, dispatch_uid="ppraces.refresh_pprace_players"
        )
