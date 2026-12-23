"""Who is this user inside their pharmacy organization.

Every pharmacy-side view must filter by `current_staff(request).organization`.
"""

from core.errors import APIError

from .models import Branch, Organization, Staff


def current_staff(request):
    staff = Staff.objects.select_related("organization").filter(user=request.user).first()
    if staff is None:
        raise APIError("no_organization", "Siz dorixona xodimi emassiz.", 403)
    return staff


def require_owner(staff):
    if staff.role != Staff.Role.OWNER:
        raise APIError("forbidden", "Bu amal faqat dorixona egasi uchun.", 403)


def require_not_blocked(staff):
    if staff.organization.status == Organization.Status.BLOCKED:
        raise APIError("organization_blocked", "Dorixona bloklangan.", 403)


def own_branch_or_400(organization, branch_id):
    """Resolve a branch id sent by a client, refusing ids from other organizations."""
    branch = Branch.objects.filter(pk=branch_id, organization=organization).first()
    if branch is None:
        raise APIError("branch_not_found", "Bunday filial yo'q.")
    return branch
