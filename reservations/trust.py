"""How far a branch can be believed, from what happened to people in the last 30 days."""

from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from .models import OfferReport, Reservation

WINDOW = timedelta(days=30)
LOW_TRUST = 50  # such branches are ranked below the others
DISPUTED_AFTER = 2  # different people who did not find this very offer


def _count(queryset, group, person):
    return dict(queryset.values_list(group).annotate(Count(person, distinct=True)))


def branch_trust(branch_ids):
    """0..100. A new branch starts at 80; one complaint cannot sink it."""
    since = timezone.now() - WINDOW
    reservations = Reservation.objects.filter(branch_id__in=branch_ids, updated_at__gte=since)
    good = _count(
        reservations.filter(status=Reservation.Status.COMPLETED), "branch_id", "family_id"
    )
    rejected = _count(
        reservations.filter(status=Reservation.Status.REJECTED), "branch_id", "family_id"
    )
    reported = _count(
        OfferReport.objects.filter(offer__branch_id__in=branch_ids, created_at__gte=since),
        "offer__branch_id",
        "user_id",
    )
    scores = {}
    for pk in branch_ids:
        ok = good.get(pk, 0) + 4
        bad = rejected.get(pk, 0) + reported.get(pk, 0)
        scores[pk] = round(100 * ok / (ok + bad + 1))
    return scores


def disputed_offers(offers):
    """Ids of offers reported since the pharmacy last confirmed them."""
    confirmed = {offer.pk: offer.confirmed_at for offer in offers}
    people = {}
    for offer_id, user_id, created_at in OfferReport.objects.filter(
        offer_id__in=confirmed
    ).values_list("offer_id", "user_id", "created_at"):
        if created_at > confirmed[offer_id]:
            people.setdefault(offer_id, set()).add(user_id)
    return {pk for pk, users in people.items() if len(users) >= DISPUTED_AFTER}
