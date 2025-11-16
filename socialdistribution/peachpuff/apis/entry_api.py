"""
entry_apis.py

API endpoints for creating, retrieving, and listing entries.

Endpoints:
- /service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}
    - GET [local, remote]: get the public entry whose serial is ENTRY_SERIAL
    - PUT [local]: update entry
    - DELETE [local]: remove entry

- /service/api/entries/{ENTRY_FQID}
    - GET [local]: get the public entry whose URL is ENTRY_FQID

- /service/api/authors/{AUTHOR_SERIAL}/entries/
    - GET [local, remote]: get the recent entries from author AUTHOR_SERIAL (paginated)
    - POST [local]: create a new entry from author AUTHOR_SERIAL

- /service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image
    - GET [local, remote]: get the public entry converted to binary as an image

- /service/api/entries/{ENTRY_FQID}/image
    - GET [local, remote]: get the public entry converted to binary as an image
"""

import base64
from io import BytesIO

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse

from ..models import Author, Entry
from ..serializers import EntrySerializer, StandardResultsSetPagination 
from .utils import verify_entry_read_access_or_error, verify_entry_write_access_or_error, send_entry_to_remote_followers


# ---------------------------------------------------------------------------- #
#                            Single entry by serial                            #
#                              (GET, PUT, DELETE)                              #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Entries"],
    summary="Get, update, or delete an entry",
    description=(
        "GET: Retrieve a public entry (local or remote) by serial id. Friends-only entries require authentication.\n\n"
        "e.g. GET /api/authors/1/entries/20\n\n"
        "PUT (local only): Update an existing local entry. Request must be from the owning author session (session auth). "
        "Basic-authenticated requests are rejected for unsafe methods.\n\n"
        "DELETE (local only): Soft-delete an entry (sets deleted=True and visibility='DELETED'). Requires the owning author's session auth.\n\n"
        "When to use:\n - GET: show an entry in UIs or fetch entry details for clients.\n - PUT: edit an entry (content, visibility, title, etc.) by its author.\n - DELETE: remove an entry (soft-delete) by its author.\n\n"
        "Why/Why not:\n - Use GET for both local and remote entries. Use PUT/DELETE only for local entries and only by the owning author.\n - Unsafe methods reject Basic authentication and will return 403 (your code blocks Basic-auth for PUT/DELETE).\n\n"
        "Notes: Fields present in request vs response may differ (e.g., likes/comments aren't present when creating a new entry). "
        "Image entries should be posted using base64 data in `content` with `contentType` set to the correct image MIME."
    ),
    parameters=[
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local author serial id",
        ),
        OpenApiParameter(
            "ENTRY_SERIAL",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local entry serial id",
        ),
    ],
    request=EntrySerializer,  # used for PUT request body schema
    responses={
        200: OpenApiResponse(
            response=EntrySerializer,
            description="Successful GET or PUT returns the entry object.",
            examples=[
                OpenApiExample(
                    "GET entry success",
                    value={
                        "type": "entry",
                        "title": "Post 20",
                        "id": "http://127.0.0.1:8000/api/authors/1/entries/20",
                        "web": "http://127.0.0.1:8000/authors/1/entries/20",
                        "description": "Description for post 20",
                        "contentType": "text/plain",
                        "content": "This is sentence 1 of post 20.",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/1",
                            "host": "http://localhost:8000/api/",
                            "displayName": "User 1",
                            "github": "https://github.com/user1",
                            "profileImage": "http://localhost:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                            "web": "http://localhost:8000/authors/user1/",
                        },
                        "comments": {},  # comments...
                        "likes": {},  # likes...
                        "published": "2025-11-03T03:20:36.567534Z",
                        "visibility": "PUBLIC",
                    },
                    response_only=True,
                ),
                OpenApiExample(
                    "PUT success (updated) example",
                    value={
                        "type": "entry",
                        "id": "http://127.0.0.1:8000/api/authors/1/entries/20",
                        "title": "My New Adventure (edited)",
                        "content": "Updated content here.",
                        "contentType": "text/markdown",
                        "visibility": "PUBLIC",
                    },
                    response_only=True,
                ),
                OpenApiExample(
                    "PUT request example (partial update)",
                    value={
                        "title": "My New Adventure (edited)",
                        "content": "Updated content here.",
                    },
                    request_only=True,
                ),
            ],
        ),
        204: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="DELETE successful — no content (but code returns a message with 204 in current implementation).",
            examples=[
                OpenApiExample(
                    "DELETE success example (current implementation returns this body with 204)",
                    value={"message": "Entry successfully deleted"},
                    response_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Validation error from PUT.",
            examples=[
                OpenApiExample(
                    "PUT validation error",
                    value={"content": ["This field may not be blank."]},
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for protected operations.",
            examples=[
                OpenApiExample(
                    "Unauthenticated example",
                    value={"detail": "Authentication credentials were not provided."},
                    response_only=True,
                )
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Forbidden — either not the owning author or Basic-auth blocked for unsafe methods.",
            examples=[
                OpenApiExample(
                    "Forbidden - Basic auth blocked",
                    value={"detail": "Forbidden."},
                    response_only=True,
                ),
                OpenApiExample(
                    "Forbidden - not owner",
                    value={"error": "Permission denied - cannot modify another author's entries"},
                    response_only=True,
                ),
                OpenApiExample(
                    "Forbidden - no write access",
                    value={"detail": "You do not have access to change this entry"},
                    response_only=True,
                ),
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Entry not found or access denied (friends-only) returned as 404.",
            examples=[
                OpenApiExample(
                    "Not found example", value={"detail": "Not found."}, response_only=True
                )
            ],
        ),
    },
)
@api_view(["GET", "DELETE", "PUT"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def handle_author_entry(request: Request, author_serial: int, ENTRY_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}
    # GET: (local and remote) get public entry whos serial is ENTRY_SERIAL
    #   friends only entries must be authenticated
    # DElETE: (local) removes a local entry, must be authenticated locally
    # PUT: (local) update an entry, local entries must be authenticated locally
    entry = get_object_or_404(Entry, pk=ENTRY_SERIAL, author__id=author_serial)

    if request.method == "GET":
        verify_entry_read_access_or_error(entry, request, user_knows_url=True)

        return Response(EntrySerializer(entry, context={"request": request}).data)

    else:
        if isinstance(request.successful_authenticator, BasicAuthentication):
            return Response(status=status.HTTP_403_FORBIDDEN)

        verify_entry_write_access_or_error(entry, request)

        if request.method == "DELETE":
            entry.deleted = True
            entry.visibility = "DELETED"
            entry.save(update_fields=["deleted", "visibility"])

            # Send deleted entry update to inbox of all remote followers
            payload = EntrySerializer(entry, context={"request": request}).data
            send_entry_to_remote_followers(entry.author, entry, payload, is_update=True)

            return Response(
                {"message": "Entry successfully deleted"},
                status=status.HTTP_204_NO_CONTENT,
            )
        elif request.method == "PUT":
            data = request.data
            serializer = EntrySerializer(
                entry, data=data, partial=True, context={"request": request}
            )
            if serializer.is_valid():
                serializer.save()
                
                # Send updated entry to inbox of all remote followers
                payload = serializer.data
                send_entry_to_remote_followers(entry.author, entry, payload, is_update=True)

                return Response(serializer.data, status=status.HTTP_200_OK)
            
            else:
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------- #
#                             Single entry by FQID                             #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Entries"],
    summary="Get entry by FQID",
    description=(
        "GET: Retrieve a public entry using its fully-qualified ID (FQID). Friends-only entries require authentication.\n\n"
        "When to use: fetch a specific entry by URL (for embedding, display, or other cross-node operations). "
        "This endpoint is read-only.\n\n"
        "Notes: Treat the FQID as an opaque string that identifies an entry across nodes."
    ),
    parameters=[
        OpenApiParameter(
            "ENTRY_FQID",
            OpenApiTypes.STR,
            OpenApiParameter.PATH,
            description="Fully-qualified entry ID (FQID)",
        )
    ],
    responses={
        200: OpenApiResponse(
            response=EntrySerializer,
            description="Entry object for the requested FQID.",
            examples=[
                OpenApiExample(
                    "Entry by FQID example",
                    value={
                        "type": "entry",
                        "id": "http://127.0.0.1:8000/api/entries/e9a8-1234",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/222",
                            "displayName": "Greg Johnson",
                            "host": "http://127.0.0.1:8000/api/",
                        },
                        "title": "Cross-node post",
                        "content": "This content was created on nodebbb and referenced by FQID.",
                        "contentType": "text/plain",
                        "published": "2025-09-15T10:00:00Z",
                        "visibility": "PUBLIC",
                    },
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for private/friends-only entries.",
            examples=[
                OpenApiExample(
                    "Unauthenticated",
                    value={"detail": "Authentication credentials were not provided."},
                    response_only=True,
                )
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Entry not found.",
            examples=[
                OpenApiExample("Not found", value={"detail": "Not found."}, response_only=True)
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Forbidden (no read access).",
            examples=[
                OpenApiExample(
                    "No read access",
                    value={"detail": "You do not have access to this entry"},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def handle_entry(request, ENTRY_FQID):
    # service/api/entries/{ENTRY_FQID}
    # GET: (local and remote) get public entry  whos URL is ENTRY_FQID
    # friends only must be authenticated
    entry = get_object_or_404(Entry, fqid=ENTRY_FQID)

    verify_entry_read_access_or_error(entry, request, user_knows_url=True)

    return Response(EntrySerializer(entry, context={"request": request}).data)


# ---------------------------------------------------------------------------- #
#                   Author entry list, author entry creation                   #
#                                  (GET, POST)                                 #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Entries"],
    summary="List or create entries",
    description=(
        "GET: Get recent entries from an author (paginated). Access varies by viewer:\n"
        " - Unauthenticated: only PUBLIC entries.\n"
        " - Authenticated locally as the author: all entries.\n"
        " - Authenticated locally as a follower: public + unlisted entries.\n"
        " - Authenticated locally as a friend: all entries.\n\n"
        "POST (local only): Create a new entry. The server will generate a new ID. The request typically omits server-managed fields such as likes/comments and published; those will appear in the response after creation.\n\n"
        "Pagination: Query params `page` and `size` are supported. The response is paginated and contains a wrapper with `type: 'entries'` and an `entries` array. Pagination metadata such as `count`, `next`, and `previous` may be present depending on your paginator implementation."
    ),
    parameters=[
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local author serial id",
        ),
        OpenApiParameter(
            "page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number"
        ),
        OpenApiParameter(
            "size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page"
        ),
    ],
    request=EntrySerializer,
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated list of entries; wrapper contains 'type' and 'entries'.",
            examples=[
                OpenApiExample(
                    "Paginated entries example",
                    value={
                        "type": "entries",
                        "page": 1,
                        "size": 5,
                        "entries": [
                            {
                                "type": "entry",
                                "id": "http://nodeaaa/api/authors/111/entries/217",
                                "title": "My New Adventure",
                                "content": "Short excerpt...",
                                "contentType": "text/markdown",
                                "published": "2025-10-01T12:34:56Z",
                                "visibility": "PUBLIC",
                            },
                            {
                                "type": "entry",
                                "id": "http://nodeaaa/api/authors/111/entries/216",
                                "title": "Old Post",
                                "content": "Short excerpt...",
                                "contentType": "text/markdown",
                                "published": "2025-09-25T09:00:00Z",
                                "visibility": "UNLISTED",
                            },
                        ],
                        "count": 42,
                        "next": "http://nodeaaa/api/authors/111/entries/?page=2&size=5",
                        "previous": None,
                    },
                    response_only=True,
                )
            ],
        ),
        201: OpenApiResponse(
            response=EntrySerializer,
            description="Entry created successfully. The server returns the created entry with server-managed fields added.",
            examples=[
                OpenApiExample(
                    "POST create entry request example",
                    value={
                        "title": "New photo post",
                        "content": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
                        "contentType": "image/png",
                        "visibility": "UNLISTED",
                    },
                    request_only=True,
                ),
                OpenApiExample(
                    "POST create entry response example",
                    value={
                        "type": "entry",
                        "id": "http://nodeaaa/api/authors/111/entries/999",
                        "title": "New photo post",
                        "content": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA...",
                        "contentType": "image/png",
                        "published": "2025-11-01T08:00:00Z",
                        "visibility": "UNLISTED",
                        "unlisted": True,
                        "likes": 0,
                        "comments": [],
                    },
                    response_only=True,
                ),
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Validation error on POST",
            examples=[
                OpenApiExample(
                    "Invalid create",
                    value={"content": ["This field is required."]},
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for POST or private entries",
            examples=[
                OpenApiExample(
                    "Unauthenticated",
                    value={"detail": "Authentication credentials were not provided."},
                    response_only=True,
                )
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Forbidden (Basic auth blocked for POST or posting as another author).",
            examples=[
                OpenApiExample(
                    "Basic auth blocked", value={"detail": "Forbidden."}, response_only=True
                ),
                OpenApiExample(
                    "Forbidden not owner",
                    value={"error": "Permission denied - cannot post as another author"},
                    response_only=True,
                ),
            ],
        ),
    },
)
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def handle_author_entries(request, author_serial: int):
    # service/api/authors/{AUTHOR_SERIAL}/entries/
    # GET: (local and remote) gets all entries from author (paginated)
    # POST: (local) creates a new entry
    if request.method == "GET":
        author = get_object_or_404(Author, pk=author_serial)
        viewer = Author.objects.filter(user__username=request.user.username).first()
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(
            Entry.get_entries(viewer, author=author, include_self=True), request
        )

        return paginator.get_paginated_response(
            EntrySerializer(page, many=True, context={"request": request}).data,
            type="entries",
        )
    elif request.method == "POST":  # where we create an entry
        if isinstance(request.successful_authenticator, BasicAuthentication):
            return Response(status=status.HTTP_403_FORBIDDEN)

        author = get_object_or_404(Author, pk=author_serial)
        if request.user != author.user:
            return Response(
                {"error": "Permission denied - cannot post as another author"},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = EntrySerializer(data=request.data, context={"request": request})
        if serializer.is_valid():
            # Save entry to local database
            entry = serializer.save()

            # Send entry to inbox of all remote followers
            payload = EntrySerializer(entry, context={"request": request}).data
            send_entry_to_remote_followers(author, entry, payload)

            return Response(
                EntrySerializer(entry, context={"request": request}).data,
                status=status.HTTP_201_CREATED,
            )
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------- #
#                Single image entry by serial, encoded as base64               #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Images"],
    summary="Get image entry",
    description=(
        "Retrieve the entry content decoded as binary image data. Returns 404 if the entry is not an image or if content is missing.\n\n"
        "Image entries are stored as base64 in the `content` field; this endpoint decodes and returns binary so you can embed images in markdown or proxy/cache images."
    ),
    parameters=[
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local author serial id",
        ),
        OpenApiParameter(
            "ENTRY_SERIAL",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local entry serial id",
        ),
    ],
    responses={
        200: OpenApiTypes.BINARY,
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Not an image or missing content",
            examples=[
                OpenApiExample(
                    "Not an image", value={"status": "not an image"}, response_only=True
                ),
                OpenApiExample("Bad content", value={"status": "bad content"}, response_only=True),
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Invalid image data",
            examples=[
                OpenApiExample(
                    "Invalid image", value={"status": "invalid image data"}, response_only=True
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def get_author_image_entry(request, author_serial: int, ENTRY_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image
    entry = get_object_or_404(Entry, pk=ENTRY_SERIAL, author__id=author_serial)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)

    if not (
        entry.content_type.startswith("image/") or entry.content_type.startswith("application/")
    ):
        return Response({"status": "not an image"}, status=status.HTTP_404_NOT_FOUND)

    if not entry.content:
        return Response({"status": "bad content"}, status=status.HTTP_404_NOT_FOUND)

    content_str = entry.content.strip()
    # ensure padding is good, it should be, but might as well check
    missing_padding = len(content_str) % 4
    if missing_padding:
        content_str += "=" * (4 - missing_padding)
    try:
        image_bytes = base64.b64decode(content_str)
        return FileResponse(BytesIO(image_bytes), content_type=entry.content_type)
    except Exception:
        return Response({"status": "invalid image data"}, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------- #
#                 Single image entry by FQID, encoded as base64                #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Images"],
    summary="Get image entry by FQID",
    description="Retrieve an image entry as binary data using its fully qualified ID. Same error shapes as the author-specific image endpoint.",
    parameters=[
        OpenApiParameter(
            "entry_fqid",
            OpenApiTypes.STR,
            OpenApiParameter.PATH,
            description="Fully-qualified entry ID (FQID)",
        )
    ],
    responses={
        200: OpenApiTypes.BINARY,
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Not an image or missing content",
            examples=[
                OpenApiExample("Not an image", value={"status": "not an image"}, response_only=True)
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Invalid image data",
            examples=[
                OpenApiExample(
                    "Invalid image", value={"status": "invalid image data"}, response_only=True
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def get_image_entry(request, entry_fqid):
    # service/api/entries/{ENTRY_FQID}/image
    entry = get_object_or_404(Entry, fqid=entry_fqid)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)
    if not (
        entry.content_type.startswith("image/") or entry.content_type.startswith("application/")
    ):
        return Response({"status": "not an image"}, status=status.HTTP_404_NOT_FOUND)

    if not entry.content:
        return Response({"status": "bad content"}, status=status.HTTP_404_NOT_FOUND)

    content_str = entry.content.strip()
    # ensure padding is good, it should be, but might as well check
    missing_padding = len(content_str) % 4
    if missing_padding:
        content_str += "=" * (4 - missing_padding)
    try:
        image_bytes = base64.b64decode(content_str)
        return FileResponse(BytesIO(image_bytes), content_type=entry.content_type)
    except Exception:
        return Response({"status": "invalid image data"}, status=status.HTTP_400_BAD_REQUEST)
