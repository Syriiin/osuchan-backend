from django.db import transaction
from django.db.models import F
from rest_framework.exceptions import PermissionDenied

from common.osu.utils import calculate_pp_total
from leaderboards.enums import LeaderboardAccessType
from leaderboards.models import Leaderboard, Membership, MembershipScore
from leaderboards.utils import generate_leaderboard_slug
from profiles.models import OsuUser, Score


@transaction.atomic
def create_global_memberships(user_id: int):
    """
    Creates memberships with all global leaderboards for a new user and updates
    Leaderboard.member_count
    """
    global_leaderboard_ids = list(
        Leaderboard.global_leaderboards.values_list("id", flat=True)
    )
    # TODO: refactor this to be somewhere else. dont really like setting values to 0
    global_memberships = [
        Membership(
            leaderboard_id=leaderboard_id,
            user_id=user_id,
            pp=0,
            pp_record=0,
            rank=0,
            score_count=0,
        )
        for leaderboard_id in global_leaderboard_ids
    ]
    Membership.objects.bulk_create(global_memberships)
    if len(global_leaderboard_ids) > 0:
        Leaderboard.global_leaderboards.filter(id__in=global_leaderboard_ids).update(
            member_count=F("member_count") + 1
        )


@transaction.atomic
def create_leaderboard(owner_id, leaderboard):
    """
    Create a personal leaderboard for a passed owner_id from an unsaved Leaderboard instance
    """
    # Set relations and update membership
    leaderboard.owner_id = owner_id
    leaderboard.slug = leaderboard.slug or generate_leaderboard_slug(leaderboard.name)
    leaderboard.member_count = 1
    leaderboard.score_filter.save()
    leaderboard.save()
    update_membership(leaderboard, owner_id)
    return leaderboard


@transaction.atomic
def create_membership(leaderboard_id, user_id):
    """
    Creates a membership with a community leaderboard and update Leaderboard.member_count
    """
    leaderboard = Leaderboard.community_leaderboards.get(id=leaderboard_id)
    try:
        membership = leaderboard.memberships.get(user_id=user_id)
    except Membership.DoesNotExist:
        membership = update_membership(leaderboard, user_id)
        leaderboard.update_member_count()
    return membership


@transaction.atomic
def delete_membership(membership):
    """
    Delete a membership of a leaderboard and update Leaderboard.member_count
    """
    leaderboard_id = membership.leaderboard_id
    user_id = membership.user_id
    membership.delete()
    membership.leaderboard.update_member_count()

    if any(
        score.get("user_id") == user_id for score in membership.leaderboard.top_scores
    ):
        from leaderboards.tasks import sync_leaderboard_top_scores

        transaction.on_commit(
            lambda: sync_leaderboard_top_scores.delay(leaderboard_id, user_id)
        )

    return True


@transaction.atomic
def reconcile_member_top_scores(leaderboard_id: int, user_id: int):
    """
    Refreshes the leaderboards top scores, if there are changes detected for the given member.
    """
    try:
        membership = Membership.objects.select_related(
            "leaderboard", "leaderboard__score_filter"
        ).get(leaderboard_id=leaderboard_id, user_id=user_id)
        leaderboard = membership.leaderboard
    except Membership.DoesNotExist:
        # Membership has been deleted, so it no longer contributes any scores
        member_scores = []
        leaderboard = Leaderboard.objects.get(id=leaderboard_id)
    else:
        member_scores = membership.get_scores_from_query().filter(
            performance_total__isnull=False
        )[:100]

    new_top_scores = leaderboard.get_merged_top_scores(user_id, member_scores)

    if new_top_scores != leaderboard.top_scores:
        rebuild_leaderboard_top_scores(leaderboard.id)


@transaction.atomic
def rebuild_leaderboard_top_scores(leaderboard_id: int):
    """
    Rebuilds the leaderboards top scores by walking down the member list by pp record.
    """
    leaderboard = Leaderboard.objects.get(id=leaderboard_id)

    # limit 100 since we need a max of 100 scores
    top_memberships = leaderboard.get_memberships_by_pp_record(limit=100)

    top_scores = []

    for membership in top_memberships:
        # break if member pp record wouldn't make top 100
        if (
            len(top_scores) == 100
            and membership.pp_record_annotation < top_scores[-1]["value"]
        ):
            break

        member_scores = membership.get_scores_from_query().filter(
            performance_total__isnull=False
        )[:100]

        member_score_data = [
            {
                "score_id": score.id,
                "value": score.performance_total,
                "date": score.date.isoformat(),
                "user_id": membership.user_id,
            }
            for score in member_scores
        ]
        top_scores = sorted(
            top_scores + member_score_data,
            key=lambda score: (score["value"], score["date"]),
            reverse=True,
        )[:100]

    if top_scores != leaderboard.top_scores:
        leaderboard.top_scores = top_scores
        leaderboard.save(update_fields=["top_scores"])


@transaction.atomic
def update_membership(
    leaderboard: Leaderboard,
    user_id: int,
    skip_notifications: bool = False,
    skip_top_scores_update: bool = False,
):
    """
    Creates or updates a membership for a given user on a given leaderboard
    """
    try:
        membership = leaderboard.memberships.select_for_update().get(user_id=user_id)
    except Membership.DoesNotExist:
        if (
            leaderboard.access_type
            in (
                LeaderboardAccessType.PUBLIC_INVITE_ONLY,
                LeaderboardAccessType.PRIVATE,
            )
            and leaderboard.owner_id != user_id
        ):
            # Check if user has been invited
            try:
                invitees = leaderboard.invitees.filter(id=user_id)
            except OsuUser.DoesNotExist:
                raise PermissionDenied("You must be invited to join this leaderboard.")

            # Invite is being accepted
            leaderboard.invitees.remove(*invitees)

        # Create new membership
        membership = Membership.objects.create(
            user_id=user_id,
            leaderboard=leaderboard,
            pp=0,
            pp_record=0,
            score_count=0,
            rank=leaderboard.member_count + 1,
        )

    if not skip_notifications and leaderboard.notification_discord_webhook_url != "":
        # Get leaderboard records before updating, so we can compare for notifications
        pp_record = leaderboard.get_pp_record()
        leaderboard_top_player = leaderboard.get_top_membership()
        old_member_pp_record = membership.pp_record
        old_score_count = membership.score_count
        old_top_10_scores = set(leaderboard.get_top_scores(limit=10))

    scores = Score.objects.filter(
        user_stats__user_id=user_id, user_stats__gamemode=leaderboard.gamemode
    )

    if not leaderboard.allow_past_scores:
        scores = scores.filter(date__gte=membership.join_date)

    if leaderboard.score_filter:
        scores = scores.apply_score_filter(leaderboard.score_filter)

    scores = scores.get_score_set(
        leaderboard.gamemode,
        score_set=leaderboard.score_set,
        calculator_engine=leaderboard.calculator_engine,
        primary_performance_value=leaderboard.primary_performance_value,
    )

    # Skip scores missing performance calculation
    valid_scores = [score for score in scores if score.performance_total is not None]

    top_scores = sorted(
        valid_scores, reverse=True, key=lambda score: score.performance_total
    )[:5]

    membership_scores = [
        MembershipScore(
            membership=membership,
            leaderboard=leaderboard,
            score=score,
            performance_total=score.performance_total,
        )
        for score in top_scores
    ]

    MembershipScore.objects.bulk_create(
        membership_scores,
        update_conflicts=True,
        update_fields=["performance_total"],
        unique_fields=["membership_id", "score_id"],
    )

    outdated_membershipscores = MembershipScore.objects.filter(
        membership=membership
    ).exclude(score_id__in=[score.id for score in top_scores])
    outdated_membershipscores.delete()

    membership.score_count = len(valid_scores)

    membership.pp = calculate_pp_total(
        score.performance_total for score in valid_scores
    )

    membership.pp_record = (
        valid_scores[0].performance_total if len(valid_scores) > 0 else 0
    )

    membership.rank = leaderboard.memberships.filter(pp__gt=membership.pp).count() + 1

    membership.save()

    if not skip_top_scores_update:
        if leaderboard.get_merged_top_scores(user_id, valid_scores) != (
            leaderboard.top_scores
        ):
            # NOTE: need to use a function with default params here so the closure has the correct variables
            def enqueue_top_scores_update(
                leaderboard_id=leaderboard.id, user_id=user_id
            ):
                from leaderboards.tasks import sync_leaderboard_top_scores

                sync_leaderboard_top_scores.delay(leaderboard_id, user_id)

            transaction.on_commit(enqueue_top_scores_update)

    if not skip_notifications and leaderboard.notification_discord_webhook_url != "":
        notification_settings = leaderboard.notification_settings

        # Check for new top score
        if (
            notification_settings.get("top_score")
            and len(valid_scores) > 0
            and top_scores[0].performance_total > pp_record
        ):
            # NOTE: need to use a function with default params here so the closure has the correct variables
            def send_notification(
                leaderboard_id=leaderboard.id,
                score_id=top_scores[0].score_id,
            ):
                from leaderboards.tasks import send_leaderboard_top_score_notification

                send_leaderboard_top_score_notification.delay(leaderboard_id, score_id)

            transaction.on_commit(send_notification)

        # Check for new top player
        if (
            notification_settings.get("top_player")
            and leaderboard_top_player is not None
            and leaderboard_top_player.user_id != membership.user_id
            and membership.rank == 1
            and membership.pp > 0
        ):
            # NOTE: need to use a function with default params here so the closure has the correct variables
            def send_notification(
                leaderboard_id=leaderboard.id,
                user_id=membership.user_id,
            ):
                from leaderboards.tasks import send_leaderboard_top_player_notification

                send_leaderboard_top_player_notification.delay(leaderboard_id, user_id)

            transaction.on_commit(send_notification)

        # Check for first score on leaderboard
        if (
            notification_settings.get("player_first_score")
            and old_score_count == 0
            and membership.score_count > 0
        ):
            first_score = min(valid_scores, key=lambda score: score.date)

            def send_notification(
                leaderboard_id=leaderboard.id,
                score_id=first_score.id,
            ):
                from leaderboards.tasks import (
                    send_leaderboard_player_first_score_notification,
                )

                send_leaderboard_player_first_score_notification.delay(
                    leaderboard_id, score_id
                )

            transaction.on_commit(send_notification)

        personal_pp_record_score = top_scores[0] if len(top_scores) > 0 else None
        personal_pp_record = (
            personal_pp_record_score.performance_total
            if personal_pp_record_score is not None
            else 0
        )

        # Check for personal pp record improvement
        if (
            notification_settings.get("player_top_score")
            and personal_pp_record > old_member_pp_record
        ):

            def send_notification(
                leaderboard_id=leaderboard.id,
                user_id=membership.user_id,
            ):
                from leaderboards.tasks import (
                    send_leaderboard_player_top_score_notification,
                )

                send_leaderboard_player_top_score_notification.delay(
                    leaderboard_id, user_id, personal_pp_record_score.score_id
                )

            transaction.on_commit(send_notification)

        # Check for top 10 scores (excluding #1 since it has it's own notification)
        if notification_settings.get("top_10_score") and len(valid_scores) > 0:
            leaderboard_top_10_scores = leaderboard.get_top_scores(limit=10)[
                1:
            ]  # Exclude top score since it has it's own notification

            for rank, score in enumerate(leaderboard_top_10_scores, start=2):
                if score not in old_top_10_scores:

                    def send_notification(
                        leaderboard_id=leaderboard.id,
                        score_id=score.id,
                        rank=rank,
                    ):
                        from leaderboards.tasks import (
                            send_leaderboard_top_10_score_notification,
                        )

                        send_leaderboard_top_10_score_notification.delay(
                            leaderboard_id, score_id, rank
                        )

                    transaction.on_commit(send_notification)

    return membership
