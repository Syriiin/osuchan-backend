from datetime import datetime, timezone

import pytest

from common.osu.enums import Gamemode
from leaderboards.enums import LeaderboardAccessType
from leaderboards.models import Leaderboard
from leaderboards.services import (
    create_global_memberships,
    create_leaderboard,
    create_membership,
    delete_membership,
    reconcile_member_top_scores,
    update_membership,
)
from profiles.enums import ScoreSet
from profiles.models import ScoreFilter
from profiles.services import create_or_update_osu_user, fetch_scores


@pytest.mark.django_db
class TestMembershipServices:
    def test_nochoke_leaderboard(self, stub_user_stats, score_filter):
        leaderboard = create_leaderboard(
            stub_user_stats.user_id,
            Leaderboard(
                gamemode=Gamemode.STANDARD,
                score_set=ScoreSet.NEVER_CHOKE,
                access_type=LeaderboardAccessType.PUBLIC,
                name="test nochoke leaderboard",
                description="test nochoke leaderboard",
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
                score_filter=ScoreFilter.objects.create(),
                top_scores=list(),
            ),
        )
        membership = leaderboard.memberships.first()
        assert membership.score_count == 5
        assert membership.pp == 1357.046143941586

    @pytest.fixture
    def membership(self, leaderboard, stub_user_stats):
        return create_membership(leaderboard.id, stub_user_stats.user_id)

    def test_create_global_memberships(self, score_filter, osu_user):
        leaderboard = Leaderboard.objects.create(
            gamemode=Gamemode.STANDARD,
            score_set=ScoreSet.NORMAL,
            access_type=LeaderboardAccessType.GLOBAL,
            slug="test-global",
            name="test global",
            member_count=0,
            listed=True,
            calculator_engine="osu.Game.Rulesets.Osu",
            primary_performance_value="total",
            custom_colours={},
            is_event=False,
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
        )

        create_global_memberships(osu_user.id)

        leaderboard.refresh_from_db()
        assert leaderboard.member_count == 1
        assert leaderboard.memberships.filter(user_id=osu_user.id).exists()

    def test_create_or_update_osu_user_creates_global_memberships(self, score_filter):
        leaderboard = Leaderboard.objects.create(
            gamemode=Gamemode.STANDARD,
            score_set=ScoreSet.NORMAL,
            access_type=LeaderboardAccessType.GLOBAL,
            slug="test-global",
            name="test global",
            member_count=0,
            listed=True,
            calculator_engine="osu.Game.Rulesets.Osu",
            primary_performance_value="total",
            custom_colours={},
            is_event=False,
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
        )

        create_or_update_osu_user(
            id=2,
            username="NewUser",
            country_code="AU",
            join_date=datetime(2020, 1, 1, tzinfo=timezone.utc),
        )

        leaderboard.refresh_from_db()
        assert leaderboard.member_count == 1
        assert leaderboard.memberships.filter(user_id=2).exists()

    def test_create_membership(self, leaderboard, membership):
        assert membership.leaderboard == leaderboard
        assert membership.leaderboard.member_count == 2
        assert membership.user.username == "Syrin"
        assert membership.score_count == 4
        assert membership.pp == 1246.657138097331

        reconcile_member_top_scores(leaderboard.id, membership.user_id)

        membership.leaderboard.refresh_from_db()
        assert len(membership.leaderboard.top_scores) == membership.score_count
        assert all(
            score["user_id"] == membership.user_id
            for score in membership.leaderboard.top_scores
        )
        values = [score["value"] for score in membership.leaderboard.top_scores]
        assert values == sorted(values, reverse=True)

    def test_update_membership(self, membership):
        fetch_scores(membership.user_id, [362949], Gamemode.STANDARD)
        membership = update_membership(membership.leaderboard, membership.user_id)
        assert membership.score_count == 5
        assert membership.pp == 1422.8070706380865

        reconcile_member_top_scores(membership.leaderboard_id, membership.user_id)

        membership.leaderboard.refresh_from_db()
        assert len(membership.leaderboard.top_scores) == membership.score_count
        assert all(
            score["user_id"] == membership.user_id
            for score in membership.leaderboard.top_scores
        )
        values = [score["value"] for score in membership.leaderboard.top_scores]
        assert values == sorted(values, reverse=True)

    def test_delete_membership(self, leaderboard, membership):
        reconcile_member_top_scores(leaderboard.id, membership.user_id)
        leaderboard.refresh_from_db()
        assert leaderboard.top_scores != []

        delete_membership(membership)

        assert not leaderboard.memberships.filter(id=membership.id).exists()
        leaderboard.refresh_from_db()
        assert leaderboard.member_count == 1

        reconcile_member_top_scores(leaderboard.id, membership.user_id)

        leaderboard.refresh_from_db()
        assert leaderboard.top_scores == []
