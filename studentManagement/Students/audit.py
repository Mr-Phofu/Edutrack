"""
Append-only audit logging. Views call log_action(); login/logout are hooked
with Django's auth signals so every successful sign-in and sign-out is recorded.
"""

from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.dispatch import receiver

from .models import AuditLog, User
from .viewhelpers import client_ip


def _target_id_for(target):
    if isinstance(target, User):
        return target.username
    return str(getattr(target, "pk", "") or "")


def log_action(request, action, target=None, details="", target_type="", target_id="", actor=None):
    """
    Write one audit row. Never update or delete existing rows.
    target_type / target_id are taken from target when that is passed.
    """
    if actor is None and request is not None:
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            actor = user
    if actor is not None and not getattr(actor, "pk", None):
        actor = None

    if target is not None:
        target_type = target_type or target.__class__.__name__
        if not target_id:
            target_id = _target_id_for(target)

    AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target_type or "",
        target_id=str(target_id or ""),
        details=details or "",
        ip_address=client_ip(request),
    )


def describe_mark_change(old_value, new_value):
    old_text = "—" if old_value is None else f"{old_value}%"
    return f"{old_text} -> {new_value}%"


@receiver(user_logged_in)
def _log_login(sender, request, user, **kwargs):
    if getattr(user, "failed_login_attempts", 0):
        User.objects.filter(pk=user.pk).update(failed_login_attempts=0)
    log_action(request, AuditLog.ACTION_LOGIN, target=user, actor=user, details="Signed in.")


@receiver(user_logged_out)
def _log_logout(sender, request, user, **kwargs):
    if user is None or not getattr(user, "pk", None):
        return
    log_action(request, AuditLog.ACTION_LOGOUT, target=user, actor=user, details="Signed out.")
