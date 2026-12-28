from datetime import datetime

import requests
from django.conf import settings

from osuauth.models import User
from profiles.models import OsuUser
from profiles.services import create_or_update_osu_user


def create_or_update_django_user(osu_user: OsuUser):
    try:
        # Try to get existing user from database
        user = User.objects.get(username=osu_user.id)
    except User.DoesNotExist:
        # User doesn't exist yet, so let's create it
        # We will use osu id as username to avoid name conflicts from name changes and such
        #   not a great solution but it's fine for now (could do something like require email input)
        user = User(username=osu_user.id)

    user.osu_user = osu_user

    user.save()

    return user


class OsuBackend:
    """
    Authenticate against osu! OAuth
    """

    def authenticate(self, request, authorisation_code=None):
        # Exchange authorisation code for access and refresh tokens
        response = requests.post(
            settings.OSU_OAUTH_TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "client_id": settings.OSU_CLIENT_ID,
                "client_secret": settings.OSU_CLIENT_SECRET,
                "redirect_uri": settings.OSU_CLIENT_REDIRECT_URI,
                "code": authorisation_code,
            },
        )

        response.raise_for_status()

        token_data = response.json()

        # Use new access token to get details about the osu user we are authing
        response = requests.get(
            settings.OSU_API_V2_BASE_URL + "me",
            headers={
                "Authorization": "{token_type} {access_token}".format(**token_data)
            },
        )

        data = response.json()

        osu_user = create_or_update_osu_user(
            id=data["id"],
            username=data["username"],
            country_code=data["country"]["code"],
            join_date=datetime.strptime(data["join_date"], "%Y-%m-%dT%H:%M:%S%z"),
        )

        user = create_or_update_django_user(osu_user)

        return user

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None


# TODO: replace with stub of osu v2 api
class StubOsuBackend:
    """
    Pretend to authenticate against osu! OAuth
    """

    def authenticate(self, request, authorisation_code=None):
        osu_user = create_or_update_osu_user(
            id=5701575,
            username="Syrin",
            country_code="AU",
            join_date=datetime.strptime(
                "2015-01-20T20:45:29+00:00", "%Y-%m-%dT%H:%M:%S%z"
            ),
        )

        user = create_or_update_django_user(osu_user)

        if settings.STUB_SUPERUSER_ID == osu_user.id:
            user.is_superuser = True
            user.is_staff = True
            user.save(update_fields=["is_superuser", "is_staff"])

        return user

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
