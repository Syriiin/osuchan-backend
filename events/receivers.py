from events.tasks import update_user_event_challenge_scores


def refresh_event_challenge_scores(sender, user_id: int, **kwargs) -> None:
    update_user_event_challenge_scores.delay(user_id=user_id)
