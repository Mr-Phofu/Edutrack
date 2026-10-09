"""
Small helpers shared by the newer admin views: pagination, CSV safety, safe redirects
back to a filtered list, and date parsing for filters.
"""

from urllib.parse import parse_qsl, urlencode

from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.dateparse import parse_date

DEFAULT_PAGE_SIZE = 20


def paginate(request, items, per_page=DEFAULT_PAGE_SIZE):
    """
    Split a queryset or list into pages using ?page=N.
    Returns (page_obj, querystring) where querystring holds every other GET
    parameter, so the page links keep the active filters.
    """
    paginator = Paginator(items, per_page)
    page_obj = paginator.get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return page_obj, params.urlencode()


def csv_safe(text):
    """Stops spreadsheet programs from running a text value that starts like a formula."""
    text = str(text)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def safe_parse_date(raw):
    """parse_date raises ValueError for text that looks like a date but is not one (2026-13-45)."""
    try:
        return parse_date((raw or "").strip())
    except ValueError:
        return None


def redirect_with_filters(url_name, raw_query="", *args):
    """
    Redirect to a list page and keep the filters it was opened with.
    The query text comes from a hidden form field, so it is re-encoded here
    and only ever appended to our own URL.
    """
    url = reverse(url_name, args=args)
    pairs = [(key, value) for key, value in parse_qsl(raw_query or "", keep_blank_values=False)][:20]
    if pairs:
        url = f"{url}?{urlencode(pairs)}"
    return redirect(url)


def client_ip(request):
    """
    Client address for the audit log (None when it cannot be read).
    Only REMOTE_ADDR is used: X-Forwarded-For can be typed by the client, so it is not trusted.
    """
    if request is None:
        return None
    meta = getattr(request, "META", {}) or {}
    return meta.get("REMOTE_ADDR") or None
