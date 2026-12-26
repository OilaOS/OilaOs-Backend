import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from core.errors import APIError

from .models import OTPCode, User
from .sms import send_sms

CODE_TTL = timedelta(minutes=3)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_PER_HOUR = 5
MAX_ATTEMPTS = 5


def _hash(phone, code):
    return salted_hmac("accounts.otp", f"{phone}:{code}", algorithm="sha256").hexdigest()


def request_code(phone):
    now = timezone.now()
    recent = OTPCode.objects.filter(phone=phone, created_at__gt=now - timedelta(hours=1))
    if recent.filter(created_at__gt=now - RESEND_COOLDOWN).exists():
        raise APIError("otp_cooldown", "Kodni qayta yuborish uchun biroz kuting.", 429)
    if recent.count() >= MAX_PER_HOUR:
        raise APIError("otp_limit", "Bir soatlik limit tugadi.", 429)

    code = f"{secrets.randbelow(1_000_000):06d}"
    OTPCode.objects.create(phone=phone, code_hash=_hash(phone, code), expires_at=now + CODE_TTL)
    send_sms(phone, f"OilaOS tasdiqlash kodi: {code}")


def verify_code(phone, code):
    """Return (user, is_new_user). Only the latest code for a phone is valid."""
    if not _is_test_code(phone, code):
        _use_sent_code(phone, code)

    user = User.objects.filter(phone=phone).first()
    if user is None:
        return User.objects.create_user(phone=phone), True
    if not user.is_active:
        raise APIError("user_inactive", "Hisob bloklangan.", 403)
    return user, False


def _is_test_code(phone, code):
    """See OTP_TEST_CODE in settings. Staff accounts always need a real code."""
    return (
        bool(settings.OTP_TEST_CODE)
        and constant_time_compare(code, settings.OTP_TEST_CODE)
        and not User.objects.filter(phone=phone, is_staff=True).exists()
    )


def _use_sent_code(phone, code):
    # The error is raised after the atomic block so that the attempt counter is committed.
    with transaction.atomic():
        otp = OTPCode.objects.select_for_update().filter(phone=phone).order_by("-id").first()
        error = None
        if otp is None or otp.used_at or otp.expires_at <= timezone.now():
            error = APIError("otp_expired", "Kod eskirgan, yangisini so'rang.")
        elif otp.attempts >= MAX_ATTEMPTS:
            error = APIError("otp_attempts", "Urinishlar tugadi, yangi kod so'rang.", 429)
        elif not constant_time_compare(otp.code_hash, _hash(phone, code)):
            otp.attempts += 1
            otp.save(update_fields=["attempts"])
            error = APIError("otp_invalid", "Kod noto'g'ri.")
        else:
            otp.used_at = timezone.now()
            otp.save(update_fields=["used_at"])
    if error:
        raise error
