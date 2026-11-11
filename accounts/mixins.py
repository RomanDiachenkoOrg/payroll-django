from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

from .roles import ADMIN, MANAGER


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Restrict a view to a set of roles (see accounts.roles)."""

    allowed_roles = (ADMIN,)

    def test_func(self):
        return self.request.user.role in self.allowed_roles


class AdminRequiredMixin(RoleRequiredMixin):
    allowed_roles = (ADMIN,)


class ManagerOrAdminMixin(RoleRequiredMixin):
    allowed_roles = (ADMIN, MANAGER)
