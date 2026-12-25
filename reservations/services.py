import secrets
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.errors import APIError
from families.models import Member
from medications.services import visible_medications
from notifications.models import Notification
from pharmacies.models import Offer
from pharmacies.services import public_offers

from .models import OfferReport, Reservation

HOLD_FOR = timedelta(hours=24)  # to confirm, and then again to pick up
MAX_ACTIVE_PER_FAMILY = 5
Status = Reservation.Status


def public_offer_or_404(offer_id):
    """The offer only if users can see it right now."""
    offer = Offer.objects.select_related("product").filter(pk=offer_id).first()
    visible = public_offers(offer.product) if offer and offer.product.is_active else []
    for candidate in visible:
        if candidate.pk == offer_id:
            return candidate
    raise APIError("offer_not_available", "Bu taklif hozir mavjud emas.", 404)


def expire_stale():
    now = timezone.now()
    Reservation.objects.filter(status__in=Reservation.ACTIVE, expires_at__lt=now).update(
        status=Status.EXPIRED, updated_at=now
    )


def visible_reservations(member):
    """Managers see the family's; others what they made or what is meant for them."""
    expire_stale()
    queryset = Reservation.objects.select_related("product", "branch__organization").filter(
        family=member.family
    )
    if not member.is_manager:
        queryset = queryset.filter(Q(member=member) | Q(medication__member=member))
    return queryset


@transaction.atomic
def reserve(member, offer_id, quantity=1, medication_id=None):
    if member.role == Member.Role.CHILD:
        raise APIError("forbidden", "Band qilish uchun ruxsat yo'q.", 403)
    offer = public_offer_or_404(offer_id)
    medication = None
    if medication_id is not None:
        medication = visible_medications(member).filter(pk=medication_id).first()
        if medication is None:
            raise APIError("medication_not_found", "Bunday dori yo'q.")
    stock = offer.quantity
    if stock is not None and quantity > stock:
        raise APIError("not_enough_stock", "Dorixonada buncha dori yo'q.", 409)

    expire_stale()
    # Lock the family so that two phones cannot both pass the limit.
    type(member.family).objects.select_for_update().get(pk=member.family_id)
    active = Reservation.objects.filter(family=member.family, status__in=Reservation.ACTIVE)
    if active.filter(branch=offer.branch, product=offer.product).exists():
        raise APIError("already_reserved", "Bu dori shu filialda allaqachon band qilingan.", 409)
    if active.count() >= MAX_ACTIVE_PER_FAMILY:
        raise APIError("too_many_reservations", "Faol band qilishlar soni juda ko'p.", 409)

    taken = set(
        Reservation.objects.filter(branch=offer.branch, status__in=Reservation.ACTIVE).values_list(
            "code", flat=True
        )
    )
    code = f"{secrets.randbelow(1_000_000):06d}"
    while code in taken:
        code = f"{secrets.randbelow(1_000_000):06d}"

    return Reservation.objects.create(
        family=member.family,
        member=member,
        medication=medication,
        branch=offer.branch,
        product=offer.product,
        quantity=quantity,
        price=offer.price,
        code=code,
        expires_at=timezone.now() + HOLD_FOR,
    )


def _move(pk, allowed_from, status):
    expire_stale()
    reservation = Reservation.objects.select_for_update().get(pk=pk)
    if reservation.status not in allowed_from:
        raise APIError(
            "invalid_status",
            "Bu holatdagi band qilishni o'zgartirib bo'lmaydi.",
            409,
            details={"status": reservation.status},
        )
    reservation.status = status
    if status == Status.CONFIRMED:
        reservation.expires_at = timezone.now() + HOLD_FOR
    reservation.save(update_fields=["status", "expires_at", "updated_at"])
    return reservation


@transaction.atomic
def cancel(reservation):
    return _move(reservation.pk, Reservation.ACTIVE, Status.CANCELLED)


@transaction.atomic
def confirm(reservation):
    moved = _move(reservation.pk, [Status.PENDING], Status.CONFIRMED)
    _tell_family(moved, "Dori band qilindi", f"Olib ketish kodi: {moved.code}.")
    return moved


@transaction.atomic
def reject(reservation):
    moved = _move(reservation.pk, Reservation.ACTIVE, Status.REJECTED)
    _tell_family(moved, "Band qilish rad etildi", "Boshqa dorixonani tanlang.")
    return moved


@transaction.atomic
def complete(reservation):
    return _move(reservation.pk, [Status.CONFIRMED], Status.COMPLETED)


def _tell_family(reservation, title, text):
    """The one who reserved, and the one the medicine is for."""
    recipients = {reservation.member}
    if reservation.medication and reservation.medication.member.user_id:
        recipients.add(reservation.medication.member)
    for member in recipients:
        if not member.is_active:
            continue
        Notification.objects.get_or_create(
            dedupe_key=f"reservation:{reservation.pk}:{reservation.status}:{member.pk}",
            defaults={
                "member": member,
                "kind": Notification.Kind.RESERVATION,
                "title": title,
                "body": f"{reservation.product.label}. {text}"[:300],
                "data": {
                    "type": Notification.Kind.RESERVATION.value,
                    "reservation_id": str(reservation.pk),
                },
            },
        )


@transaction.atomic
def report_not_found(user, offer_id):
    offer = public_offer_or_404(offer_id)
    day_ago = timezone.now() - timedelta(days=1)
    if not OfferReport.objects.filter(offer=offer, user=user, created_at__gt=day_ago).exists():
        OfferReport.objects.create(offer=offer, user=user)
