from datetime import datetime, timedelta, timezone

import pytest
from django.core.cache import cache

from common.osu.enums import Gamemode
from events.models import Event
from events.services import add_event_attendee
from profiles import tasks
from profiles.models import OsuUser, UserStats
from profiles.services import OSU_SCORES_CURSOR_CACHE_KEY


@pytest.mark.django_db
class TestUpdateUserTasks:
    def test_update_user(self, celery_queue):
        user_stats = tasks.update_user(user_id=5701575, gamemode=Gamemode.STANDARD)

        assert user_stats is not None
        user_stats.refresh_from_db()
        assert user_stats.user_id == 5701575
        assert user_stats.gamemode == Gamemode.STANDARD
        assert user_stats.user.username == "Syrin"
        assert user_stats.pp > 0
        assert user_stats.scores.exists()
        assert celery_queue.consume() == [
            {
                "name": "leaderboards.tasks.update_memberships",
                "args": [],
                "kwargs": {"user_id": 5701575, "gamemode": Gamemode.STANDARD},
                "priority": 3,
            },
            {
                "name": "ppraces.tasks.update_pprace_players",
                "args": [],
                "kwargs": {"user_id": 5701575, "gamemode": Gamemode.STANDARD},
                "priority": 8,
            },
            {
                "name": "minigames.tasks.update_minigame_players_scores",
                "args": [],
                "kwargs": {"user_id": 5701575, "gamemode": Gamemode.STANDARD},
                "priority": 1,
            },
            {
                "name": "events.tasks.update_user_event_challenge_scores",
                "args": [],
                "kwargs": {"user_id": 5701575},
                "priority": 5,
            },
        ]

    def test_update_user_unknown_user(self, celery_queue):
        user_stats = tasks.update_user(user_id=123123, gamemode=Gamemode.STANDARD)

        assert user_stats is None
        assert not OsuUser.objects.filter(id=123123).exists()
        assert not UserStats.objects.filter(user_id=123123).exists()
        assert celery_queue.consume() == []

    def test_update_user_by_username(self, celery_queue):
        user_stats = tasks.update_user_by_username(
            username="Syrin", gamemode=Gamemode.STANDARD
        )

        assert user_stats is not None
        user_stats.refresh_from_db()
        assert user_stats.user_id == 5701575
        assert user_stats.gamemode == Gamemode.STANDARD
        assert user_stats.user.username == "Syrin"
        assert user_stats.pp > 0
        assert user_stats.scores.exists()
        assert celery_queue.consume() == [
            {
                "name": "leaderboards.tasks.update_memberships",
                "args": [],
                "kwargs": {"user_id": 5701575, "gamemode": Gamemode.STANDARD},
                "priority": 3,
            },
            {
                "name": "ppraces.tasks.update_pprace_players",
                "args": [],
                "kwargs": {"user_id": 5701575, "gamemode": Gamemode.STANDARD},
                "priority": 8,
            },
            {
                "name": "minigames.tasks.update_minigame_players_scores",
                "args": [],
                "kwargs": {"user_id": 5701575, "gamemode": Gamemode.STANDARD},
                "priority": 1,
            },
            {
                "name": "events.tasks.update_user_event_challenge_scores",
                "args": [],
                "kwargs": {"user_id": 5701575},
                "priority": 5,
            },
        ]

    def test_update_user_recent(self, celery_queue, stub_user_stats):
        previous_last_updated = stub_user_stats.last_updated

        user_stats = tasks.update_user_recent(
            user_id=stub_user_stats.user_id,
            gamemode=stub_user_stats.gamemode,
        )

        assert user_stats is not None
        assert user_stats.last_updated >= previous_last_updated
        assert (
            UserStats.objects.get(id=stub_user_stats.id).last_updated
            == user_stats.last_updated
        )
        assert user_stats.scores.exists()
        assert celery_queue.consume() == [
            {
                "name": "leaderboards.tasks.update_memberships",
                "args": [],
                "kwargs": {
                    "user_id": stub_user_stats.user_id,
                    "gamemode": stub_user_stats.gamemode,
                },
                "priority": 3,
            },
            {
                "name": "ppraces.tasks.update_pprace_players",
                "args": [],
                "kwargs": {
                    "user_id": stub_user_stats.user_id,
                    "gamemode": stub_user_stats.gamemode,
                },
                "priority": 8,
            },
            {
                "name": "minigames.tasks.update_minigame_players_scores",
                "args": [],
                "kwargs": {
                    "user_id": stub_user_stats.user_id,
                    "gamemode": stub_user_stats.gamemode,
                },
                "priority": 1,
            },
            {
                "name": "events.tasks.update_user_event_challenge_scores",
                "args": [],
                "kwargs": {"user_id": stub_user_stats.user_id},
                "priority": 5,
            },
        ]


@pytest.mark.django_db
class TestIngestRecentScoresTask:
    def test_ingest_recent_scores(self, celery_queue, stub_user_stats):
        cache.delete(OSU_SCORES_CURSOR_CACHE_KEY)
        now = datetime.now(tz=timezone.utc)
        event = Event.objects.create(
            slug="test-event",
            name="Test Event",
            start_date=now - timedelta(days=1),
            end_date=now + timedelta(days=1),
            creation_time=now,
        )
        add_event_attendee(event, stub_user_stats.user_id)
        initial_score_count = stub_user_stats.scores.count()

        try:
            tasks.ingest_recent_scores()

            assert stub_user_stats.scores.count() > initial_score_count
            assert celery_queue.consume() == [
                {
                    "name": "leaderboards.tasks.update_memberships",
                    "args": [],
                    "kwargs": {
                        "user_id": stub_user_stats.user_id,
                        "gamemode": stub_user_stats.gamemode,
                    },
                    "priority": 3,
                },
                {
                    "name": "ppraces.tasks.update_pprace_players",
                    "args": [],
                    "kwargs": {
                        "user_id": stub_user_stats.user_id,
                        "gamemode": stub_user_stats.gamemode,
                    },
                    "priority": 8,
                },
                {
                    "name": "minigames.tasks.update_minigame_players_scores",
                    "args": [],
                    "kwargs": {
                        "user_id": stub_user_stats.user_id,
                        "gamemode": stub_user_stats.gamemode,
                    },
                    "priority": 1,
                },
                {
                    "name": "events.tasks.update_user_event_challenge_scores",
                    "args": [],
                    "kwargs": {"user_id": stub_user_stats.user_id},
                    "priority": 5,
                },
            ]
        finally:
            cache.delete(OSU_SCORES_CURSOR_CACHE_KEY)
