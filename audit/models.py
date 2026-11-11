from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    class Action(models.TextChoices):
        CREATE = "CREATE", "Create"
        UPDATE = "UPDATE", "Update"
        DELETE = "DELETE", "Delete"
        LOGIN = "LOGIN", "Login"
        LOGOUT = "LOGOUT", "Logout"
        LOGIN_FAILED = "LOGIN_FAILED", "Login failed"
        SUBMIT = "SUBMIT", "Submit"
        APPROVE = "APPROVE", "Approve"
        REJECT = "REJECT", "Reject"
        CALCULATE = "CALCULATE", "Calculate"
        PAY = "PAY", "Mark paid"
        EXPORT = "EXPORT", "Export"

    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_entries",
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    entity = models.CharField(max_length=50)
    entity_id = models.CharField(max_length=50, blank=True)
    details = models.TextField(blank=True)

    class Meta:
        ordering = ["-timestamp", "-id"]

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M} {self.action} {self.entity}#{self.entity_id}"

    @classmethod
    def record(cls, user, action, obj, details=""):
        if user is not None and not getattr(user, "is_authenticated", False):
            user = None
        return cls.objects.create(
            user=user,
            action=action,
            entity=obj.__class__.__name__,
            entity_id=str(getattr(obj, "pk", "") or ""),
            details=details[:2000],
        )
