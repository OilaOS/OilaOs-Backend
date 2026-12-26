import re

import pytest
from rest_framework.test import APIClient

from accounts import otp
from accounts.models import OTPCode, User

PHONE = "+998901234567"


@pytest.fixture
def sent(monkeypatch):
    messages = []
    monkeypatch.setattr(otp, "send_sms", lambda phone, text: messages.append(text))
    return messages


def _code(messages):
    return re.search(r"\d{6}", messages[-1]).group()


def test_otp_login_then_create_family(db, sent):
    client = APIClient()
    assert client.post("/api/v1/auth/otp/request", {"phone": PHONE}).status_code == 204

    response = client.post("/api/v1/auth/otp/verify", {"phone": PHONE, "code": _code(sent)})
    assert response.status_code == 200
    assert response.data["is_new_user"] is True

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    assert client.get("/api/v1/family").data["error"]["code"] == "no_family"
    created = client.post("/api/v1/family", {"name": "Aliyevlar", "member_name": "Ali"})
    assert created.status_code == 201
    assert created.data["members"][0]["role"] == "admin"


def test_code_is_single_use_and_attempts_are_limited(db, sent):
    client = APIClient()
    client.post("/api/v1/auth/otp/request", {"phone": PHONE})
    wrong = "000000" if _code(sent) != "000000" else "111111"

    for _ in range(otp.MAX_ATTEMPTS):
        response = client.post("/api/v1/auth/otp/verify", {"phone": PHONE, "code": wrong})
        assert response.data["error"]["code"] == "otp_invalid"

    assert OTPCode.objects.get().attempts == otp.MAX_ATTEMPTS
    response = client.post("/api/v1/auth/otp/verify", {"phone": PHONE, "code": _code(sent)})
    assert response.data["error"]["code"] == "otp_attempts"


def test_resend_cooldown(db, sent):
    client = APIClient()
    client.post("/api/v1/auth/otp/request", {"phone": PHONE})
    response = client.post("/api/v1/auth/otp/request", {"phone": PHONE})
    assert response.status_code == 429
    assert response.data["error"]["code"] == "otp_cooldown"


def test_invite_attaches_account_to_existing_member(make_family, db):
    admin = make_family()["admin"][1]
    child = admin.post("/api/v1/family/members", {"name": "Malika", "role": "child"}).data
    invite = admin.post("/api/v1/family/invites", {"member_id": child["id"]}).data

    other = make_family()["admin"][1]
    taken = other.post(
        "/api/v1/family/invites/accept", {"code": invite["code"], "member_name": "X"}
    )
    assert taken.data["error"]["code"] == "already_in_family"

    from accounts.models import User
    from tests.conftest import client_for

    newcomer = client_for(User.objects.create_user(phone=PHONE))
    joined = newcomer.post(
        "/api/v1/family/invites/accept", {"code": invite["code"], "member_name": "ignored"}
    )
    assert joined.status_code == 200
    assert joined.data["me"] == child["id"]


def test_only_admin_manages_and_last_admin_stays(make_family):
    family = make_family("adult")
    adult = family["adult"][1]
    admin_member, admin = family["admin"]

    assert adult.post("/api/v1/family/invites", {"role": "adult"}).status_code == 403
    response = admin.delete(f"/api/v1/family/members/{admin_member.pk}")
    assert response.data["error"]["code"] == "last_admin"


def test_test_code_is_off_unless_configured_and_never_opens_staff(db, settings):
    client = APIClient()
    body = {"phone": PHONE, "code": "123456"}
    assert client.post("/api/v1/auth/otp/verify", body).status_code == 400

    settings.OTP_TEST_CODE = "123456"
    assert client.post("/api/v1/auth/otp/verify", body).status_code == 200

    User.objects.filter(phone=PHONE).update(is_staff=True)
    assert client.post("/api/v1/auth/otp/verify", body).status_code == 400
