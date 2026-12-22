from datetime import datetime

from django.db.models import Q, Sum
from django.utils import timezone

from core.errors import APIError
from families.models import Member

from .models import Transaction


def require_finance_access(member):
    if member.role == Member.Role.CHILD:
        raise APIError("forbidden", "Moliya bo'limi siz uchun yopiq.", 403)


def visible_transactions(member):
    require_finance_access(member)
    queryset = Transaction.objects.filter(family=member.family)
    if not member.is_manager:
        queryset = queryset.filter(member=member)
    return queryset


def can_edit(member, transaction):
    if member.role == Member.Role.ADMIN:
        return True
    return member.pk in (transaction.member_id, transaction.created_by_id)


def month_range(month):
    """[start, end) of a calendar month in the project time zone."""
    start = timezone.make_aware(datetime(month.year, month.month, 1))
    year, next_month = divmod(month.month, 12)
    end = timezone.make_aware(datetime(month.year + year, next_month + 1, 1))
    return start, end


def monthly_summary(member, month):
    start, end = month_range(month)
    queryset = visible_transactions(member).filter(occurred_at__gte=start, occurred_at__lt=end)
    expense = Q(type=Transaction.Type.EXPENSE)
    totals = queryset.aggregate(
        income=Sum("amount", filter=Q(type=Transaction.Type.INCOME), default=0),
        expense=Sum("amount", filter=expense, default=0),
    )
    by_category = list(
        queryset.filter(expense)
        .values("category")
        .annotate(total=Sum("amount"))
        .order_by("-total", "category")
    )
    spent = dict(
        queryset.filter(expense).values_list("member_id").annotate(total=Sum("amount")).order_by()
    )
    members = Member.objects.filter(family=member.family).filter(
        Q(is_active=True) | Q(pk__in=spent)
    )
    if not member.is_manager:
        members = members.filter(pk=member.pk)
    return {
        "month": f"{month:%Y-%m}",
        **totals,
        "balance": totals["income"] - totals["expense"],
        "by_category": by_category,
        "by_member": [
            {
                "member_id": m.pk,
                "name": m.name,
                "expense": spent.get(m.pk, 0),
                "monthly_limit": m.monthly_limit,
            }
            for m in members.order_by("id")
        ],
    }
