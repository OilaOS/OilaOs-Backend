from datetime import date, timedelta

import pytest
from django.utils import timezone

from catalog.gs1 import parse_code
from medications.models import Medication
from notifications import services as notifications
from notifications.models import Notification

API = "/api/v1"


def add(client, member, **data):
    data.setdefault("times", ["08:00"])
    return client.post(f"{API}/medications", {"member_id": member.pk, **data}, format="json")


def morning():
    return timezone.localtime().replace(hour=10, minute=0)


def test_linked_medicine_takes_name_from_catalog(make_family, product):
    member, client = make_family()["admin"]
    created = add(client, member, product_id=product.pk)
    assert created.status_code == 201, created.data
    assert (created.data["name"], created.data["dosage"]) == ("Amlodipin", "5 mg")
    assert created.data["product"]["id"] == product.pk

    assert add(client, member).status_code == 400  # neither name nor product
    unknown = add(client, member, name="X", product_id=999999)
    assert unknown.data["error"]["code"] == "product_not_found"

    url = f"{API}/medications/{created.data['id']}"
    unlinked = client.patch(url, {"product_id": None}, format="json").data
    assert (unlinked["product"], unlinked["name"]) == (None, "Amlodipin")
    linked = client.patch(url, {"product_id": product.pk}, format="json").data
    assert linked["product"]["id"] == product.pk


def test_refills_show_offers_only_for_visible_low_medicines(make_family, offer):
    family = make_family("elder")
    admin, admin_client = family["admin"]
    elder, elder_client = family["elder"]
    add(admin_client, admin, product_id=offer.product_id, stock_count=2)
    add(admin_client, elder, name="Vitamin", stock_count=1)
    add(admin_client, elder, name="Ko'p bor", stock_count=100)

    items = admin_client.get(f"{API}/medications/refills?lat=41.31&lng=69.26&sort=distance").data
    assert [i["medication"]["name"] for i in items] == ["Amlodipin", "Vitamin"]
    assert items[0]["offers"][0]["price"] == 21000
    assert items[0]["offers"][0]["distance_km"] > 0
    assert items[1]["offers"] == []  # not linked to the catalog

    own = elder_client.get(f"{API}/medications/refills").data
    assert [i["medication"]["name"] for i in own] == ["Vitamin"]


def test_low_stock_notice_points_to_offers(make_family, offer):
    member, client = make_family()["admin"]
    add(client, member, product_id=offer.product_id, stock_count=2)

    notifications.process(morning())

    notice = Notification.objects.get(kind=Notification.Kind.LOW_STOCK)
    assert "Dorixonalarda bor" in notice.body
    assert notice.data["product_id"] == str(offer.product_id)


def test_expiry_is_announced_once_then_once_more_when_passed(make_family):
    member, client = make_family()["admin"]
    today = timezone.localdate()
    add(client, member, name="Sirop", expiry_date=str(today + timedelta(days=10)))
    add(client, member, name="Yangi", expiry_date=str(today + timedelta(days=200)))

    notifications.process(morning())
    notifications.process(morning())
    assert Notification.objects.filter(kind=Notification.Kind.EXPIRY).count() == 1

    Medication.objects.filter(name="Sirop").update(expiry_date=today - timedelta(days=1))
    notifications.process(morning())
    titles = [n.title for n in Notification.objects.filter(kind=Notification.Kind.EXPIRY)]
    assert len(titles) == 2 and "o'tgan" in titles[0]


@pytest.mark.parametrize(
    "code",
    [
        "4780000000002",
        "]d2010478000000000221ABC123\x1d17270500\x1d10LOT7",
        "010478000000000221ABC123\x1d91EE05\x1d92dGVzdA==",
    ],
)
def test_scan_finds_product(make_family, product, code):
    _, client = make_family()["admin"]
    found = client.post(f"{API}/catalog/scan", {"code": code}, format="json")
    assert found.status_code == 200, found.data
    assert found.data["product"]["id"] == product.pk


def test_scan_unknown_and_garbage(make_family, product):
    _, client = make_family()["admin"]
    for code in ("4780000000999", "salom", "01abc"):
        found = client.post(f"{API}/catalog/scan", {"code": code}, format="json")
        assert found.status_code == 200 and found.data["product"] is None
    parsed = parse_code("010478000000000217270200")
    assert parsed["expiry_date"] == date(2027, 2, 28)  # day 00 means the whole month
    assert parse_code("010478000000000217271399")["expiry_date"] is None
