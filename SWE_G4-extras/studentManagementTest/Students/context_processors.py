"""Small context processors that give every template the data the page shell needs."""


def user_shell(request):
    """
    # This section allows for: Giving the shared page layout (base.html) the signed-in person's display name, initials, User ID and role label, so the navbar and sidebar do not need each view to pass them in.
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}

    name = user.get_full_name() or user.username
    initials = "".join(part[0] for part in name.split()[:2]).upper() or name[:2].upper()
    return {
        "shell_user": {
            "name": name,
            "initials": initials,
            "user_id": user.username,
            "role": user.role,
            "role_label": user.get_role_display() or "User",
        }
    }
