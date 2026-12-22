"""The single place that answers "who is this user inside their family".

Every family-scoped view must filter its queryset by `current_member(request).family`.
"""

from core.errors import APIError

from .models import Member


def current_member(request):
    member = (
        Member.objects.select_related("family").filter(user=request.user, is_active=True).first()
    )
    if member is None:
        raise APIError("no_family", "Siz hali oilaga qo'shilmagansiz.", 403)
    return member


def require_admin(member):
    if member.role != Member.Role.ADMIN:
        raise APIError("forbidden", "Bu amal faqat oila admini uchun.", 403)


def family_member_or_400(family, member_id):
    """Resolve a member id sent by a client, refusing ids from other families."""
    member = Member.objects.filter(pk=member_id, family=family, is_active=True).first()
    if member is None:
        raise APIError("member_not_found", "Bunday oila a'zosi yo'q.")
    return member
