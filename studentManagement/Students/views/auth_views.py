from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.views import PasswordResetCompleteView, PasswordResetConfirmView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from ..forms import ForgotPasswordForm, LoginForm, ResetPasswordForm
from ..models import User

# Where each role lands after signing in
ROLE_HOME_PAGES = {
    User.ROLE_STUDENT: "student_dashboard",
    User.ROLE_LECTURER: "lecturer_roster",
    User.ROLE_ADMIN: "admin_dashboard",
}


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")
    return render(request, "auth/landing.html")


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        messages.success(
            request,
            "You are signed in. Do not leave this account open on a shared computer.",
        )

        # Go back to the page they were trying to reach, but only if it is on this site
        next_url = request.POST.get("next") or request.GET.get("next") or ""
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(next_url)
        return redirect("dashboard_redirect")

    return render(request, "auth/login.html", {"form": form, "next": request.GET.get("next", "")})


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("login")


def dashboard_redirect(request):
    if not request.user.is_authenticated:
        return redirect("login")

    page_name = ROLE_HOME_PAGES.get(request.user.role)
    if page_name is None:
        # An account with no role has nowhere to go, so sign it out
        logout(request)
        messages.error(request, "Your account has no role assigned. Please contact an administrator.")
        return redirect("login")
    return redirect(page_name)


@require_http_methods(["GET", "POST"])
def forgot_password(request):
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")
    form = ForgotPasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save(request)
        return redirect("password_reset_done")
    return render(request, "auth/forgot_password.html", {"form": form})


@require_http_methods(["GET"])
def password_reset_done(request):
    return render(request, "auth/forgot_password_done.html")


@require_http_methods(["GET", "POST"])
def password_reset_confirm(request, uidb64, token):
    return PasswordResetConfirmView.as_view(
        form_class=ResetPasswordForm,
        template_name="auth/reset_password.html",
        success_url=reverse_lazy("password_reset_complete"),
    )(request, uidb64=uidb64, token=token)


@require_http_methods(["GET"])
def password_reset_complete(request):
    return PasswordResetCompleteView.as_view(template_name="auth/reset_password_done.html")(request)
