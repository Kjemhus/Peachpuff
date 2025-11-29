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
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from requests.auth import HTTPBasicAuth
from rest_framework.response import Response

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse

from ..models import Author, Entry, DeliveryRecord
from ..serializers import EntrySerializer, StandardResultsSetPagination 
from .utils import verify_entry_read_access_or_error, verify_entry_write_access_or_error, send_entry_to_remote_followers, send_to_inbox, push_entry_to_all_connected_nodes, get_remote_author_fqids, push_entry_to_inbox, find_foreign_node_for_base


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
            "entry_serial",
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
def handle_author_entry(request: Request, author_serial: int, entry_serial):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}
    # GET: (local and remote) get public entry whos serial is ENTRY_SERIAL
    #   friends only entries must be authenticated
    # DElETE: (local) removes a local entry, must be authenticated locally
    # PUT: (local) update an entry, local entries must be authenticated locally
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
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
            "entry_fqid",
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
def handle_entry(request, entry_fqid):
    # service/api/entries/{ENTRY_FQID}
    # GET: (local and remote) get public entry  whos URL is ENTRY_FQID
    # friends only must be authenticated
    entry = get_object_or_404(Entry, fqid=entry_fqid)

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
            "entry_serial",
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
def get_author_image_entry(request, author_serial: int, entry_serial):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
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



@api_view(['POST'])
@authentication_classes([BasicAuthentication])        # Keep consistent w/ your node-to-node auth
@permission_classes([IsAuthenticated])                # Remote nodes authenticate with BasicAuth
def share_image_entry(request: Request, author_serial: int, entry_serial: int):
    """
    POST /service/api/authors/<author_serial>/entries/<entry_serial>/share/

    Node admin action to push an existing *image entry* to all connected nodes.
    Does NOT rely on Django session login. Uses BasicAuth only (consistent with inbox API).
    """

    # Validate requesting user → Author
    try:
        requesting_author = Author.objects.get(user=request.user)
    except Author.DoesNotExist:
        return Response({"error": "User does not map to a local Author"}, status=403)

    # Only node admins may share entries
    if not requesting_author.is_admin:
        return Response({"error": "Admin privileges required to share entries"}, status=403)

    # Validate entry exists + ownership
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)

    # Ensure it's an image entry
    ct = entry.content_type or ""
    if not (ct.startswith("image") or ct.startswith("application")):
        return Response({"error": "Only image entries can be shared"}, status=400)

    # Turn this into a DRF Request (used internally by serializers for URLs)
    drf_req = request

    # Use your existing federation util
    results = push_entry_to_all_connected_nodes(
        entry,
        drf_req,
        max_bytes=4 * 1024 * 1024  # 4MB default size limit already used in your utils
    )

    return Response({
        "entry": entry.fqid,
        "shared_to": results
    }, status=200)


"""
# endpoint: POST to share existing local entry to remote inboxes
# citation: the following Swagger API docs assisted by: prompt to OpenAI, GPT-5, "Can you help me write some Swagger documentation for this function share_image_entry_admin" below which handles API endpoint"), https://chatgpt.com/?model=auto, accessed/downloaded 17/11/2025
@extend_schema(
    tags=["Node Admin Image Push to Other Nodes"],
    summary="Admin: push an existing (local) image entry to remote nodes/authors",
    description=(
        "Admin-only endpoint to push an existing local image entry to remote inboxes.\n\n"
        "Behavior:\n"
        "- If `targets` is provided in the POST body it must be a non-empty list. Each item may be either\n"
        "  * an author FQID (e.g. `http://node.example/api/authors/22`) which will be pushed directly to that author's inbox, or\n"
        "  * a node base URL (e.g. `http://node.example`) — the server will fetch `/api/authors` on that node and attempt to push to every returned author.\n"
        "- If `targets` is omitted, the endpoint will attempt to push the entry to every author on every configured `ForeignNode` (node-admin broadcast).\n\n"
        "Notes:\n"
        "- Only image (or application/* base64) entries are allowed; non-image entries return 400.\n"
        "- This endpoint expects the caller to be an authenticated local node admin (session-based auth in UI)."
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
        OpenApiParameter("entry_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local entry serial id"),
    ],
    request=OpenApiTypes.OBJECT,
    examples=[
        OpenApiExample(
            "Request - push to specific author FQIDs",
            value={"targets": ["http://remote1.example/api/authors/12", "http://remote2.example/api/authors/7"]},
            response_only=False,
        ),
        OpenApiExample(
            "Request - push to node bases (broadcast per node)",
            value={"targets": ["http://remote1.example", "http://remote2.example:8000"]},
            response_only=False,
        ),
        OpenApiExample(
            "Request - admin broadcast to all configured ForeignNodes (no body)",
            value={},
            response_only=False,
        ),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Push accepted — results contains per-node or per-target details.",
            examples=[
                OpenApiExample(
                    "200 - aggregated push (multiple nodes)",
                    value={
                        "entry": "http://127.0.0.1:8000/api/authors/47/entries/83",
                        "results": [
                            {
                                "node": "http://remote1.example:8000",
                                "node_id": 2,
                                "status": "ok",
                                "pushed_count": 3,
                                "details": [
                                    {
                                        "target": "http://remote1.example/api/authors/12",
                                        "inbox": "http://remote1.example/api/authors/12/inbox",
                                        "ok": True,
                                        "status_code": 201,
                                        "response_text": "Created"
                                    },
                                    {
                                        "target": "http://remote1.example/api/authors/15",
                                        "inbox": "http://remote1.example/api/authors/15/inbox",
                                        "ok": True,
                                        "status_code": 200,
                                        "response_text": "Accepted"
                                    }
                                ]
                            },
                            {
                                "node": "http://remote2.example",
                                "node_id": 3,
                                "status": "error",
                                "error": "request_failed",
                                "status_code": None,
                                "pushed_count": 0,
                                "details": []
                            }
                        ]
                    },
                    response_only=True,
                ),
                OpenApiExample(
                    "200 - specific targets list (author FQIDs)",
                    value={
                        "entry": "http://127.0.0.1:8000/api/authors/47/entries/83",
                        "results": [
                            {
                                "target": "http://remote1.example/api/authors/12",
                                "inbox": "http://remote1.example/api/authors/12/inbox",
                                "ok": True,
                                "status_code": 201,
                                "response_text": "Created"
                            },
                            {
                                "target": "http://remote2.example/api/authors/72",
                                "inbox": "http://remote2.example/api/authors/72/inbox",
                                "ok": False,
                                "status_code": 401,
                                "response_text": '{"detail":"Invalid credentials"}',
                                "error": "unexpected_status_401"
                            }
                        ]
                    },
                    response_only=True,
                ),
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Bad request (validation error): invalid targets, non-image content, or other input problems.",
            examples=[
                OpenApiExample("Invalid targets", value={"error": "targets must be a non-empty list (node base URLs or author FQIDs)"}, response_only=True),
                OpenApiExample("Not an image", value={"error": "Only image entries can be pushed via this endpoint"}, response_only=True),
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Unauthenticated — the caller is not authenticated (session missing).",
            examples=[
                OpenApiExample("Unauthenticated", value={"detail": "Authentication credentials were not provided."}, response_only=True)
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Forbidden — caller is not authorized (not a local author, or not a node admin).",
            examples=[
                OpenApiExample("No author for user", value={"error": "Unauthorized - no author for user"}, response_only=True),
                OpenApiExample("Not admin", value={"error": "Admin privileges required to share entries"}, response_only=True),
            ],
        ),
    },
)
@api_view(["POST"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def share_image_entry_admin(request, author_serial: int, entry_serial: int):
    """
    # POST body:
    # {"targets": ["http://othernode/api/authors/22", ...]}
    # If targets omitted, will attempt to push to all followers that are remote (follower.host != our host)
    # Only the node admin entry owner (session-auth) can share
    """
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    
    if not request.user.is_authenticated:
        return Response({"error": "Not logged in"}, status=403)
    # basic-auth unsafe methods blocked
    # if isinstance(request.successful_authenticator, BasicAuthentication):
        # return Response(status=status.HTTP_403_FORBIDDEN)

    # entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)

    # only (local) node admins allowed
    try:
        requesting_author = Author.objects.get(user=request.user)
    except Author.DoesNotExist:
        return Response({"error": "Unauthorized - no author for user"}, status=status.HTTP_403_FORBIDDEN)

    if not requesting_author.is_admin:
        return Response({"error": "Admin privileges required to share entries"}, status=status.HTTP_403_FORBIDDEN)

    # only allow image entries (per Sharing user story!)
    if not (entry.content_type.startswith("image") or entry.content_type.startswith("application")):
        return Response({"error": "Only image entries can be pushed via this endpoint"}, status=status.HTTP_400_BAD_REQUEST)

    entry_data = EntrySerializer(entry, context={"request": request}).data
    
    # minimal author payload
    author_data = entry_data.get("author", {})
    author_min = {
        "type": "author",
        "id": author_data.get("id"),
        "host": author_data.get("host"),
        "displayName": author_data.get("displayName"),
        "web": author_data.get("web"),
    }

    payload = entry_data.copy()
    payload["author"] = author_min
    payload["type"] = "entry"

    # if explicit targets provided, use them (must be list)
    targets = request.data.get("targets")
    results = []

   
    if targets:
        if not isinstance(targets, list) or len(targets) == 0:
            return Response({"error": "targets must be a non-empty list (node base URLs or author FQIDs)"}, status=status.HTTP_400_BAD_REQUEST)

        # iterate targets; accept node-base or author-fqid
        for t in targets:
            t = t.strip()
            # Heuristic: if path contains '/api/authors/' treat as author fqid
            if "/api/authors/" in t:
                # push to single author by fqid using push_entry_to_inbox
                try:
                    r = push_entry_to_inbox(entry, t, request)
                except Exception as exc:
                    r = {"target": t, "inbox": None, "ok": False, "status_code": None, "response_text": None, "error": str(exc)}
                # record DeliveryRecord if ok
                try:
                    if r.get("ok"):
                        DeliveryRecord.objects.get_or_create(entry=entry, remote_author__fqid=t)
                except Exception:
                    pass
                results.append(r)
            else:
                # treat as node base URL -> query /api/authors on that node then push to each returned fqid
                node_base = t.rstrip("/")
                # attempt to get remote authors list (uses node_base + optional creds from ForeignNode)
                # find matching ForeignNode creds (if any) so get_remote_author_fqids can attach auth
                foreign_node = find_foreign_node_for_base(node_base)
                auth = None
                if foreign_node:
                    auth = HTTPBasicAuth(foreign_node.username, foreign_node.password)
                remote_list = get_remote_author_fqids(node_base, auth)
                if remote_list.get("error"):
                    results.append({"node": node_base, "ok": False, "error": remote_list.get("error"), "status_code": remote_list.get("status_code")})
                    continue
                node_fqids = remote_list.get("fqids", [])
                node_details = []
                pushed_count = 0
                for fq in node_fqids:
                    r = push_entry_to_inbox(entry, fq, request)
                    node_details.append(r)
                    if r.get("status_code") and 200 <= r.get("status_code") < 300:
                        pushed_count += 1
                        # record DeliveryRecord if possible: find remote author by fqid locally or skip
                        try:
                            ra = Author.objects.filter(fqid=fq, user__isnull=True).first()
                            if ra:
                                DeliveryRecord.objects.get_or_create(entry=entry, remote_author=ra)
                        except Exception:
                            pass
                results.append({"node": node_base, "ok": True, "pushed_count": pushed_count, "details": node_details})
        return Response({"entry": entry.fqid, "results": results}, status=status.HTTP_200_OK)

    # no targets -> default admin action: push to all authors on configured ForeignNode(s)
    aggregated_results = push_entry_to_all_connected_nodes(entry, request, max_bytes=4 * 1024 * 1024)
    return Response(
        {"entry": entry.fqid, "results": aggregated_results},
        status=status.HTTP_200_OK
        )
"""
