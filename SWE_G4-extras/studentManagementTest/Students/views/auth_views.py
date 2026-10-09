from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from ..forms import LoginForm
from ..models import User

# Where each role lands after signing in
ROLE_HOME_PAGES = {
    User.ROLE_STUDENT: "student_dashboard",
    User.ROLE_LECTURER: "lecturer_roster",
    User.ROLE_ADMIN: "admin_dashboard",
}


def home(request):
    """
    # This section allows for: Sending any visitor to the sign-in page, or straight to their own dashboard if they are already signed in. Everyone can open it.
    """
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")
    return redirect("login")


@require_http_methods(["GET", "POST"])
def login_view(request):
    """
    # This section allows for: Signing in with a User ID and password. After a good sign-in the person is sent to the dashboard that matches their role. Anyone who is not signed in can open it.
    """
    if request.user.is_authenticated:
        return redirect("dashboard_redirect")

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())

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
    """
    # This section allows for: Signing the current person out and sending them back to the sign-in page. It only works when the sign-out button is pressed (a POST request).
    """
    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("login")


def dashboard_redirect(request):
    """
    # This section allows for: Sending a signed-in person to the right dashboard for their role (student, lecturer or admin). Visitors who are not signed in are sent to the sign-in page.
    """
    if not request.user.is_authenticated:
        return redirect("login")

    page_name = ROLE_HOME_PAGES.get(request.user.role)
    if page_name is None:
        # An account with no role has nowhere to go, so sign it out
        logout(request)
        messages.error(request, "Your account has no role assigned. Please contact an administrator.")
        return redirect("login")
    return redirect(page_name)
