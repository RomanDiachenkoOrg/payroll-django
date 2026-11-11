from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db.models.signals import post_migrate
from django.dispatch import receiver

from .roles import ADMIN, ALL_ROLES, GROUP_PERMISSIONS, PROJECT_APPS


@receiver(post_migrate)
def ensure_group_permissions(sender, using="default", **kwargs):
    """Create role groups and (re)assign their permissions after every migrate.

    Permissions are created by Django in a post_migrate handler of its own, so
    they cannot be assigned from inside a data migration.
    """
    if sender.label != "payroll":
        return
    from django.contrib.auth.models import Group, Permission

    for role in ALL_ROLES:
        Group.objects.using(using).get_or_create(name=role)

    admin = Group.objects.using(using).get(name=ADMIN)
    admin.permissions.set(
        Permission.objects.using(using).filter(content_type__app_label__in=PROJECT_APPS)
    )
    for role, perms in GROUP_PERMISSIONS.items():
        group = Group.objects.using(using).get(name=role)
        objs = []
        for perm in perms:
            app_label, codename = perm.split(".")
            objs.extend(
                Permission.objects.using(using).filter(
                    content_type__app_label=app_label, codename=codename
                )
            )
        group.permissions.set(objs)


@receiver(user_logged_in)
def log_login(sender, request, user, **kwargs):
    from audit.models import AuditLog

    AuditLog.record(user, AuditLog.Action.LOGIN, user, "Signed in")


@receiver(user_logged_out)
def log_logout(sender, request, user, **kwargs):
    from audit.models import AuditLog

    if user is not None:
        AuditLog.record(user, AuditLog.Action.LOGOUT, user, "Signed out")


@receiver(user_login_failed)
def log_failed_login(sender, credentials, request=None, **kwargs):
    from audit.models import AuditLog

    AuditLog.objects.create(
        user=None,
        action=AuditLog.Action.LOGIN_FAILED,
        entity="User",
        entity_id="",
        details="Failed sign-in for %s" % credentials.get("username", ""),
    )
