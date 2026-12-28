from common.osu.enums import Gamemode
from minigames.tasks import update_minigame_players_scores


def refresh_minigame_players(
    sender, user_id: int, gamemode: Gamemode, **kwargs
) -> None:
    update_minigame_players_scores.delay(user_id=user_id, gamemode=gamemode)
