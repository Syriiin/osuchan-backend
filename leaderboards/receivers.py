from common.osu.enums import Gamemode
from leaderboards.services import create_global_memberships
from leaderboards.tasks import update_memberships


def refresh_memberships(sender, user_id: int, gamemode: Gamemode, **kwargs) -> None:
    update_memberships.delay(user_id=user_id, gamemode=gamemode)


def create_memberships_for_new_user(sender, user_id: int, **kwargs) -> None:
    create_global_memberships(user_id)
