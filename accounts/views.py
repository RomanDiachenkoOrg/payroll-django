from django.contrib.auth import views as auth_views
from django.views.generic import ListView

from .forms import EmailAuthenticationForm
from .mixins import AdminRequiredMixin
from .models import User


class LoginView(auth_views.LoginView):
    template_name = "registration/login.html"
    authentication_form = EmailAuthenticationForm
    redirect_authenticated_user = True


class LogoutView(auth_views.LogoutView):
    pass


class UserListView(AdminRequiredMixin, ListView):
    model = User
    template_name = "accounts/user_list.html"
    context_object_name = "users"
    paginate_by = 25

    def get_queryset(self):
        return User.objects.prefetch_related("groups").select_related("employee")
