from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from .roles import ADMIN, EMPLOYEE, MANAGER


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Superuser must have is_staff=True and is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Login account. Users sign in with their e-mail address."""

    username = None
    email = models.EmailField("email address", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        ordering = ["email"]

    def __str__(self):
        return self.email

    @property
    def role(self):
        if self.is_superuser:
            return ADMIN
        names = {g.name for g in self.groups.all()}
        for role in (ADMIN, MANAGER, EMPLOYEE):
            if role in names:
                return role
        return ""

    @property
    def is_admin(self):
        return self.role == ADMIN

    @property
    def is_manager(self):
        return self.role == MANAGER

    @property
    def employee_profile(self):
        return getattr(self, "employee", None)

    @property
    def managed_department(self):
        """Department a manager is responsible for (their own department)."""
        if self.role != MANAGER:
            return None
        profile = self.employee_profile
        return profile.department if profile else None
