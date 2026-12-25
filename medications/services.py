from datetime import datetime

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.errors import APIError
from pharmacies.services import public_offers

from .models import DoseLog, Medication


def visible_medications(member):
    """Managers see the whole family's medicines; everyone else only their own."""
    # A removed member's medicines stay in the database but drop out of every schedule.
    queryset = Medication.objects.select_related("product").filter(
        family=member.family, is_active=True, member__is_active=True
    )
    if not member.is_manager:
        queryset = queryset.filter(member=member)
    return queryset.order_by("id")


def offers_for(medication, location=None, sort="price"):
    """Pharmacy offers for a linked medicine; the pharmacy never learns who asked."""
    if medication.product is None or not medication.product.is_active:
        return []
    return public_offers(medication.product, location, sort)


def refills(member, location=None, sort="price", limit=3):
    """Medicines that are running out, each with the best places to buy it."""
    today = timezone.localdate()
    return [
        {"medication": m, "offers": offers_for(m, location, sort)[:limit]}
        for m in visible_medications(member)
        if m.is_low_stock and (m.end_date is None or m.end_date >= today)
    ]


def daily_schedule(member, date, member_id=None):
    medications = visible_medications(member).filter(start_date__lte=date)
    if member_id is not None:
        medications = medications.filter(member_id=member_id)
    medications = [m for m in medications if m.end_date is None or m.end_date >= date]

    logs = {
        (log.medication_id, log.time): log
        for log in DoseLog.objects.filter(medication__in=medications, date=date)
    }
    now = timezone.localtime()
    doses = []
    for medication in medications:
        for time in medication.times:
            log = logs.get((medication.pk, time))
            if log:
                state = log.status
            else:
                due = timezone.make_aware(
                    datetime.combine(date, datetime.strptime(time, "%H:%M").time())
                )
                state = "overdue" if due < now else "pending"
            doses.append(
                {
                    "medication_id": medication.pk,
                    "member_id": medication.member_id,
                    "name": medication.name,
                    "dosage": medication.dosage,
                    "meal_relation": medication.meal_relation,
                    "date": date,
                    "time": time,
                    "status": state,
                    "log_id": log.pk if log else None,
                }
            )
    return sorted(doses, key=lambda dose: (dose["time"], dose["medication_id"]))


@transaction.atomic
def log_dose(member, medication, date, time, status):
    if time not in medication.times:
        raise APIError("unknown_dose_time", "Bu dori jadvalida bunday vaqt yo'q.")
    if date > timezone.localdate():
        raise APIError("future_dose", "Kelajakdagi dozani belgilab bo'lmaydi.")
    if date < medication.start_date or (medication.end_date and date > medication.end_date):
        raise APIError("dose_out_of_course", "Bu sana dori kursiga kirmaydi.")

    medication = Medication.objects.select_for_update().get(pk=medication.pk)
    deducted = 0
    if status == DoseLog.Status.TAKEN and medication.stock_count is not None:
        deducted = min(medication.units_per_dose, medication.stock_count)

    try:
        with transaction.atomic():
            log = DoseLog.objects.create(
                medication=medication,
                date=date,
                time=time,
                status=status,
                marked_by=member,
                units_deducted=deducted,
            )
    except IntegrityError as exc:
        existing = DoseLog.objects.select_related("marked_by").get(
            medication=medication, date=date, time=time
        )
        raise APIError(
            "dose_already_logged",
            "Bu doza allaqachon belgilangan.",
            409,
            details={
                "log_id": existing.pk,
                "status": existing.status,
                "marked_by": existing.marked_by.name,
                "marked_at": timezone.localtime(existing.created_at).isoformat(),
            },
        ) from exc

    if deducted:
        medication.stock_count -= deducted
        medication.save(update_fields=["stock_count"])
    return log


@transaction.atomic
def undo_dose(log):
    medication = Medication.objects.select_for_update().get(pk=log.medication_id)
    deleted, _ = DoseLog.objects.filter(pk=log.pk).delete()
    if deleted and log.units_deducted and medication.stock_count is not None:
        medication.stock_count += log.units_deducted
        medication.save(update_fields=["stock_count"])
