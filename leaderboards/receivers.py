from common.osu.enums import Gamemode
from leaderboards.tasks import update_memberships


def refresh_memberships(sender, user_id: int, gamemode: Gamemode, **kwargs) -> None:
    update_memberships.delay(user_id=user_id, gamemode=gamemode)
