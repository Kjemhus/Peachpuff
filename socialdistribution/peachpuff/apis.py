from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.response import Response
from rest_framework.request import Request
from django.shortcuts import get_object_or_404
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import status
from django.http import FileResponse, Http404
from io import BytesIO
import base64
from .models import Author, Like, Entry, Comment, Follow
from .serializers import (
    AuthorSerializer,
    EntrySerializer,
    LikeSerializer,
    StandardResultsSetPagination,
    CommentSerializer,
)
from urllib.parse import quote, unquote

from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse
from drf_spectacular.types import OpenApiTypes


def verify_entry_read_access_or_error(entry: Entry, request: Request, user_knows_url: bool=False):
    if entry.deleted:
        raise Http404("Requested entry was not found")

    if not entry.has_read_access(request.user, user_knows_url):
        raise PermissionDenied("You do not have access to this entry")


def verify_entry_write_access_or_error(entry: Entry, request: Request):
    if entry.deleted:
        raise Http404("Requested entry was not found")

    if not entry.has_write_access(request.user):
        raise PermissionDenied("You do not have access to change this entry")

# Author Endpoints

# 1) single local author by author serial (GET, PUT)
@extend_schema(
    tags=["Authors"],
    summary="Get or update author profile",
    description=(
        "GET: Retrieve a local author's public profile.\n\n"
        "How to use:\n"
        "GET: send GET request with the author's serial (AUTHOR_SERIAL) in the path to retrieve author's profile, i.e. GET ://service/api/authors/{AUTHOR_SERIAL}/.\n"
        "PUT: send a PUT request with a JSON body containing the fields you want to update, must be authenticated.\n"
        "When to use:\n - GET: show/display an author's profile.\n - PUT: when the currently authenticated author wants to update their own profile fields, e.g. (displayName, github, profileImage, ...).\n"
        "How to use:\n - GET /service/api/authors/{AUTHOR_SERIAL}/\n - PUT /service/api/authors/{AUTHOR_SERIAL}/ with JSON body (see request example)\n\n"
        "Why to use: Use this endpoint when you want to retrieve the public profile of a specific local author."
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
    ],
    # documentation for request body for PUT & the response body for GET/PUT
    request=AuthorSerializer,
    responses={
        200: OpenApiResponse(
            response=AuthorSerializer,
            description="Successful GET or PUT returns the author object.",
            examples=[
                OpenApiExample(
                    "Example successful GET request (GET http://127.0.0.1:8000/api/authors/1/)",
                    value={
                        "type": "author",
                        "id": "http://127.0.0.1:8000/api/authors/1",
                        "host": "http://127.0.0.1:8000/api/",
                        "displayName": "User 1",
                        "github": "http://github.com/1",
                        "profileImage": "http://localhost:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                        "web": "http://localhost:8000/authors/1/"
                    },
                    response_only=True,
                ),
                OpenApiExample(
                    "Example successful PUT request (PUT http://127.0.0.1:8000/api/authors/1/ Content-Type: application/json",
                    value={
                        "displayName": "Jon Snow",
                        "github": "https://github.com/snow"
                    },
                    request_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Validation error (invalid PUT body).",
            examples=[
                OpenApiExample(
                    "Invalid PUT body example",
                    value={"displayName": ["This field may not be blank."]},
                    response_only=True
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required (for PUT).",
            examples=[
                OpenApiExample(
                    "Unathenticated example",
                    value={"detail": "Authentication credentials were not provided."},
                    response_only=True
                )
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT, 
            description="Forbidden - client not authorized to modify this author.",
            examples=[
                OpenApiExample(
                    "Forbidden edit example",
                    value={"error": "Permission denied — cannot edit another authors profile"},
                    response_only=True
                )
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT, 
            description="Author not found.",
            examples=[
                OpenApiExample(
                    "Not found example",
                    value={"detail": "No Author matches the given query."},
                    response_only=True
                )
            ],
        ),
    }
)
@api_view(["GET", "PUT"])
@authentication_classes([SessionAuthentication])
@permission_classes([IsAuthenticated])
def author_serial(request: Request, author_serial: int):
    """
    GET: Retrieve local author's public profile.
    PUT: Update the authenticated author's profile information.
    Endpoint: /service/api/authors/<AUTHOR_SERIAL>/
    """
    author = get_object_or_404(Author, pk=author_serial)

    if request.method == "GET":
        serializer = AuthorSerializer(author, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    elif request.method == "PUT":
        # Prevent users from updating another author's profile
        if request.user != author.user:
            return Response(
                {"error": "Permission denied — cannot edit another authors profile"},
                status=status.HTTP_403_FORBIDDEN,
            )
        # check for attempts to modify read-only/protected fields
        protected = {'type', 'id', 'web', 'user', 'is_admin'}
        incoming_keys = {str(key) for key in request.data.keys()}
        forbidden = protected.intersection(incoming_keys)
        if forbidden:
            return Response(
                {'error': 'Attempt to modify read-only/protected fields', 'fields': list(forbidden)},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Ensure user input is valid, then update the author fields
        serializer = AuthorSerializer(
            author, data=request.data, partial=True, context={"request": request}
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)

        # If user input is invalid, return 400 error
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# 1) Single remote author by FQID (GET)
@extend_schema(
    tags=["Authors"],
    summary="Retrieve remote author's public profile",
    description=(
    "GET: Retrieve a remote author's public profile using their fully qualified ID (FQID).\n\n"
    "How to use: send a GET request with the remote author's FQID in the path, i.e. GET ://service/api/authors/{AUTHOR_FQID}/.\n"
    "When to use: call this to fetch read-only public details for a remote author by their FQID.\n"
    "Why to use: To access a remote author's profile information to display in posts or their profile page.\n"
    "This endpoint returns read-only data & it does not permit updates.\n"
    ),
    parameters=[
        OpenApiParameter("author_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Fully-qualified author ID (FQID)")
    ],
    responses={
        200: OpenApiResponse(
            response=AuthorSerializer,
            description="Remote author object (read-only).",
            examples=[
                OpenApiExample(
                    "Example successful remote author GET request (GET http://127.0.0.1:8000/api/authors/http://127.0.0.1:8000/api/authors/2)",
                    value={
                        "type": "author",
                        "id": "http://127.0.0.1:8000/api/authors/2",
                        "host": "http://127.0.0.1:8000/api/",
                        "displayName": "User 2",
                        "github": "https://github.com/2",
                        "profileImage": "[http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D2](http://127.0.0.1:8000/https:/i.pravatar.cc/150?img=2)",
                        "web": "http://127.0.0.1:8000/authors/2/"
                    },
                    response_only=True
                )
            ]
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required.",
            examples=[
                OpenApiExample("Unauthenticated example", value={"detail": ""}, response_only=True)
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Remote author not found.",
            examples=[
                OpenApiExample("Not found example", value={"detail": "No Author matches the given query."}, response_only=True)
            ],
        ),
    }
)
@api_view(["GET"])
@authentication_classes([BasicAuthentication])
@permission_classes([IsAuthenticated])
def author_fqid(request: Request, author_fqid: str):
    """
    GET: Retrieve remote author's public profile.
    Endpoint: /service/api/authors/<AUTHOR_FQID>/
    """
    author = get_object_or_404(Author, fqid=author_fqid)
    serializer = AuthorSerializer(author, context={"request": request})
    return Response(serializer.data, status=status.HTTP_200_OK)

# Author list (GET, paginated)
@extend_schema(
    tags=["Authors"],
    summary="List all authors",
    description=(
        "Return a paginated list of all authors hosted on this node.\n\n"
        "How to use: Send a GET request with optional page and size query parameters."
        "Query parameters:\n - page (int): page number, default if omitted: first page.\n - size (int): number of items per page.\n\n"
        "Example: GET http://127.0.0.1:8000/api/authors?page=1&size=5 - returns 5 authors (1-5)."
        "Pagination usage example: GET /127.0.0.1:8000/api/authors?page=1&size=5 - return authors #1...#5.\n\n"
        "Why/When: Use this endpoint when you want to retrieve a list of all local authors hosted on this node. It's paginated because authors lists may be large.\n"
    ),
    parameters=[
        OpenApiParameter(
            name="page",
            type=OpenApiTypes.INT,
            location=OpenApiParameter.QUERY,
            description="Page number (if omitted, the first page is returned).",
            required=False
        ),
        OpenApiParameter(
            name="size",
            type=OpenApiTypes.INT,
            location=OpenApiParameter.QUERY,
            description="Number of items per page.",
            required=False
        ),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Example requests successful.",
            examples=[
                OpenApiExample(
                    "Example: default request (GET http://127.0.0.1:8000/api/authors/)",
                    value={
                        "type": "authors",
                        "web": "http://127.0.0.1:8000/authors/",
                        "id": "http://127.0.0.1:8000/api/authors/",
                        "page_number": 1,
                        "size": 50,
                        "count": 10,
                        "src": [
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/1",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 1",
                                "github": "https://github.com/1",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                                "web": "http://127.0.0.1:8000/profile/1/"
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/10",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 10",
                                "github": "https://github.com/10",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D10",
                                "web": "http://127.0.0.1:8000/profile/10/"
                            },
                            # 3rd author object...
                    ]
                    },
                    response_only=True
                ),
                OpenApiExample(
                    "Example: custom page & size request (GET http://127.0.0.1:8000/api/authors/?page=2&size=3).",
                    value={
                        "type": "authors",
                        "web": "http://127.0.0.1:8000/authors/",
                        "id": "http://127.0.0.1:8000/api/authors/",
                        "page_number": 2,
                        "size": 3,
                        "count": 10,
                        "src": [
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/3",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 3",
                                "github": "https://github.com/3",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D3",
                                "web": "http://127.0.0.1:8000/profile/3/"
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/4",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 4",
                                "github": "https://github.com/4",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D4",
                                "web": "http://127.0.0.1:8000/profile/4/"
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/5",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 5",
                                "github": "https://github.com/5",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D5",
                                "web": "http://127.0.0.1:8000/profile/5/"
                            }
                        ]
                    },
                    response_only=True
                )
            ],
        ),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def author_list(request: Request):
    """
    GET: Return a paginated list of authors hosted on this node.
    Endpoint: /service/api/authors/?page=<page>&size=<size>
    """
    authors = Author.objects.all().order_by("id")
    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(authors, request)
    serializer = AuthorSerializer(page, many=True, context={"request": request})

    api_url = f"{request.build_absolute_uri('/api/authors')}"

    return paginator.get_paginated_response(serializer.data, "authors", api_url)


# 1) Single author entry (GET, DELETE, PUT)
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
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
        OpenApiParameter("ENTRY_SERIAL", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local entry serial id")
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
                            "web": "http://localhost:8000/authors/user1/"
                        },
                        "comments": {}, # comments...
                        "likes": {}, # likes...
                        "published": "2025-11-03T03:20:36.567534Z",
                        "visibility": "PUBLIC"
                    },
                    response_only=True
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
                    response_only=True
                ),
                OpenApiExample(
                    "PUT request example (partial update)",
                    value={
                        "title": "My New Adventure (edited)",
                        "content": "Updated content here."
                    },
                    request_only=True
                )
            ],
        ),
        204: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="DELETE successful — no content (but code returns a message with 204 in current implementation).",
            examples=[
                OpenApiExample(
                    "DELETE success example (current implementation returns this body with 204)",
                    value={"message": "Entry successfully deleted"},
                    response_only=True
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Validation error from PUT.",
            examples=[
                OpenApiExample("PUT validation error", value={"content": ["This field may not be blank."]}, response_only=True)
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for protected operations.",
            examples=[
                OpenApiExample("Unauthenticated example", value={"detail": "Authentication credentials were not provided."}, response_only=True)
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Forbidden — either not the owning author or Basic-auth blocked for unsafe methods.",
            examples=[
                OpenApiExample("Forbidden - Basic auth blocked", value={"detail": "Forbidden."}, response_only=True),
                OpenApiExample("Forbidden - not owner", value={"error": "Permission denied - cannot modify another author's entries"}, response_only=True),
                OpenApiExample("Forbidden - no write access", value={"detail": "You do not have access to change this entry"}, response_only=True)
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Entry not found or access denied (friends-only) returned as 404.",
            examples=[
                OpenApiExample("Not found example", value={"detail": "Not found."}, response_only=True)
            ],
        ),
    }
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
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# 2) Entry by FQID (GET)
@extend_schema(
    tags=["Entries"],
    summary="Get entry by FQID",
    description=(
        "GET: Retrieve a public entry using its fully-qualified ID (FQID). Friends-only entries require authentication.\n\n"
        "When to use: fetch a specific entry by URL (for embedding, display, or other cross-node operations). "
        "This endpoint is read-only.\n\n"
        "Notes: Treat the FQID as an opaque string that identifies an entry across nodes."
    ),
    parameters=[OpenApiParameter("ENTRY_FQID", OpenApiTypes.STR, OpenApiParameter.PATH, description="Fully-qualified entry ID (FQID)")],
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
                            "type":"author",
                            "id":"http://127.0.0.1:8000/api/authors/222",
                            "displayName":"Greg Johnson",
                            "host":"http://127.0.0.1:8000/api/"
                        },
                        "title": "Cross-node post",
                        "content": "This content was created on nodebbb and referenced by FQID.",
                        "contentType": "text/plain",
                        "published": "2025-09-15T10:00:00Z",
                        "visibility": "PUBLIC"
                    },
                    response_only=True
                )
            ]
        ),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required for private/friends-only entries.", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Entry not found.", examples=[OpenApiExample("Not found", value={"detail":"Not found."}, response_only=True)]),
        403: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Forbidden (no read access).", examples=[OpenApiExample("No read access", value={"detail":"You do not have access to this entry"}, response_only=True)])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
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

# 3) Author entries list / create (GET paginated, POST create)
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
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number"),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page")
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
                                "visibility": "PUBLIC"
                            },
                            {
                                "type": "entry",
                                "id": "http://nodeaaa/api/authors/111/entries/216",
                                "title": "Old Post",
                                "content": "Short excerpt...",
                                "contentType": "text/markdown",
                                "published": "2025-09-25T09:00:00Z",
                                "visibility": "UNLISTED"
                            }
                        ],
                        "count": 42,
                        "next": "http://nodeaaa/api/authors/111/entries/?page=2&size=5",
                        "previous": None
                    },
                    response_only=True
                )
            ]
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
                        "visibility": "UNLISTED"
                    },
                    request_only=True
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
                        "comments": []
                    },
                    response_only=True
                )
            ]
        ),
        400: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Validation error on POST", examples=[OpenApiExample("Invalid create", value={"content": ["This field is required."]}, response_only=True)]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required for POST or private entries", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        403: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Forbidden (Basic auth blocked for POST or posting as another author).", examples=[
            OpenApiExample("Basic auth blocked", value={"detail":"Forbidden."}, response_only=True),
            OpenApiExample("Forbidden not owner", value={"error":"Permission denied - cannot post as another author"}, response_only=True)
        ])
    }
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
            entry = serializer.save()
            return Response(EntrySerializer(entry, context={"request": request}).data, status=status.HTTP_201_CREATED)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# --------------------------------
# Image entries; encoded as base64
# --------------------------------
# 4) Image entry (GET) - by author serial & entry serial (binary)
@extend_schema(
    tags=["Images"],
    summary="Get image entry",
    description=(
        "Retrieve the entry content decoded as binary image data. Returns 404 if the entry is not an image or if content is missing.\n\n"
        "Image entries are stored as base64 in the `content` field; this endpoint decodes and returns binary so you can embed images in markdown or proxy/cache images."
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
        OpenApiParameter("ENTRY_SERIAL", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local entry serial id")
    ],
    responses={
        200: OpenApiTypes.BINARY,
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Not an image or missing content", examples=[
            OpenApiExample("Not an image", value={"status":"not an image"}, response_only=True),
            OpenApiExample("Bad content", value={"status":"bad content"}, response_only=True),
        ]),
        400: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Invalid image data", examples=[OpenApiExample("Invalid image", value={"status":"invalid image data"}, response_only=True)])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def get_author_image_entry(request, author_serial: int, ENTRY_SERIAL):
    # service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image
    entry = get_object_or_404(Entry, pk=ENTRY_SERIAL, author__id=author_serial)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)

    if not (
        entry.content_type.startswith("image/")
        or entry.content_type.startswith("application/")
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
        return Response(
            {"status": "invalid image data"}, status=status.HTTP_400_BAD_REQUEST
        )

# 5) Image entry by FQID (GET) - binary
@extend_schema(
    tags=["Images"],
    summary="Get image entry by FQID",
    description="Retrieve an image entry as binary data using its fully qualified ID. Same error shapes as the author-specific image endpoint.",
    parameters=[OpenApiParameter("entry_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Fully-qualified entry ID (FQID)")],
    responses={
        200: OpenApiTypes.BINARY,
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Not an image or missing content", examples=[OpenApiExample("Not an image", value={"status":"not an image"}, response_only=True)]),
        400: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Invalid image data", examples=[OpenApiExample("Invalid image", value={"status":"invalid image data"}, response_only=True)])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def get_image_entry(request, entry_fqid):
    # service/api/entries/{ENTRY_FQID}/image
    entry = get_object_or_404(Entry, fqid=entry_fqid)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)
    if not (
        entry.content_type.startswith("image/")
        or entry.content_type.startswith("application/")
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
        return Response(
            {"status": "invalid image data"}, status=status.HTTP_400_BAD_REQUEST
        )


# Inbox


@api_view(["POST"])
@authentication_classes([BasicAuthentication])
@permission_classes([IsAuthenticated])
def inbox(request: Request, author_serial: int):
    raise NotImplementedError()


# Comments

# comments_serial: list comments for an entry (paginated)
@extend_schema(
    tags=["Comments"],
    summary="List comments for an entry",
    description=(
        "GET: Return a paginated list of comments for a specific entry. "
        "Access depends on entry visibility: public entries are visible to everyone, "
        "friends-only entries require authentication.\n\n"
        "When to use: to render comments on an entry page or to fetch recent discussion.\n\n"
        "How to use: GET /127.0.0.1:8000/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments?page=<page>&size=<size> e.g. /127.0.0.1:8000/api/authors/8/entries/1/comments \n\n"
        "Pagination: uses `page` and `size` query params; response is a wrapper with `type: 'comments'`, comment items, and pagination metadata (count/next/previous)."
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
        OpenApiParameter("entry_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local entry serial id"),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number (1-indexed)"),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page")
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated comments result (wrapper with type 'comments' and comments list).",
            examples=[
                OpenApiExample(
                    "Comments paginated example",
                    value={
                        "type": "comments",
                        "page_number": 1,
                        "size": 50,
                        "count": 1,
                        "src": [
                            {
                                "type": "comment",
                                "author": {
                                    "type": "author",
                                    "id": "http://127.0.0.1:8000/api/authors/1",
                                    "host": "http://127.0.0.1:8000/api/",
                                    "displayName": "User 1",
                                    "github": "https://github.com/1",
                                    "profileImage": "[http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1](http://127.0.0.1:8000/https:/i.pravatar.cc/150?img=1)",
                                    "web": "http://127.0.0.1:8000/authors/1/"
                                },
                                "comment": "asdf",
                                "content_type": "text/plain",
                                "published": "2025-10-20T09:29:43.101443Z",
                                "id": "http://127.0.0.1:8000/api/authors/1/commented/38",
                                "entry": "http://127.0.0.1:8000/api/authors/10/entries/19",
                                "likes": {
                                    "type": "likes",
                                    "page_number": 1,
                                    "size": 50,
                                    "count": 0,
                                    "src": [],
                                    "web": "http://127.0.0.1:8000/authors/1",
                                    "id": "http://127.0.0.1:8000/api/authors/1/liked"
                                }
                            }
                        ],
                        "web": "http://127.0.0.1:8000/authors/10",
                        "id": "http://127.0.0.1:8000/api/authors/10/comments"
                    },
                    response_only=True
                )
            ]
        ),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required for friends-only entries", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Entry not found", examples=[OpenApiExample("Not found", value={"detail": "No Entry matches the given query."}, response_only=True)])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def comments_serial(request: Request, author_serial: int, entry_serial: int):
    entry = get_object_or_404(Entry, author__id=author_serial, pk=entry_serial)
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    if not request.user.is_authenticated or not comments.filter(author__user=request.user).exists():
        verify_entry_read_access_or_error(entry, request, user_knows_url=True)

    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(comments, request)
    return paginator.get_paginated_response(
        CommentSerializer(page, many=True, context={"request": request}).data,
        type="comments",
        id=f"{entry.fqid}/comments",
        web=entry.fqid.replace("/api/", "/", 1),
    )

# comments_fqid: list comments for entry by FQID (paginated)
@extend_schema(
    tags=["Comments"],
    summary="List comments for an entry (by FQID)",
    description=(
        "GET: Return comments for an entry identified by its fully-qualified ID (FQID)."
        "Same visibility rules apply as for the serial-based endpoint.\n\n"
        "Use when you only have the entry URL (FQID) instead of local serials, or we would use this one if you simply need a specific comment that a user made."
        "example: GET http://127.0.0.1:8000/api/entries/http://127.0.0.1:8000/api/authors/9/entries/18/comments"
    ),
    parameters=[
        OpenApiParameter("entry_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Fully-qualified entry ID (FQID)"),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number"),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page")
    ],
    responses={
        200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Paginated comments wrapper (type='comments').", examples=[
            OpenApiExample("Comments (by FQID) example", value={
                "type": "comments",
                "page_number": 1,
                "size": 50,
                "count": 1,
                "src": [
                    {
                        "type": "comment",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/1",
                            "host": "http://127.0.0.1:8000/api/",
                            "displayName": "User 1",
                            "github": "https://github.com/1",
                            "profileImage": "[http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1](http://127.0.0.1:8000/https:/i.pravatar.cc/150?img=1)",
                            "web": "http://127.0.0.1:8000/authors/1/"
                        },
                        "comment": "anoewrer",
                        "content_type": "text/plain",
                        "published": "2025-10-20T09:29:47.077210Z",
                        "id": "http://127.0.0.1:8000/api/authors/1/commented/39",
                        "entry": "http://127.0.0.1:8000/api/authors/9/entries/18",
                        "likes": {
                            "type": "likes",
                            "page_number": 1,
                            "size": 50,
                            "count": 0,
                            "src": [],
                            "web": "http://127.0.0.1:8000/authors/1",
                            "id": "http://127.0.0.1:8000/api/authors/1/liked"
                        }
                    }
                ],
                "web": "http://127.0.0.1:8000/authors/9",
                "id": "http://127.0.0.1:8000/api/authors/9/comments"
            }, response_only=True)
        ]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required for private/friends-only entries", examples=[
            OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)
        ]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Entry not found", examples=[
            OpenApiExample("Not found", value={"detail": "No Entry matches the given query."}, response_only=True)
        ])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def comments_fqid(request: Request, entry_fqid: str):
    entry = get_object_or_404(Entry, fqid=entry_fqid)
    comments = Comment.objects.filter(entry=entry).order_by("-published")
    if not request.user.is_authenticated or not comments.filter(author__user=request.user).exists():
        verify_entry_read_access_or_error(entry, request, user_knows_url=True)

    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(comments, request)

    return paginator.get_paginated_response(
        CommentSerializer(page, many=True, context={"request": request}).data,
        type="comments",
        id=f"{entry.fqid}/comments",
        web=entry.fqid.replace("/api/", "/", 1),
    )

@extend_schema(
    tags=["Comments"],
    summary="Get specific comment",
    description="Retrieve a specific comment from an entry.",
    responses={200: CommentSerializer, 403: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT}
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def comment(request: Request, author_serial: int, entry_serial: int, comment_fqid: str):
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    comment = get_object_or_404(Comment, fqid=comment_fqid, entry=entry)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(entry, request, user_knows_url=True)

    return Response(CommentSerializer(comment, context={"request": request}).data)


@extend_schema(
    tags=["Comments"],
    summary="List or create author comments",
    description="Get all comments by an author or create a new comment.",
    request=CommentSerializer,
    responses={
        200: CommentSerializer(many=True),
        201: CommentSerializer,
        400: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
    }
)
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def commented_author_serial(request: Request, author_serial: int):
    author = get_object_or_404(Author, pk=author_serial)
    if request.method == "GET":
        comments = Comment.objects.filter(author=author).order_by("-published")
        if request.user != author.user:
            viewer = Author.objects.filter(user__username=request.user.username).first()
            accessible_entries = Entry.get_entries(viewer, include_self=True)
            comments = comments.filter(entry__in=accessible_entries).select_related("entry")
        else:
            # if the request is coming from the author themselves, only filter out deleted entries
            comments = comments.filter(entry__deleted=False).select_related("entry")

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(comments, request)

        return paginator.get_paginated_response(
            CommentSerializer(page, many=True, context={"request": request}).data,
            type="comments",
            id=f"{author.fqid}/commented",
            web=author.get_web(),
        )
    elif request.method == "POST":
        data = request.data
        comment_text = data.get("comment")
        content_type = data.get("contentType")
        entry_fqid = data.get("entry")
        if not (comment_text or content_type or entry_fqid):
            return Response(
                {"detail": "Missing required fields: comment, contentType, entry"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if content_type != "text/plain":
            return Response({"detail": "Only text/plain content is supported for comments"}, status=status.HTTP_400_BAD_REQUEST)

        entry = get_object_or_404(Entry, fqid=entry_fqid)
        verify_entry_read_access_or_error(entry, request, user_knows_url=True)
        if request.user == author.user:
            comment = Comment(
                author=author,
                entry=entry,
                content_type=content_type,
                content=comment_text,
            )
            comment.save(base_url=f"{request.scheme}://{request.get_host()}")
            serializer = CommentSerializer(comment, context={"request": request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        else:
            return Response(
                {"error": "Permission denied — cannot post as another author"},
                status=403,
            )

# commented_author_fqid: list comments by an author (by FQID) (paginated)
@extend_schema(
    tags=["Comments"],
    summary="List comments made by an author (by FQID)",
    description="GET: Return comments authored by the given author (identified by FQID). Paginated.\n\nExample: GET api/authors/http://127.0.0.1:8000/api/authors/1/commented",
    parameters=[OpenApiParameter("author_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Author FQID")],
    responses={
        200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Paginated comments list", examples=[
            OpenApiExample("Author commented (by FQID) example", value={
                "type": "comments",
                "page_number": 1,
                "size": 50,
                "count": 4,
                "src": [
                    {
                        "type": "comment",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/1",
                            "host": "http://127.0.0.1:8000/api/",
                            "displayName": "User 1",
                            "github": "https://github.com/user1",
                            "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                            "web": "http://127.0.0.1:8000/authors/user1/"
                        },
                        "comment": "Comment 3 on Post 2",
                        "content_type": "text/plain",
                        "published": "2025-11-03T08:17:06.716617Z",
                        "id": "http://127.0.0.1:8000/api/authors/1/commented/7",
                        "entry": "http://127.0.0.1:8000/api/authors/3/entries/2",
                        "likes": {
                            "type": "likes",
                            "page_number": 1,
                            "size": 50,
                            "count": 10,
                            "src": [
                                {
                                    "type": "like",
                                    "author": {
                                        "type": "author",
                                        "id": "http://127.0.0.1:8000/api/authors/1",
                                        "host": "http://127.0.0.1:8000/api/",
                                        "displayName": "User 1",
                                        "github": "https://github.com/user1",
                                        "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                                        "web": "http://127.0.0.1:8000/authors/user1/"
                                    },
                                    "published": "2025-11-03T08:17:06.930824Z",
                                    "id": "http://127.0.0.1:8000/api/authors/1/liked/228",
                                    "object": "http://127.0.0.1:8000/api/authors/1/commented/7"
                                },
                                # more likes...
                            ],
                            "web": "http://127.0.0.1:8000/authors/3/entries/2",
                            "id": "http://127.0.0.1:8000/api/authors/3/entries/2/comments/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F1%2Fcommented%2F7/likes"
                        }
                    },
                    # more comments...
                ],
                "web": "http://127.0.0.1:8000/authors/user1",
                "id": "http://127.0.0.1:8000/api/authors/1/commented"
            }, response_only=True)
        ]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required", examples=[
            OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)
        ])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def commented_author_fqid(request: Request, author_fqid: str):
    author = get_object_or_404(Author, fqid=author_fqid)
    comments = Comment.objects.filter(author=author).order_by("-published")
    if request.user != author.user:
        viewer = Author.objects.filter(user__username=request.user.username).first()
        accessible_entries = Entry.get_entries(viewer, include_self=True)
        comments = comments.filter(entry__in=accessible_entries).select_related("entry")
    else:
        # if the request is coming from the author themselves, only filter out deleted entries
        comments = comments.filter(entry__deleted=False).select_related("entry")
    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(comments, request)

    return paginator.get_paginated_response(
        CommentSerializer(page, many=True, context={"request": request}).data,
        type="comments",
        id=f"{author.fqid}/commented",
        web=author.get_web(),
    )

# commented_serial: get a single comment by serial
@extend_schema(
    tags=["Comments"],
    summary="Get a single comment by serial",
    description="GET: Retrieve a single comment by the author's serial ID and the comment's serial id.\n\nExample usage: GET http://127.0.0.1:8000/api/authors/1/commented/41",
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Author serial id"),
        OpenApiParameter("comment_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Comment serial id")
    ],
    responses={
        200: OpenApiResponse(response=CommentSerializer, description="A single comment object", examples=[
            OpenApiExample("Comment serial example", value={
                "type": "comment",
                "author": {
                    "type": "author",
                    "id": "http://127.0.0.1:8000/api/authors/1",
                    "host": "http://127.0.0.1:8000/api/",
                    "displayName": "User 1",
                    "github": "https://github.com/1",
                    "profileImage": "[http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1](http://127.0.0.1:8000/https:/i.pravatar.cc/150?img=1)",
                    "web": "http://127.0.0.1:8000/authors/1/"
                },
                "comment": "Sick Olde English",
                "content_type": "text/markdown",
                "published": "2025-10-20T09:58:14.152551Z",
                "id": "http://127.0.0.1:8000/api/authors/1/commented/41",
                "entry": "http://127.0.0.1:8000/api/authors/1/entries/20",
                "likes": {
                    "type": "likes",
                    "page_number": 1,
                    "size": 50,
                    "count": 0,
                    "src": [],
                    "web": "http://127.0.0.1:8000/authors/1",
                    "id": "http://127.0.0.1:8000/api/authors/1/liked"
                }
            }, response_only=True)
        ]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required", examples=[
            OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)
        ]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Comment not found", examples=[
            OpenApiExample("Not found", value={"detail": "No Author matches the given query."}, response_only=True)
        ])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def commented_serial(request: Request, author_serial: int, comment_serial: int):
    comment = get_object_or_404(Comment, author__id=author_serial, pk=comment_serial)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(comment.entry, request, user_knows_url=False)
    return Response(CommentSerializer(comment, context={"request": request}).data)


# commented_fqid: get comment by FQID
# ***TO COMPLETE!***
@extend_schema(
    tags=["Comments"],
    summary="Get a single comment by FQID",
    description=(
        "GET: Retrieve a single comment by its fully-qualified ID (FQID), without needing to specify any user.\n\n"
        "Example usage: GET http://127.0.0.1:8000/api/authors/user1/commented/40 \n\n"
        "Send a GET request with the comment's FQID (unique node url) in the path with optional paging query params: e.g. ?page_number=1&size=10\n"
        "Why to use: this would be used if you have retrieved certain comment FQID's and just want to get them irrespective of the author.\n"
    ),
    parameters=[OpenApiParameter("comment_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Comment FQID")],
    responses={
        200: OpenApiResponse(response=CommentSerializer, description="A single comment object", examples=[
            OpenApiExample("Comment by FQID example", value={
                "type": "comment",
                "author": {
                    "type": "author",
                    "id": "http://127.0.0.1:8000/api/authors/1",
                    "host": "http://127.0.0.1:8000/api/",
                    "displayName": "User 1",
                    "github": "https://github.com/1",
                    "profileImage": "[http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1](http://127.0.0.1:8000/https:/i.pravatar.cc/150?img=1)",
                    "web": "http://127.0.0.1:8000/authors/1/"
                },
                "comment": "fdsfds",
                "content_type": "text/plain",
                "published": "2025-10-20T09:29:51.571516Z",
                "id": "http://127.0.0.1:8000/api/authors/1/commented/40",
                "entry": "http://127.0.0.1:8000/api/authors/8/entries/17",
                "likes": {
                    "type": "likes",
                    "page_number": 1,
                    "size": 50,
                    "count": 0,
                    "src": [],
                    "web": "http://127.0.0.1:8000/authors/1",
                    "id": "http://127.0.0.1:8000/api/authors/1/liked"
                }
            }, response_only=True)
        ]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required", examples=[
            OpenApiExample("Unauthenticated or invalid authentication", value={"detail": "Invalid username/password."}, response_only=True)
        ]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Comment not found", examples=[
            OpenApiExample("Not found", value={"detail": "No Author matches the given query."}, response_only=True)
        ])
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def commented_fqid(request: Request, comment_fqid: str):
    comment = get_object_or_404(Comment, fqid=comment_fqid)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(comment.entry, request, user_knows_url=False)
    return Response(CommentSerializer(comment, context={"request": request}).data)


# likes

# likes_entry_serial: list likes for an entry (paginated)
@extend_schema(
    tags=["Likes"],
    summary="List likes for an entry",
    description=(
        "GET: Return a paginated list of likes for the specified entry. This shows *who liked this entry*.\n\n"
        "When to use: when you want to get a get likes on a specific entry by a specific author.\n\n"
        "Why to use: this would be used if you need likes on a specific entry of an author"
        "How to use: Send a GET request with the author's serial (username) and the entry serial in the path with optional paging query params: e.g. GET /service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes?page=<page>&size=<size>"
        "Example usage: GET http://127.0.0.1:8000/api/authors/1/entries/20/likes returns\n\n"
        "Pagination: use `page` and `size`. The response is a wrapper with `type: 'likes'`, an array `likes`, and paginator metadata (`count`, `next`, `previous`)."
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
        OpenApiParameter("entry_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local entry serial id"),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number"),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page"),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated likes wrapper (type='likes').",
            examples=[
                OpenApiExample(
                    "Likes paginated example",
                    value={
                        "type": "likes",
                        "page_number": 1,
                        "size": 50,
                        "count": 5,
                        "src": [
                            {
                                "type": "like",
                                "author": {
                                    "type": "author",
                                    "id": "http://127.0.0.1:8000/api/authors/10",
                                    "host": "http://127.0.0.1:8000/api/",
                                    "displayName": "User 10",
                                    "github": "https://github.com/user10",
                                    "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D10",
                                    "web": "http://127.0.0.1:8000/authors/user10/"
                                },
                                "published": "2025-11-03T18:14:16.244952Z",
                                "id": "http://127.0.0.1:8000/api/authors/10/liked/158",
                                "object": "http://127.0.0.1:8000/api/authors/1/entries/20"
                            },
                            # more likes...
                        ],
                        "web": "http://127.0.0.1:8000/authors/1/entries/20",
                        "id": "http://127.0.0.1:8000/api/authors/1/entries/20/likes"
                    },
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required for friends-only entries", examples=[
            OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)
        ]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Entry not found", examples=[
            OpenApiExample("Not found", value={    "detail": "No Entry matches the given query."}, response_only=True)
        ]),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def likes_entry_serial(request: Request, author_serial: int, entry_serial: int):
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)
    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(
        Like.objects.filter(
            object=entry.fqid, object_type=ContentType.objects.get_for_model(Entry)
        )
        .order_by("-published")
        .all(),
        request,
    )
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{entry.fqid}/likes",
        entry.fqid.replace("/api/", "/", 1),
    )

# likes_entry_fqid: list likes for an entry by FQID (paginated)
@extend_schema(
    tags=["Likes"],
    summary="List likes for an entry (by FQID)",
    description=(
        "GET: Return likes for an entry identified by its fully-qualified ID (FQID).\n\n"
        "Why to use: see who liked a given entry by fqid (remote or local)."
        "How to use: GET //127.0.0.1:8000/api/entries/{ENTRY_FQID}/likes. Use when you only have the entry URL (FQID) rather than local serials. Pagination and visibility rules are the same as the serial-based endpoint."
        "Example usage: GET //127.0.0.1:8000/api/entries/http://127.0.0.1:8000/api/authors/1/entries/20/likes"
    ),
    parameters=[
        OpenApiParameter("entry_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Fully-qualified entry ID (FQID)"),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number"),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page"),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated likes wrapper (type='likes').",
            examples=[
                OpenApiExample("Valid - likes by FQID", value={
                        "type": "likes",
                        "page_number": 1,
                        "size": 50,
                        "count": 5,
                        "src": [
                            {
                                "type": "like",
                                "author": {
                                    "type": "author",
                                    "id": "http://127.0.0.1:8000/api/authors/10",
                                    "host": "http://127.0.0.1:8000/api/",
                                    "displayName": "User 10",
                                    "github": "https://github.com/user10",
                                    "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D10",
                                    "web": "http://127.0.0.1:8000/authors/user10/"
                                },
                                "published": "2025-11-03T18:14:16.244952Z",
                                "id": "http://127.0.0.1:8000/api/authors/10/liked/158",
                                "object": "http://127.0.0.1:8000/api/authors/1/entries/20"
                            }, 
                            # more likes...
                        ],
                        "web": "http://127.0.0.1:8000/authors/1/entries/20",
                        "id": "http://127.0.0.1:8000/api/authors/1/entries/20/likes"
                }, response_only=True)
            ],
        ),
        400: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Bad request", examples=[OpenApiExample("Invalid request", value={"detail":"Invalid request."}, response_only=True)]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Unauthenticated", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Entry not found", examples=[OpenApiExample("Not found", value={"detail": "No Entry matches the given query."}, response_only=True)]),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def likes_entry_fqid(request: Request, entry_fqid: str):
    entry = get_object_or_404(Entry, fqid=entry_fqid)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)
    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(
        Like.objects.filter(
            object=entry.fqid, object_type=ContentType.objects.get_for_model(Entry)
        )
        .order_by("-published")
        .all(),
        request,
    )
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{entry.fqid}/likes",
        entry.fqid.replace("/api/", "/", 1),
    )

# likes_comment: list likes for a comment (paginated) — valid & invalid examples
@extend_schema(
    tags=["Likes"],
    summary="List likes for a comment",
    description=(
        "Return a paginated list of likes from other authors on AUTHOR_SERIAL's entry ENTRY_SERIAL's comment COMMENT_FQID (who liked this comment)."
        "How to use: GET https://127.0.0.1:8000/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{COMMENT_FQID}/likes"
        "Why to use: if you want to get list of likes for a particular comment of which you have the FQID."
        "Example usage: GET http://127.0.0.1:8000/api/authors/8/entries/7/comments/http://127.0.0.1:8000/api/authors/1/commented/22/likes"
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH),
        OpenApiParameter("entry_serial", OpenApiTypes.INT, OpenApiParameter.PATH),
        OpenApiParameter("comment_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Percent-encoded comment FQID in path"),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated likes for the comment.",
            examples=[
                OpenApiExample("Valid - comment likes", value={
                    "type": "likes",
                    "page_number": 1,
                    "size": 50,
                    "count": 10,
                    "src": [
                        {
                            "type": "like",
                            "author": {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/9",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 9",
                                "github": "https://github.com/user9",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D9",
                                "web": "http://127.0.0.1:8000/authors/user9/"
                            },
                            "published": "2025-11-03T19:04:58.896497Z",
                            "id": "http://127.0.0.1:8000/api/authors/9/liked/360",
                            "object": "http://127.0.0.1:8000/api/authors/1/commented/22"
                        },
                        # more likes...
                    ],
                    "web": "http://127.0.0.1:8000/authors/8/entries/7",
                    "id": "http://127.0.0.1:8000/api/authors/8/entries/7/comments/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F1%2Fcommented%2F22/likes"}, response_only=True)
            ]
        ),
        400: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Bad request / invalid comment FQID", examples=[OpenApiExample("Bad comment fqid", value={"detail":"Invalid comment FQID."}, response_only=True)]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Unauthenticated for friends-only comment", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Comment or entry not founde, e.g. from request: GET http://127.0.0.1:8000/api/authors/8/entries/7/comments/http://127.0.0.1:8000/api/authors/1/commented/1/likes", examples=[OpenApiExample("Not found", value={"detail": "No Comment matches the given query."}, response_only=True)]),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def likes_comment(
    request: Request, author_serial: int, entry_serial: int, comment_fqid: str):
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)
    comment = get_object_or_404(Comment, fqid=comment_fqid, entry=entry)
    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(
        Like.objects.filter(
            object=comment.fqid, object_type=ContentType.objects.get_for_model(Comment)
        )
        .order_by("-published")
        .all(),
        request,
    )
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{entry.fqid}/comments/{quote(comment.fqid, safe='')}/likes",
        entry.fqid.replace("/api/", "/", 1),
    )

# liked_author_serial: list things liked by author (paginated) — valid & invalid examples
@extend_schema(
    tags=["Likes"],
    summary="List things liked by an author",
    description=(
        "Return a paginated list of objects the author has liked (their 'liked' collection)."
        "Why to use: to see things liked by an author (AUTHOR_SERIAL), i.e. their liked collection."
        "How to use: GET http://127.0.0.1:8000/api/authors/{AUTHOR_SERIAL}/liked"
        "Example usage: GET http://127.0.0.1:8000/api/authors/1/liked"
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated 'liked' wrapper.",
            examples=[
                OpenApiExample("Valid - liked list", value={
                    "type": "likes",
                    "page_number": 1,
                    "size": 50,
                    "count": 44,
                    "src": [
                        {
                            "type": "like",
                            "author": {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/1",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 1",
                                "github": "https://github.com/user1",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                                "web": "http://127.0.0.1:8000/authors/user1/"
                            },
                            "published": "2025-11-03T19:04:58.962271Z",
                            "id": "http://127.0.0.1:8000/api/authors/1/liked/447",
                            "object": "http://127.0.0.1:8000/api/authors/8/commented/33"
                        },
                        # more likes...
                    ],
                    "web": "http://127.0.0.1:8000/authors/user1",
                    "id": "http://127.0.0.1:8000/api/authors/1/liked"
                }, response_only=True)
            ]
        ),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required (must be the author)", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        403: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Forbidden", examples=[OpenApiExample("Forbidden", value={"detail":"Forbidden."}, response_only=True)]),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def liked_author_serial(request: Request, author_serial: int):
    author = get_object_or_404(Author, pk=author_serial)

    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(Like.get_accessible_author_likes(author, request.user), request)
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{author.fqid}/liked",
        author.get_web(),
    )


# liked_author_fqid: list liked by author (by FQID) — valid & invalid examples
@extend_schema(
    tags=["Likes"],
    summary="List things liked by an author (by FQID)",
    description=(
        "Return paginated list of things liked by the author identified by FQID."
        "How to use: GET http://127.0.0.1:8000/api/authors/{AUTHOR_FQID}/liked"
        "Example usage: GET http://127.0.0.1:8000/api/authors/http://127.0.0.1:8000/api/authors/2/liked"
    ),
    parameters=[
        OpenApiParameter("author_fqid", OpenApiTypes.STR, OpenApiParameter.PATH),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY),
    ],
    responses={
        200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Paginated liked items list", examples=[OpenApiExample("Valid - liked by fqid", value={
            "type": "likes",
            "page_number": 1,
            "size": 50,
            "count": 47,
            "src": [
                {
                    "type": "like",
                    "author": {
                        "type": "author",
                        "id": "http://127.0.0.1:8000/api/authors/2",
                        "host": "http://127.0.0.1:8000/api/",
                        "displayName": "User 2",
                        "github": "https://github.com/user2",
                        "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D2",
                        "web": "http://127.0.0.1:8000/authors/user2/"
                    },
                    "published": "2025-11-03T19:04:58.961386Z",
                    "id": "http://127.0.0.1:8000/api/authors/2/liked/446",
                    "object": "http://127.0.0.1:8000/api/authors/8/commented/33"
                },
                # more likes...
            ],
            "web": "http://127.0.0.1:8000/authors/user2",
            "id": "http://127.0.0.1:8000/api/authors/2/liked"
        }, response_only=True)]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def liked_author_fqid(request: Request, author_fqid: str):
    author = get_object_or_404(Author, fqid=author_fqid)

    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(Like.get_accessible_author_likes(author, request.user), request)
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{author.fqid}/liked",
        author.get_web(),
    )

# like_serial: get a single like by serial — valid & invalid examples
@extend_schema(
    tags=["Likes"],
    summary="Get a single like object (by serial)",
    description=(
        "Return a single like object by its serial id for a given author."
        "How to use: GET http://127.0.0.1:8000/api/authors/{AUTHOR_SERIAL}/liked/{LIKE_SERIAL}"
        "Example usage: GET http://127.0.0.1:8000/api/authors/5/liked/450"
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH),
        OpenApiParameter("like_serial", OpenApiTypes.INT, OpenApiParameter.PATH),
    ],
    responses={
        200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="A like object.", examples=[
            OpenApiExample("Valid - like object", value={
                "type": "like",
                "author": {
                    "type": "author",
                    "id": "http://127.0.0.1:8000/api/authors/5",
                    "host": "http://127.0.0.1:8000/api/",
                    "displayName": "User 5",
                    "github": "https://github.com/user5",
                    "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D5",
                    "web": "http://127.0.0.1:8000/authors/user5/"
                },
                "published": "2025-11-03T19:04:58.964869Z",
                "id": "http://127.0.0.1:8000/api/authors/5/liked/450",
                "object": "http://127.0.0.1:8000/api/authors/8/commented/33"
            }, response_only=True)
        ]),
        400: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Invalid like (missing content_object)", examples=[OpenApiExample("Bad like", value={"status":"bad like object"}, response_only=True)]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Like not found", examples=[OpenApiExample("Not found", value={"detail": "No Like matches the given query."}, response_only=True)]),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def like_serial(request: Request, author_serial: int, like_serial: int):
    like = get_object_or_404(Like, author__id=author_serial, pk=like_serial)
    if not like.content_object:
        return Response({"detail": "Like source object not found"}, status=status.HTTP_404_NOT_FOUND)

    if like.object_type == ContentType.objects.get_for_model(Comment):
        entry = like.content_object.entry
    else:
        entry = like.content_object

    verify_entry_read_access_or_error(entry, request, user_knows_url=False)

    return Response(LikeSerializer(like, context={"request": request}).data)


# like_fqid: get a single like by FQID — valid & invalid examples
@extend_schema(
    tags=["Likes"],
    summary="Get a single like object (by FQID)",
    description=(
        "Return a single like object identified by its fully-qualified ID (FQID)."
        "How to use: GET http://127.0.0.1:8000/api/liked/{LIKE_FQID}"
        "Example usage: GET http://127.0.0.1:8000/api/liked/http://127.0.0.1:8000/api/authors/5/liked/450"
    ),
    parameters=[OpenApiParameter("like_fqid", OpenApiTypes.STR, OpenApiParameter.PATH)],
    responses={
        200: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Like object", examples=[OpenApiExample("Like by FQID", value={
            "type": "like",
            "author": {
                "type": "author",
                "id": "http://127.0.0.1:8000/api/authors/5",
                "host": "http://127.0.0.1:8000/api/",
                "displayName": "User 5",
                "github": "https://github.com/user5",
                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D5",
                "web": "http://127.0.0.1:8000/authors/user5/"
            },
            "published": "2025-11-03T19:04:58.964869Z",
            "id": "http://127.0.0.1:8000/api/authors/5/liked/450",
            "object": "http://127.0.0.1:8000/api/authors/8/commented/33"
        }, response_only=True)]),
        400: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Invalid like (missing content_object)", examples=[OpenApiExample("Bad like", value={"status":"bad like object"}, response_only=True)]),
        401: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Authentication required", examples=[OpenApiExample("Unauthenticated", value={"detail":"Authentication credentials were not provided."}, response_only=True)]),
        404: OpenApiResponse(response=OpenApiTypes.OBJECT, description="Like not found", examples=[OpenApiExample("Not found", value={"detail": "No Like matches the given query."}, response_only=True)]),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def like_fqid(request: Request, like_fqid: str):
    like = get_object_or_404(Like, fqid=like_fqid)
    if not like.content_object:
        return Response({"detail": "Like source object not found"}, status=status.HTTP_404_NOT_FOUND)

    if like.object_type == ContentType.objects.get_for_model(Comment):
        entry = like.content_object.entry
    else:
        entry = like.content_object
    
    verify_entry_read_access_or_error(entry, request, user_knows_url=False)

    return Response(LikeSerializer(like, context={"request": request}).data)


# Followers API
# The following follower_list() was written with completion assistance from Google, Gemini, 2025-10-20
# This view is for public consumption and does not need authentication

# follower_list by AUTHOR_SERIAL (GET)
@extend_schema(
    tags=["Followers"],
    summary="List author followers",
    description=(
        "GET: Return a list of authors who are followers of the given local author (only those with an accepted follow status).\n\n"
        "When to use:\n - Use this endpoint when you want to display or examine the set of accepted followers for a local author.\n\n"
        "How to use:\n - e.g. GET /127.0.0.1:8000/api/authors/2/followers.\n This endpoint supports both local and remote follower entries.\n\n"
        "Why to use:\n - Use this for read-only follower lists. This endpoint is NOT used to add or remove followers; that is handled by the specific follower endpoint.\n\n"
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id")
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Wrapper object containing type 'followers' & an array of follower author objects.",
            examples=[
                OpenApiExample(
                    "Example followers list request (GET http://127.0.0.1:8000/api/authors/1/followers)",
                    value={
                        "type": "followers",
                        "followers": [
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/2",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 2",
                                "github": "https://github.com/user2",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D2",
                                "web": "http://127.0.0.1:8000/authors/user2/"
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/6",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 6",
                                "github": "https://github.com/user6",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D6",
                                "web": "http://127.0.0.1:8000/authors/user6/"
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/7",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 7",
                                "github": "https://github.com/user7",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D7",
                                "web": "http://127.0.0.1:8000/authors/user7/"
                            }
                        ]
                    },
                    response_only=True,
                ),
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Author not found (invalid author_serial).",
            examples=[
                OpenApiExample("Not found example", value={"detail": "No Author matches the given query."}, response_only=True)
            ],
        ),
    }
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def follower_list(request: Request, author_serial: int):
    """
    Handles GET for the followers list.
    """
    author = get_object_or_404(Author, pk=author_serial)

    followers = Author.objects.filter(
        follows__following=author, follows__status="ACCEPTED"
    )

    serializer = AuthorSerializer(followers, many=True, context={"request": request})
    return Response({"type": "followers", "followers": serializer.data})

# specific_follower: get a specific follower (FOREIGN_AUTHOR_FQID) of author (AUTHOR_SERIAL)
@extend_schema(
    tags=["Followers"],
    summary="Check, add, or remove a specific follower",
    description=(
        "GET: Check whether FOREIGN_AUTHOR_FQID is an accepted follower of AUTHOR_SERIAL. Returns the follower author object if the relationship exists, otherwise 404.\n\n"
        "PUT: Add the foreign author (by FQID) as an accepted follower of the local author. Only allowed for the local author (authentication required).\n\n"
        "DELETE: Remove the foreign author as a follower of the local author. Same restrictions as PUT.\n\n"    
        "Notes about foreign_author_fqid: The path parameter MUST be a percent-encoded full URL of the foreign author (example shown below).\n\n"
        "Examples of percent-encoded path:\n"
        "GET http://127.0.0.1:8000/api/authors/6/followers/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F1\n\n"
    ),
    parameters=[
        OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Local author serial id"),
        OpenApiParameter("foreign_author_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Percent-encoded fully-qualified ID (FQID) of the foreign author")
    ],
    responses={
        200: OpenApiResponse(
            response=AuthorSerializer,
            description="Return the follower author object when GET check succeeds.",
            examples=[
                OpenApiExample(
                    "Example GET follower exists (GET http://127.0.0.1:8000/api/authors/6/followers/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F1)",
                    value={
                        "type": "author",
                        "id": "http://127.0.0.1:8000/api/authors/1",
                        "host": "http://127.0.0.1:8000/api/",
                        "displayName": "User 1",
                        "github": "https://github.com/user1",
                        "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                        "web": "http://127.0.0.1:8000/authors/user1/"
                    },
                    response_only=True
                )
            ],
        ),
        204: OpenApiResponse(
            response=OpenApiTypes.NONE,
            description="PUT or DELETE successful - no content returned (204)."
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for PUT/DELETE.",
            examples=[
                OpenApiExample("Unauthenticated example", value={"detail":"Authentication credentials were not provided."}, response_only=True)
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Forbidden - remote requests or unauthorized user attempts to modify followers.",
            examples=[
                OpenApiExample(
                    "Forbidden due to remote Basic auth",
                    value={},
                    response_only=True
                ),
                OpenApiExample(
                    "Forbidden due to owner mismatch",
                    value={"error": "Permission denied - cannot modify another author's followers"},
                    response_only=True
                )
            ]
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Either the author, the foreign author FQID, or the follower relationship was not found.",
            examples=[
                OpenApiExample("Author not found example", value={"detail": "No Author matches the given query."}, response_only=True),
                OpenApiExample("Follower check not found (not a follower)", value={"detail": "No Author matches the given query."}, response_only=True)
            ]
        ),
    }
)
@api_view(["GET", "PUT", "DELETE"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def specific_follower(request: Request, author_serial: int, foreign_author_fqid: str):
    """
    Handles GET, PUT, and DELETE for a specific follower relationship.
    """
    author = get_object_or_404(Author, pk=author_serial)
    foreign_author_id = unquote(foreign_author_fqid)
    foreign_author = get_object_or_404(Author, fqid=foreign_author_id)

    if request.method == "GET":
        # if FOREIGN_AUTHOR_FQID is a follower of AUTHOR_SERIAL
        try:
            # Check if an accepted follow relationship exists by trying to get it
            Follow.objects.get(
                following=author, follower=foreign_author, status="ACCEPTED"
            )
            # If it exists, serialize the FOREIGN author (the follower)
            serializer = AuthorSerializer(foreign_author, context={"request": request})
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Follow.DoesNotExist:
            # If the relationship does not exist, return 404
            return Response(status=status.HTTP_404_NOT_FOUND)

    # only local requests are allowed for PUT and DELETE
    if isinstance(request.successful_authenticator, BasicAuthentication):
        return Response(status=status.HTTP_403_FORBIDDEN)

    if author.user.username != request.user.username:
        return Response(
            {"error": "Permission denied - cannot modify another author's followers"},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "PUT":
        # Add FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL (must be authenticated)
        follow, created = Follow.objects.get_or_create(
            follower=foreign_author, following=author
        )
        follow.status = "ACCEPTED"
        follow.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    elif request.method == "DELETE":
        # remove FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL
        follow_rel = get_object_or_404(
            Follow, following=author, follower=foreign_author
        )
        follow_rel.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
