from datetime import timedelta

from conftest import client_for
from django.utils import timezone

from accounts.models import User
from catalog.models import SearchMiss
from medications.models import Medication
from notifications.models import Notification
from pharmacies.models import ApiKey, Offer, Organization, Staff
from reservations.models import Reservation
from reservations.trust import branch_trust

API = "/api/v1"


def new_user(number):
    return User.objects.create_user(phone=f"+99897{number:07d}")


def pharmacist(offer, number=1):
    user = new_user(number)
    Staff.objects.create(user=user, organization=offer.branch.organization, role=Staff.Role.OWNER)
    return client_for(user)


def reserve(client, offer, **data):
    return client.post(f"{API}/reservations", {"offer_id": offer.pk, **data}, format="json")


def offers_of(client, offer):
    return client.get(f"{API}/catalog/products/{offer.product_id}/offers").data["results"]


def test_child_reserves_for_parent_and_pharmacy_learns_nothing(make_family, offer):
    family = make_family("elder", "child")
    admin, admin_client = family["admin"]
    elder, elder_client = family["elder"]
    medication = admin_client.post(
        f"{API}/medications",
        {"member_id": elder.pk, "product_id": offer.product_id, "times": ["08:00"]},
        format="json",
    ).data

    assert reserve(family["child"][1], offer).status_code == 403
    made = reserve(admin_client, offer, medication_id=medication["id"], quantity=2)
    assert made.status_code == 201, made.data
    assert made.data["total"] == 42000
    assert reserve(admin_client, offer).data["error"]["code"] == "already_reserved"
    # The parent the medicine is for sees the code too.
    assert elder_client.get(f"{API}/reservations").data["results"][0]["code"] == made.data["code"]

    staff = pharmacist(offer)
    listed = staff.get(f"{API}/pharmacy/reservations?code={made.data['code']}").data["results"]
    assert set(listed[0]) == {
        "id",
        "code",
        "status",
        "quantity",
        "price",
        "total",
        "product",
        "branch_id",
        "created_at",
        "expires_at",
    }
    url = f"{API}/pharmacy/reservations/{made.data['id']}"
    assert staff.post(f"{url}/complete").status_code == 409  # not confirmed yet
    assert staff.post(f"{url}/confirm").data["status"] == "confirmed"
    notified = Notification.objects.filter(kind=Notification.Kind.RESERVATION)
    assert {n.member_id for n in notified} == {admin.pk, elder.pk}
    assert staff.post(f"{url}/complete").data["status"] == "completed"


def test_reservations_stay_inside_their_family_and_pharmacy(make_family, offer):
    made = reserve(make_family()["admin"][1], offer).data
    stranger = make_family()["admin"][1]
    assert stranger.get(f"{API}/reservations").data["count"] == 0
    assert stranger.post(f"{API}/reservations/{made['id']}/cancel").status_code == 404

    other = Organization.objects.create(
        name="Boshqa",
        tin="987654321",
        license_number="B",
        license_expires=timezone.localdate(),
    )
    user = new_user(2)
    Staff.objects.create(user=user, organization=other, role=Staff.Role.OWNER)
    url = f"{API}/pharmacy/reservations/{made['id']}/confirm"
    assert client_for(user).post(url).status_code == 404


def test_unanswered_reservation_expires(make_family, offer):
    client = make_family()["admin"][1]
    made = reserve(client, offer).data
    Reservation.objects.update(expires_at=timezone.now() - timedelta(minutes=1))

    assert client.get(f"{API}/reservations").data["results"][0]["status"] == "expired"
    response = pharmacist(offer).post(f"{API}/pharmacy/reservations/{made['id']}/confirm")
    assert response.data["error"]["code"] == "invalid_status"


def test_only_public_offers_can_be_reserved(make_family, offer):
    client = make_family()["admin"][1]
    Organization.objects.update(status=Organization.Status.PENDING)
    assert reserve(client, offer).data["error"]["code"] == "offer_not_available"


def test_not_found_reports_lower_trust_only_when_people_differ(make_family, offer):
    clients = [make_family()["admin"][1] for _ in range(4)]
    url = f"{API}/catalog/offers/{offer.pk}/not-found"
    for _ in range(3):
        assert clients[0].post(url).status_code == 204
    assert branch_trust([offer.branch_id])[offer.branch_id] == 67
    assert offers_of(clients[0], offer)[0]["is_disputed"] is False

    for client in clients[1:]:
        client.post(url)
    shown = offers_of(clients[0], offer)[0]
    assert shown["is_disputed"] is True and shown["trust_score"] == 44


def test_demand_is_shown_only_for_large_groups(make_family, offer):
    staff = pharmacist(offer)
    members = [make_family()["admin"] for _ in range(11)]

    def need(pairs):
        for member, client in pairs:
            Medication.objects.create(
                family=member.family,
                member=member,
                name="x",
                product_id=offer.product_id,
                times=["08:00"],
                stock_count=2,
                start_date=timezone.localdate(),
            )
            client.get(f"{API}/catalog/products", {"q": "yoqdori"})

    need(members[:9])
    report = staff.get(f"{API}/pharmacy/demand").data
    assert report == {"upcoming": [], "not_found_searches": []}

    need(members[9:])
    report = staff.get(f"{API}/pharmacy/demand").data
    assert report["upcoming"][0]["families"] == 10
    assert report["upcoming"][0]["in_my_offers"] is True
    assert report["not_found_searches"] == [{"query": "ioqdori", "users": 10}]
    assert SearchMiss.objects.count() == 11

    Organization.objects.update(status=Organization.Status.PENDING)
    assert staff.get(f"{API}/pharmacy/demand").data["error"]["code"] == "not_approved"


def sync(key, offer, items, **extra):
    from rest_framework.test import APIClient

    return APIClient().post(
        f"{API}/pharmacy/sync/prices",
        {"branch_id": offer.branch_id, "items": items, **extra},
        format="json",
        headers={"authorization": f"Api-Key {key}"},
    )


def test_pharmacy_system_syncs_prices_with_api_key(offer):
    staff = pharmacist(offer)
    created = staff.post(f"{API}/pharmacy/api-keys", {"name": "1C"}, format="json")
    assert created.status_code == 201, created.data
    key = created.data["key"]
    assert not ApiKey.objects.filter(key_hash=key).exists()
    assert "key" not in staff.get(f"{API}/pharmacy/api-keys").data["results"][0]

    done = sync(key, offer, [{"barcode": "4780000000002", "price": 19000, "quantity": 7}])
    assert done.status_code == 200, done.data
    assert (done.data["source"], done.data["status"]) == ("api", "applied")
    assert Offer.objects.get(pk=offer.pk).price == 19000

    # An unknown name changes nothing in a partial update, and can be matched afterwards.
    partial = sync(key, offer, [{"name": "Noma'lum", "code": "K1", "price": 5}]).data
    assert Offer.objects.get(pk=offer.pk).in_stock
    row = staff.get(f"{API}/pharmacy/imports/{partial['id']}/rows").data["results"][0]
    matched = staff.post(
        f"{API}/pharmacy/imports/{partial['id']}/rows/{row['id']}/match",
        {"product_id": offer.product_id},
        format="json",
    )
    assert matched.data["status"] == "matched", matched.data
    assert sync(key, offer, [{"code": "K1", "price": 18000}]).data["summary"]["matched"] == 1

    staff.delete(f"{API}/pharmacy/api-keys/{created.data['id']}")
    assert sync(key, offer, [{"code": "K1", "price": 1}]).status_code == 401


def test_full_sync_guards_against_mass_removal(offer):
    key = pharmacist(offer).post(f"{API}/pharmacy/api-keys", {"name": "1C"}).data["key"]
    other = offer.product.__class__.objects.create(name="Boshqa dori")
    third = offer.product.__class__.objects.create(name="Uchinchi dori")
    Offer.objects.create(branch=offer.branch, product=other, price=1)

    refused = sync(key, offer, [{"name": third.label, "price": 100}], full=True)
    assert refused.data["error"]["code"] == "too_many_removals"
    assert Offer.objects.count() == 2  # nothing was saved

    sync(key, offer, [{"name": third.label, "price": 100}], full=True, confirm_removals=True)
    assert Offer.objects.filter(in_stock=True).count() == 1
    assert sync("oila_wrong", offer, [{"code": "a", "price": 1}]).status_code == 401
