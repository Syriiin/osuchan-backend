from common.osu.enums import Gamemode
from ppraces.tasks import update_pprace_players


def refresh_pprace_players(sender, user_id: int, gamemode: Gamemode, **kwargs) -> None:
    update_pprace_players.delay(user_id=user_id, gamemode=gamemode)
