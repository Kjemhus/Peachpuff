"""
/apis/utils.py

Helper functions for the api files.
"""

import requests
from requests.auth import HTTPBasicAuth
from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework.request import Request

from ..models import Author, Entry, ForeignNode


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


def get_inbox_url(author: Author):
    """Return the inbox URL for the given remote author."""
    return author.fqid.rstrip("/") + "/inbox"


def send_to_inbox(remote_author: Author, payload: dict):
    """Send the payload (entry/comment/like/follow) to the inbox of the given remote author."""

    # Ensure the given author is not a local author
    if remote_author.user is not None:
        raise ValueError("send_to_inbox() was called on a local author")

    inbox_url = get_inbox_url(remote_author)

    # Get the ForeignNode that the given remote author is from
    foreign_node = ForeignNode.objects.filter(url__icontains=remote_author.host).first()
    if not foreign_node:
        print(
            f"Failed to POST to inbox '{inbox_url}' | ForeignNode credentials not found for host {remote_author.host}"
        )
        return

    try:
        response = requests.post(
            inbox_url,
            json=payload,
            auth=HTTPBasicAuth(foreign_node.username, foreign_node.password),
            timeout=5,
        )

        if not (200 <= response.status_code < 300):
            print(
                f"Failed to POST to inbox '{inbox_url}' | {response.status_code}: {response.text}"
            )

    except requests.RequestException as e:
        print(f"Failed to POST to inbox '{inbox_url}' | {e}")


def send_to_remote_followers(author: Author, payload: dict):
    """Send the payload (entry/comment/like/follow) to the inbox of each remote follower of the given author."""
    remote_followers = author.remote_followers

    for remote_author in remote_followers:
        send_to_inbox(remote_author, payload)
