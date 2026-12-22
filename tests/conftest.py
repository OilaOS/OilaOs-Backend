import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.models import User
from families import services
from families.models import Member


@pytest.fixture(autouse=True)
def _clear_throttle_cache():
    cache.clear()


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def make_family(db):
    """make_family("adult", "child") -> {"admin": (member, client), "adult": ..., "child": ...}"""
    counter = iter(range(1_000_000, 2_000_000))

    def make(*roles):
        def user():
            return User.objects.create_user(phone=f"+99890{next(counter)}")

        admin = user()
        family = services.create_family(admin, "Test oilasi", "Admin")
        result = {"admin": (admin.membership, client_for(admin))}
        for role in roles:
            account = user()
            member = Member.objects.create(family=family, user=account, name=role, role=role)
            result[role] = (member, client_for(account))
        return result

    return make
