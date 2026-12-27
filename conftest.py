from datetime import datetime, timezone

import pytest
from celery import Celery
from django.test import override_settings
from kombu.simple import SimpleQueue
from rest_framework.test import APIRequestFactory

from common.osu.beatmap_provider import BeatmapProvider
from common.osu.enums import BitMods, Gamemode, Mods
from leaderboards.enums import LeaderboardAccessType
from leaderboards.models import Invite, Leaderboard
from leaderboards.services import create_leaderboard, create_membership
from osuauth.models import User
from profiles.enums import ScoreMutation, ScoreResult, ScoreSet
from profiles.models import Beatmap, OsuUser, Score, ScoreFilter, UserStats
from profiles.services import refresh_user_from_api


class CeleryQueue:
    """Reads messages from the in-memory Celery broker used by developer tests."""

    def __init__(self, app: Celery):
        self.app = app

    def consume(self) -> list[dict]:
        tasks = []
        with self.app.connection_for_read() as connection:
            channel = connection.channel()
            with SimpleQueue(
                channel, self.app.conf.task_default_queue, no_ack=True
            ) as queue:
                while True:
                    try:
                        message = queue.get_nowait()
                    except SimpleQueue.Empty:
                        break
                    args, kwargs, _ = message.decode()
                    tasks.append(
                        {
                            "name": message.headers["task"],
                            "args": args,
                            "kwargs": kwargs,
                            "priority": message.properties.get("priority"),
                        }
                    )
        return tasks

    def clear(self) -> None:
        self.consume()


@pytest.fixture(autouse=True)
def celery_queue(request):
    """Expose the in-memory queue to developer tests and the real broker to integration tests."""
    if request.node.get_closest_marker("integration") is not None:
        yield None
        return

    from osuchan.celery import app

    with override_settings(CELERY_BROKER_URL="memory://"):
        assert app.conf.broker_url == "memory://"

        queue = CeleryQueue(app)
        queue.clear()
        try:
            yield queue
        finally:
            queue.clear()


@pytest.fixture
def arf():
    return APIRequestFactory()


@pytest.fixture
def beatmap_provider():
    return BeatmapProvider()


@pytest.fixture
def osu_user():
    return OsuUser.objects.create(
        id=1,
        username="TestOsuUser",
        country="au",
        join_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
        disabled=False,
    )


@pytest.fixture
def user(osu_user: OsuUser):
    return User.objects.create(username=osu_user.id, osu_user=osu_user)


@pytest.fixture
def user_stats(osu_user: OsuUser):
    return UserStats.objects.create(
        gamemode=Gamemode.STANDARD,
        playcount=52382,
        playtime=3431127,
        level=100.123,
        ranked_score=12389457398,
        total_score=94838472933,
        rank=52384,
        country_rank=2382,
        pp=5238.23,
        accuracy=97.35725931489383,
        count_300=11698772,
        count_100=1223376,
        count_50=97413,
        count_rank_ss=25,
        count_rank_ssh=15,
        count_rank_s=254,
        count_rank_sh=424,
        count_rank_a=908,
        extra_pp=0,
        score_style_accuracy=0,
        score_style_bpm=0,
        score_style_cs=0,
        score_style_ar=0,
        score_style_od=0,
        score_style_length=0,
        user=osu_user,
        last_updated=datetime(2025, 7, 14, tzinfo=timezone.utc),
    )


@pytest.fixture
def stub_user_stats():
    user_stats, _ = refresh_user_from_api(user_id=5701575, gamemode=Gamemode.STANDARD)
    return user_stats


@pytest.fixture
def beatmap():
    return Beatmap.objects.create(
        id=1,
        set_id=1,
        artist="test artist",
        title="test title",
        difficulty_name="test difficulty",
        gamemode=Gamemode.STANDARD,
        status=1,
        creator_name="test creator",
        bpm=180,
        drain_time=556,
        total_time=682,
        max_combo=2843,
        circle_size=4,
        overall_difficulty=6,
        approach_rate=8,
        health_drain=5,
        submission_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
        approval_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
        last_updated=datetime(2023, 1, 1, tzinfo=timezone.utc),
        hitobject_counts={
            "circles": 1739,
            "sliders": 360,
            "spinners": 1,
            "slider_ticks": 152,
        },
        creator_id=1,
    )


@pytest.fixture
def score(user_stats: UserStats, beatmap: Beatmap):
    return Score.objects.create(
        score=137805806,
        count_300=1739,
        count_100=14,
        count_50=0,
        count_miss=0,
        count_geki=360,
        count_katu=7,
        statistics={
            "great": 1739,
            "ok": 14,
            "meh": 0,
            "miss": 0,
        },
        best_combo=2757,
        perfect=False,
        mods=BitMods.DOUBLETIME + BitMods.HIDDEN + BitMods.SUDDEN_DEATH,
        mods_json={"DT": {}, "HD": {}, "SD": {}, "CL": {}},
        is_stable=True,
        rank="SH",
        date=datetime(2023, 1, 1, tzinfo=timezone.utc),
        beatmap=beatmap,
        user_stats=user_stats,
        gamemode=Gamemode.STANDARD,
        accuracy=99.47,
        bpm=182,
        length=368,
        circle_size=4,
        approach_rate=9.7,
        overall_difficulty=8.4,
        result=ScoreResult.NO_BREAK,
        mutation=ScoreMutation.NONE,
    )


@pytest.fixture
def score_filter():
    return ScoreFilter.objects.create(
        required_mods=BitMods.HIDDEN, required_mods_json=[Mods.HIDDEN]
    )


@pytest.fixture
def leaderboard(score_filter: ScoreFilter):
    osu_user = OsuUser.objects.create(
        id=2,
        username="TestLeaderboardOwner",
        country="au",
        join_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
        disabled=False,
    )
    User.objects.create(username=osu_user.id, osu_user=osu_user)
    return create_leaderboard(
        osu_user.id,
        Leaderboard(
            gamemode=Gamemode.STANDARD,
            score_set=ScoreSet.NORMAL,
            access_type=LeaderboardAccessType.PUBLIC,
            name="test leaderboard",
            description="test leaderboard",
            icon_url="",
            allow_past_scores=True,
            member_count=0,
            archived=False,
            notification_discord_webhook_url="",
            calculator_engine="osu.Game.Rulesets.Osu",
            primary_performance_value="total",
            custom_colours={},
            is_event=False,
            listed=True,
            notification_settings={
                "top_score": False,
                "top_player": False,
                "podium": False,
                "player_first_score": False,
                "player_top_score": False,
                "top_10_score": False,
            },
            score_filter=score_filter,
            top_scores=list(),
        ),
    )


@pytest.fixture
def membership(leaderboard: Leaderboard, user: User):
    return create_membership(leaderboard.id, user.osu_user.id)


@pytest.fixture
def invite(leaderboard: Leaderboard, user: User):
    return Invite.objects.create(
        message="test invite message", leaderboard=leaderboard, user=user.osu_user
    )
