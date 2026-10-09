"""Admin-only, read-only audit log viewer."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from ..decorators import admin_required
from ..forms import AuditLogFilterForm
from ..models import AuditLog
from ..viewhelpers import paginate

AUDIT_PAGE_SIZE = 20


@login_required
@admin_required
@require_GET
def admin_audit_log(request):
    form = AuditLogFilterForm(request.GET or None)
    logs = AuditLog.objects.select_related("actor").all()

    if form.is_valid() or not form.is_bound:
        data = form.cleaned_data if form.is_valid() else {}
        user_id = data.get("user_id") or ""
        action = data.get("action") or ""
        date_from = data.get("date_from")
        date_to = data.get("date_to")
        if user_id:
            logs = logs.filter(actor__username__icontains=user_id)
        if action:
            logs = logs.filter(action=action)
        if date_from:
            logs = logs.filter(timestamp__date__gte=date_from)
        if date_to:
            logs = logs.filter(timestamp__date__lte=date_to)
    else:
        # Bound but invalid: still honour a well-formed date string typed in the other box
        logs = logs.none()

    page_obj, querystring = paginate(request, logs, AUDIT_PAGE_SIZE)
    return render(
        request,
        "audit/log.html",
        {
            "form": form,
            "rows": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )
