from django.conf import settings
from django.db import models


class Family(models.Model):
    name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)


class Member(models.Model):
    """A person in a family. `user` is empty for people without an account (e.g. a child).

    Removal deactivates the row and detaches the account, so history keeps its owner.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        ADULT = "adult", "To'liq huquqli"
        ELDER = "elder", "70+ rejim"
        CHILD = "child", "Bola"

    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name="members")
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="membership",
    )
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=10, choices=Role)
    monthly_limit = models.PositiveBigIntegerField(null=True, blank=True)  # so'm
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def is_manager(self):
        """Admins and adults see and manage the whole family's medicines and money."""
        return self.role in (self.Role.ADMIN, self.Role.ADULT)


class Invite(models.Model):
    family = models.ForeignKey(Family, on_delete=models.CASCADE, related_name="invites")
    code = models.CharField(max_length=8, unique=True)
    role = models.CharField(max_length=10, choices=Member.Role)
    # Set when the invite attaches an account to an already existing member.
    member = models.ForeignKey(Member, null=True, blank=True, on_delete=models.CASCADE)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
