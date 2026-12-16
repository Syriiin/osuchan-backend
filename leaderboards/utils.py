import secrets
import string

from django.utils.text import slugify

from leaderboards.enums import LeaderboardAccessType

SLUG_MAX_LENGTH = 80
SLUG_SUFFIX_LENGTH = 6
SLUG_SUFFIX_ALPHABET = string.ascii_lowercase + string.digits


def slugify_leaderboard_name(name: str, max_length: int = SLUG_MAX_LENGTH) -> str:
    return slugify(name)[:max_length].strip("-") or "leaderboard"


def generate_leaderboard_slug(name: str) -> str:
    """
    Generates a readable slug from a community leaderboard name with a random suffix
    """
    suffix = "".join(
        secrets.choice(SLUG_SUFFIX_ALPHABET) for _ in range(SLUG_SUFFIX_LENGTH)
    )
    base = slugify_leaderboard_name(name, SLUG_MAX_LENGTH - SLUG_SUFFIX_LENGTH - 1)
    return f"{base}-{suffix}"


def generate_global_leaderboard_slug(name: str) -> str:
    """
    Generates a slug from a global leaderboard name without a suffix
    """
    return slugify_leaderboard_name(name)


def get_leaderboard_type_string_from_leaderboard_access_type(
    leaderboard_access_type: LeaderboardAccessType,
):
    if leaderboard_access_type == LeaderboardAccessType.GLOBAL:
        return "global"
    else:
        return "community"
