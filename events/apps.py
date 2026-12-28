from django.apps import AppConfig


class EventsConfig(AppConfig):
    name = "events"

    def ready(self):
        from events.receivers import refresh_event_challenge_scores
        from profiles.signals import user_updated

        user_updated.connect(
            refresh_event_challenge_scores,
            dispatch_uid="events.refresh_event_challenge_scores",
        )
