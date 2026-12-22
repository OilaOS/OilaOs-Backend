import uuid

from django.utils import timezone


def _add_medication(client, member, **extra):
    data = {"member_id": member.pk, "name": "Losartan", "times": ["19:00", "08:00"], **extra}
    return client.post("/api/v1/medications", data, format="json")


def test_double_dose_is_refused_and_undo_restores_stock(make_family):
    family = make_family("elder")
    elder_member, elder = family["elder"]
    medication = _add_medication(family["admin"][1], elder_member, stock_count=10).data
    url = f"/api/v1/medications/{medication['id']}"
    dose = {"date": str(timezone.localdate()), "time": "08:00", "status": "taken"}

    first = elder.post(f"{url}/doses", dose)
    assert first.status_code == 201
    second = family["admin"][1].post(f"{url}/doses", dose)
    assert second.status_code == 409
    assert second.data["error"]["details"]["marked_by"] == "elder"
    assert elder.get(url).data["stock_count"] == 9

    assert elder.delete(f"{url}/doses/{first.data['id']}").status_code == 204
    assert elder.get(url).data["stock_count"] == 10
    schedule = elder.get("/api/v1/medications/schedule").data
    assert [d["time"] for d in schedule] == ["08:00", "19:00"]


def test_medicines_are_private_between_families_and_limited_roles(make_family):
    family = make_family("child", "elder")
    admin_member, admin = family["admin"]
    medication = _add_medication(admin, admin_member).data
    url = f"/api/v1/medications/{medication['id']}"

    assert family["child"][1].get(url).status_code == 404
    assert family["elder"][1].get(url).status_code == 404
    stranger = make_family()["admin"][1]
    assert stranger.get(url).status_code == 404
    assert _add_medication(stranger, admin_member).status_code == 400


def test_removed_members_medicines_leave_the_schedule(make_family):
    family = make_family("adult")
    adult_member = family["adult"][0]
    admin = family["admin"][1]
    _add_medication(admin, adult_member)

    admin.delete(f"/api/v1/family/members/{adult_member.pk}")

    assert admin.get("/api/v1/medications/schedule").data == []


def test_finance_visibility_summary_and_idempotency(make_family):
    family = make_family("elder", "child")
    admin = family["admin"][1]
    elder_member, elder = family["elder"]
    url = "/api/v1/finance/transactions"
    spend = {"type": "expense", "amount": 285000, "category": "food"}
    own = {**spend, "amount": 15000, "client_id": str(uuid.uuid4())}

    assert admin.post(url, spend).status_code == 201
    created = elder.post(url, own)
    assert created.status_code == 201
    retried = elder.post(url, own)
    assert (retried.status_code, retried.data["id"]) == (200, created.data["id"])

    assert elder.get(url).data["count"] == 1
    assert admin.get(url).data["count"] == 2
    assert family["child"][1].get(url).status_code == 403

    summary = admin.get("/api/v1/finance/summary").data
    assert summary["expense"] == 300000
    by_member = {row["member_id"]: row["expense"] for row in summary["by_member"]}
    assert by_member[elder_member.pk] == 15000


def test_elder_cannot_record_for_others_or_touch_their_records(make_family):
    family = make_family("elder")
    admin_member, admin = family["admin"]
    elder = family["elder"][1]
    url = "/api/v1/finance/transactions"
    spend = {"type": "expense", "amount": 1000, "category": "other"}

    record = admin.post(url, spend).data
    assert elder.post(url, {**spend, "member_id": admin_member.pk}).status_code == 403
    assert elder.delete(f"{url}/{record['id']}").status_code == 404
