from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from catalog.models import Product
from families import services
from families.models import Member
from pharmacies.models import Branch, Offer, Organization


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


@pytest.fixture
def product(db):
    return Product.objects.create(
        name="Amlodipin", strength="5 mg", form="tabletka", barcode="4780000000002"
    )


@pytest.fixture
def offer(product):
    organization = Organization.objects.create(
        name="Namuna",
        tin="123456789",
        license_number="AA-1",
        license_expires=timezone.localdate() + timedelta(days=365),
        status=Organization.Status.APPROVED,
    )
    branch = Branch.objects.create(
        organization=organization,
        name="Markaz",
        address="Toshkent",
        phone="+998712000000",
        latitude=41.3,
        longitude=69.25,
    )
    return Offer.objects.create(
        branch=branch, product=product, price=21000, confirmed_at=timezone.now()
    )
