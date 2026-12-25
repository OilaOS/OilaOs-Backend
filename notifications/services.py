"""What to notify, to whom, and when. Run by `manage.py run_scheduler`."""

import logging
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from catalog.models import SearchMiss
from families.models import Member
from medications.models import DoseLog, Medication
from medications.services import offers_for
from reservations.services import expire_stale

from .models import Device, Notification
from .push import DeviceGone, get_backend

logger = logging.getLogger(__name__)

REPEAT_AFTER = timedelta(minutes=10)
ESCALATE_AFTER = timedelta(minutes=15)
# A reminder older than this is noise: after scheduler downtime nothing stale is sent.
STALE_AFTER = timedelta(minutes=60)
DAILY_FROM = time(9, 0)  # stock and expiry notices do not wake anyone up
EXPIRY_WARNING = timedelta(days=30)
SEARCH_MISS_KEPT = timedelta(days=30)


def process(now=None):
    now = timezone.localtime(now)
    expire_stale()
    SearchMiss.objects.filter(date__lt=now.date() - SEARCH_MISS_KEPT).delete()
    _create_dose_notifications(now)
    _create_cabinet_notifications(now)
    deliver_pending(now)


def _active_medications(date):
    medications = Medication.objects.filter(
        is_active=True, member__is_active=True, start_date__lte=date
    ).select_related("member")
    return [m for m in medications if m.end_date is None or m.end_date >= date]


def _managers(medication):
    """Family members with an account who look after others, except the patient."""
    return Member.objects.filter(
        family=medication.family_id,
        role__in=[Member.Role.ADMIN, Member.Role.ADULT],
        is_active=True,
        user__isnull=False,
    ).exclude(pk=medication.member_id)


def _notify(now, member, kind, event, title, body, data):
    Notification.objects.get_or_create(
        dedupe_key=f"{event}:{kind}:{member.pk}",
        defaults={
            "member": member,
            "kind": kind,
            "title": title[:150],
            "body": body[:300],
            "data": {"type": kind, **{key: str(value) for key, value in data.items()}},
            "created_at": now,
        },
    )


def _create_dose_notifications(now):
    # Yesterday too, so that a 23:55 dose is still followed up after midnight.
    for date in (now.date() - timedelta(days=1), now.date()):
        medications = _active_medications(date)
        logged = set(
            DoseLog.objects.filter(medication__in=medications, date=date).values_list(
                "medication_id", "time"
            )
        )
        for medication in medications:
            for dose_time in medication.times:
                due = timezone.make_aware(
                    datetime.combine(date, datetime.strptime(dose_time, "%H:%M").time())
                )
                age = now - due
                if (
                    (medication.pk, dose_time) in logged
                    or not timedelta(0) <= age <= STALE_AFTER
                    or due < medication.created_at  # added after this dose had passed
                ):
                    continue
                _notify_dose(now, medication, date, dose_time, age)


def _notify_dose(now, medication, date, dose_time, age):
    patient = medication.member
    label = f"{medication.name} {medication.dosage}".strip()
    event = f"dose:{medication.pk}:{date}:{dose_time}"
    data = {"medication_id": medication.pk, "date": date, "time": dose_time}

    if patient.user_id:
        if age < REPEAT_AFTER:
            kind, title = Notification.Kind.REMINDER, "Dori ichish vaqti"
        else:
            kind, title = Notification.Kind.REPEAT, "Dorini ichdingizmi?"
        _notify(now, patient, kind, event, title, f"{label}, {dose_time}", data)
    else:  # no account (e.g. a child): whoever looks after them is reminded instead
        for manager in _managers(medication):
            _notify(
                now,
                manager,
                Notification.Kind.REMINDER,
                event,
                f"{patient.name}: dori vaqti",
                f"{label}, {dose_time}",
                data,
            )

    if medication.notify_family and age >= ESCALATE_AFTER:
        for manager in _managers(medication):
            _notify(
                now,
                manager,
                Notification.Kind.ESCALATION,
                event,
                f"{patient.name}: doza belgilanmadi",
                f"{label}, {dose_time} dagi doza hali belgilanmagan.",
                data,
            )


def _create_cabinet_notifications(now):
    """Medicines at home: running out, or close to their expiry date."""
    if now.time() < DAILY_FROM:
        return
    today = now.date()
    for medication in _active_medications(today):
        recipients = list(_managers(medication))
        if medication.member.user_id:
            recipients.append(medication.member)
        if medication.is_low_stock:
            _notify_low_stock(now, medication, recipients)
        if medication.expiry_date and medication.expiry_date - today <= EXPIRY_WARNING:
            _notify_expiry(now, medication, recipients)


def _notify_low_stock(now, medication, recipients):
    body = f"{medication.name}: {medication.stock_count} dona qoldi."
    data = {"medication_id": medication.pk}
    # No price in the text: the server does not know where the family is.
    if offers_for(medication):
        body += " Dorixonalarda bor, narxlarni ko'ring."
        data["product_id"] = medication.product_id
    for member in recipients:
        _notify(
            now,
            member,
            Notification.Kind.LOW_STOCK,
            f"stock:{medication.pk}:{now.date()}",
            f"{medication.member.name}: dori tugayapti",
            body,
            data,
        )


def _notify_expiry(now, medication, recipients):
    """Once when the date is near and once after it has passed."""
    expired = medication.expiry_date < now.date()
    state = "o'tgan" if expired else "tugayapti"
    for member in recipients:
        _notify(
            now,
            member,
            Notification.Kind.EXPIRY,
            f"{'expired' if expired else 'expiry'}:{medication.pk}:{medication.expiry_date}",
            f"{medication.member.name}: dori muddati {state}",
            f"{medication.name}: yaroqlilik muddati {medication.expiry_date:%d.%m.%Y}.",
            {"medication_id": medication.pk},
        )


def deliver_pending(now):
    pending = Notification.objects.filter(sent_at__isnull=True, created_at__gte=now - STALE_AFTER)
    for pk in list(pending.values_list("pk", flat=True)):
        with transaction.atomic():
            # skip_locked keeps a second scheduler from sending the same row (PostgreSQL).
            notification = (
                Notification.objects.select_for_update(skip_locked=True, of=("self",))
                .select_related("member")
                .filter(pk=pk, sent_at__isnull=True)
                .first()
            )
            if notification and _send(notification):
                notification.sent_at = now
                notification.save(update_fields=["sent_at"])


def _send(notification):
    """False means "try again on the next tick"."""
    user_id = notification.member.user_id
    devices = list(Device.objects.filter(user_id=user_id)) if user_id else []
    failed = delivered = 0
    for device in devices:
        try:
            get_backend().send(
                device,
                notification.title,
                notification.body,
                {**notification.data, "notification_id": str(notification.pk)},
            )
            delivered += 1
        except DeviceGone:
            device.delete()
        except Exception:
            logger.exception("Push failed for device %s", device.pk)
            failed += 1
    return delivered > 0 or failed == 0
