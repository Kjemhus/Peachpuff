"""
/apis/utils.py

Helper functions for the api files.
"""

from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework.request import Request

from ..models import Entry


def verify_entry_read_access_or_error(entry: Entry, request: Request, user_knows_url: bool = False):
    if entry.deleted:
        raise Http404("Requested entry was not found")

    if not entry.has_read_access(request.user, user_knows_url):
        raise PermissionDenied("You do not have access to this entry")


def verify_entry_write_access_or_error(entry: Entry, request: Request):
    if entry.deleted:
        raise Http404("Requested entry was not found")

    if not entry.has_write_access(request.user):
        raise PermissionDenied("You do not have access to change this entry")
