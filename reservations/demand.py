"""What people will soon need, and what they could not find. Aggregates only."""

from collections import defaultdict
from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from catalog.models import SearchMiss
from medications.models import Medication
from pharmacies.models import Offer

MIN_GROUP = 10  # smaller numbers could point at particular families
SOON_DAYS = 7
LIMIT = 50


def _rounded(count):
    return count - count % 5  # exact figures would let changes be traced


def demand_for(organization):
    today = timezone.localdate()
    medications = Medication.objects.select_related("product").filter(
        is_active=True,
        member__is_active=True,
        product__is_active=True,
        stock_count__isnull=False,
    )
    families, products = defaultdict(set), {}
    for medication in medications.iterator():
        if medication.end_date and medication.end_date < today:
            continue
        if medication.days_left is not None and medication.days_left <= SOON_DAYS:
            families[medication.product_id].add(medication.family_id)
            products[medication.product_id] = medication.product

    mine = set(
        Offer.objects.filter(branch__organization=organization, in_stock=True).values_list(
            "product_id", flat=True
        )
    )
    upcoming = sorted(
        (
            {"product": products[pk], "families": _rounded(len(ids)), "in_my_offers": pk in mine}
            for pk, ids in families.items()
            if len(ids) >= MIN_GROUP
        ),
        key=lambda item: (-item["families"], item["product"].pk),
    )
    misses = (
        SearchMiss.objects.filter(date__gte=today - timedelta(days=30))
        .values("query")
        .annotate(users=Count("user", distinct=True))
        .filter(users__gte=MIN_GROUP)
        .order_by("-users", "query")[:LIMIT]
    )
    return {
        "upcoming": upcoming[:LIMIT],
        "not_found_searches": [
            {"query": m["query"], "users": _rounded(m["users"])} for m in misses
        ],
    }
