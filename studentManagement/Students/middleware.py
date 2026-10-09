"""Redirect signed-in users who still have the default password."""

import hashlib

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import NoReverseMatch, reverse

from .utils import DEFAULT_PASSWORD

# Remembers (in the session) the answer to "is this still the default password?"
# so the slow password hash check does not run on every single request.
SESSION_KEY = "default_password_check"


def _fingerprint(user):
    # A short hash of the stored password hash. When the password changes, this changes too,
    # and the cached answer is thrown away.
    return hashlib.sha256((user.password or "").encode("utf-8")).hexdigest()


def user_has_default_password(request, user):
    """Return True when the signed-in user's password is still the default one."""
    cached = request.session.get(SESSION_KEY)
    if cached and cached.get("fingerprint") == _fingerprint(user):
        return cached["is_default"]

    is_default = user.check_password(DEFAULT_PASSWORD)
    # check_password can upgrade the stored hash, so take the fingerprint after the check
    request.session[SESSION_KEY] = {"fingerprint": _fingerprint(user), "is_default": is_default}
    return is_default


class ForcePasswordChangeMiddleware:
    """
    Redirect signed-in users who still have the default password to the forced reset page.

    Never redirected (so there is no loop and people can always leave):
      - the reset page itself
      - the sign-out URL
      - static and media files
      - the Django admin login and logout pages
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            user is not None
            and user.is_authenticated
            and not self._is_exempt(request.path)
            and user_has_default_password(request, user)
        ):
            messages.warning(request, "You are using the default password. Please choose a new password to continue.")
            return redirect("force_password_change")
        return self.get_response(request)

    @staticmethod
    def _exempt_paths():
        paths = set()
        for url_name in (
            "force_password_change",
            "logout",
            "forgot_password",
            "password_reset_done",
            "password_reset_complete",
            "admin:login",
            "admin:logout",
        ):
            try:
                paths.add(reverse(url_name))
            except NoReverseMatch:
                # The Django admin site may not be installed in every project
                continue
        return paths

    def _is_exempt(self, path):
        if path in self._exempt_paths() or path.startswith("/password/forgot/") or path.startswith("/password/reset/"):
            return True
        for prefix in (settings.STATIC_URL, settings.MEDIA_URL):
            if self._path_has_prefix(path, prefix):
                return True
        return False

    @staticmethod
    def _path_has_prefix(path, prefix):
        # STATIC_URL may be stored as "static/" or "/static/"; request.path always has a leading slash
        if not prefix or prefix == "/":
            return False
        if not prefix.startswith("/"):
            prefix = "/" + prefix
        return path.startswith(prefix)
