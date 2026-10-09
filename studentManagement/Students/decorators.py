"""
Role checks for function-based views.

Each decorator does the same two things:
  1. Not signed in: send the person to the login page.
  2. Signed in with the wrong role: answer with HTTP 403 (Forbidden).
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .models import User
from .utils import is_valid_user_id_for_role


def _has_role(user, role):
    # The saved role must match, and the User ID must fit that role too
    return user.role == role and is_valid_user_id_for_role(user.username, role)


def student_required(view_func):
    """Only a signed-in student (request.user.role == "student") may open the view."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not _has_role(request.user, User.ROLE_STUDENT):
            raise PermissionDenied("Students only.")
        return view_func(request, *args, **kwargs)

    return wrapper


def lecturer_required(view_func):
    """Only a signed-in lecturer (request.user.role == "lecturer") may open the view."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not _has_role(request.user, User.ROLE_LECTURER):
            raise PermissionDenied("Lecturers only.")
        return view_func(request, *args, **kwargs)

    return wrapper


def admin_required(view_func):
    """Only a signed-in admin (request.user.role == "admin") may open the view."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not _has_role(request.user, User.ROLE_ADMIN):
            raise PermissionDenied("Admins only.")
        return view_func(request, *args, **kwargs)

    return wrapper


def admin_or_lecturer_required(view_func):
    """Only a signed-in admin or lecturer may open the view."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not (
            _has_role(request.user, User.ROLE_ADMIN) or _has_role(request.user, User.ROLE_LECTURER)
        ):
            raise PermissionDenied("Admins and lecturers only.")
        return view_func(request, *args, **kwargs)

    return wrapper
