"""
inbox_apis.py

API endpoints for inbox handling.

Endpoints:
- /service/api/authors/{AUTHOR_SERIAL}/inbox
    - POST [remote]: send an entry to author AUTHOR_SERIAL
"""

from rest_framework.authentication import BasicAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request


@api_view(["POST"])
@authentication_classes([BasicAuthentication])
@permission_classes([IsAuthenticated])
def inbox(request: Request, author_serial: int):
    raise NotImplementedError()
