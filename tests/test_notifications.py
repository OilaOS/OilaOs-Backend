from datetime import datetime, time, timedelta

import pytest
from django.utils import timezone

from medications.models import DoseLog, Medication
from notifications import push, services
from notifications.models import Device, Notification

NOON = time(12, 0)


def at(minutes=0):
    noon = timezone.make_aware(datetime.combine(timezone.localdate(), NOON))
    return noon + timedelta(minutes=minutes)


def medication_for(member, **extra):
    medication = Medication.objects.create(
        family=member.family,
        member=member,
        name="Losartan",
        times=["12:00"],
        start_date=timezone.localdate() - timedelta(days=1),
        **extra,
    )
    Medication.objects.filter(pk=medication.pk).update(created_at=at(-60 * 24))
    return medication


def sent_to(member):
    return sorted(Notification.objects.filter(member=member).values_list("kind", flat=True))


@pytest.fixture
def pushes(monkeypatch):
    log = []

    class Backend:
        def send(self, device, title, body, data):
            if device.token == "dead":
                raise push.DeviceGone
            log.append((device.token, data["type"]))

    monkeypatch.setattr(services, "get_backend", lambda: Backend())
    return log


def test_reminder_then_repeat_then_family_is_told_once_each(make_family, pushes):
    family = make_family("elder")
    admin, elder = family["admin"][0], family["elder"][0]
    medication_for(elder)
    Device.objects.create(user=elder.user, token="t1", token_type="fid", platform="ios")

    for minute in (-1, 0, 1, 10, 11, 15, 16, 40):
        services.process(at(minute))

    assert sent_to(elder) == ["dose_reminder", "dose_repeat"]
    assert sent_to(admin) == ["dose_missed"]
    assert pushes == [("t1", "dose_reminder"), ("t1", "dose_repeat")]


def test_logged_dose_is_silent(make_family, pushes):
    member = make_family("elder")["elder"][0]
    medication = medication_for(member)
    DoseLog.objects.create(
        medication=medication,
        date=timezone.localdate(),
        time="12:00",
        status="taken",
        marked_by=member,
    )

    services.process(at(20))

    assert not Notification.objects.exists()


def test_stale_doses_and_muted_escalation(make_family, pushes):
    family = make_family("elder")
    admin, elder = family["admin"][0], family["elder"][0]
    medication_for(elder, notify_family=False)

    services.process(at(90))
    assert not Notification.objects.exists()

    services.process(at(20))
    assert sent_to(admin) == []


def test_member_without_account_is_looked_after_by_managers(make_family, pushes):
    family = make_family()
    admin_member, admin = family["admin"]
    child = admin.post("/api/v1/family/members", {"name": "Malika", "role": "child"}).data
    medication_for(admin_member.family.members.get(pk=child["id"]))

    services.process(at(0))

    assert sent_to(admin_member) == ["dose_reminder"]


def test_low_stock_is_reported_once_a_day(make_family, pushes):
    member = make_family()["admin"][0]
    medication_for(member, stock_count=2)

    services.process(at(-120))
    services.process(at(-60))

    assert sent_to(member) == ["low_stock"]


def test_dead_device_is_forgotten_and_list_is_private(make_family, pushes):
    family = make_family("elder", "child")
    member, client = family["elder"]
    medication_for(member)
    client.post("/api/v1/devices", {"token": "dead", "token_type": "token", "platform": "web"})

    services.process(at(0))

    assert not Device.objects.exists()
    listed = client.get("/api/v1/notifications?unread=true").data
    assert listed["count"] == 1
    url = f"/api/v1/notifications/{listed['results'][0]['id']}/read"
    assert family["child"][1].post(url).status_code == 404
    assert client.post(url).status_code == 204
    assert client.get("/api/v1/notifications?unread=true").data["count"] == 0
