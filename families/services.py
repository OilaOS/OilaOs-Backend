import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.errors import APIError

from .models import Family, Invite, Member

INVITE_TTL = timedelta(hours=72)
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I


def _ensure_free(user):
    if Member.objects.filter(user=user).exists():
        raise APIError("already_in_family", "Siz allaqachon oiladasiz.", 409)


@transaction.atomic
def create_family(user, name, member_name):
    _ensure_free(user)
    family = Family.objects.create(name=name)
    Member.objects.create(family=family, user=user, name=member_name, role=Member.Role.ADMIN)
    return family


def create_invite(family, role, member=None):
    if member is not None and member.user_id:
        raise APIError("member_has_account", "Bu a'zo allaqachon hisobga ulangan.", 409)
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    return Invite.objects.create(
        family=family,
        role=member.role if member else role,
        member=member,
        code=code,
        expires_at=timezone.now() + INVITE_TTL,
    )


@transaction.atomic
def accept_invite(user, code, member_name):
    _ensure_free(user)
    invite = Invite.objects.select_for_update().filter(code=code.upper()).first()
    if invite is None or invite.used_at or invite.expires_at <= timezone.now():
        raise APIError("invite_invalid", "Taklif kodi noto'g'ri yoki eskirgan.")

    member = invite.member
    try:
        if member is None:
            member = Member.objects.create(
                family=invite.family, user=user, name=member_name, role=invite.role
            )
        else:
            if not member.is_active or member.user_id:
                raise APIError("invite_invalid", "Taklif kodi noto'g'ri yoki eskirgan.")
            member.user = user
            member.save(update_fields=["user"])
    except IntegrityError as exc:
        raise APIError("already_in_family", "Siz allaqachon oiladasiz.", 409) from exc

    invite.used_at = timezone.now()
    invite.save(update_fields=["used_at"])
    return member


def ensure_not_last_admin(member):
    others = Member.objects.filter(
        family=member.family_id, role=Member.Role.ADMIN, is_active=True, user__isnull=False
    ).exclude(pk=member.pk)
    if member.role == Member.Role.ADMIN and not others.exists():
        raise APIError("last_admin", "Oilada kamida bitta admin qolishi kerak.", 409)


@transaction.atomic
def remove_member(member):
    ensure_not_last_admin(member)
    Invite.objects.filter(member=member, used_at__isnull=True).delete()
    member.is_active = False
    member.user = None
    member.save(update_fields=["is_active", "user"])
