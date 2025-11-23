"""
author_apis.py

API endpoints for author retrieval, updates, and listings.

Endpoints:
- /service/api/authors/{AUTHOR_SERIAL}/
    - GET [local]: retrieve AUTHOR_SERIAL's profile
    - PUT [local]: update AUTHOR_SERIAL's profile

- /service/api/authors/{AUTHOR_FQID}/
    - GET [remote]: retrieve AUTHOR_FQID's profile

- /service/api/authors/
    - GET [local, remote]: retrieve all profiles on the node (paginated)
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse

from ..models import Author
from ..serializers import AuthorSerializer, AuthorResultsSetPagination


# ---------------------------------------------------------------------------- #
#                         Single local author by serial                        #
#                                  (GET, PUT)                                  #
# ---------------------------------------------------------------------------- #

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
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local author serial id",
        ),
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
                        "web": "http://localhost:8000/authors/1/",
                    },
                    response_only=True,
                ),
                OpenApiExample(
                    "Example successful PUT request (PUT http://127.0.0.1:8000/api/authors/1/ Content-Type: application/json",
                    value={"displayName": "Jon Snow", "github": "https://github.com/snow"},
                    request_only=True,
                ),
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Validation error (invalid PUT body).",
            examples=[
                OpenApiExample(
                    "Invalid PUT body example",
                    value={"displayName": ["This field may not be blank."]},
                    response_only=True,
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
                    response_only=True,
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
                    response_only=True,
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
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET", "PUT"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def author_serial(request: Request, author_serial: int):
    """
    GET: Retrieve local author's public profile.
    PUT: Update the authenticated author's profile information.
    Endpoint: /service/api/authors/{AUTHOR_SERIAL}/
    """
    author = get_object_or_404(Author, pk=author_serial)

    if request.method == "GET":
        serializer = AuthorSerializer(author, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    elif request.method == "PUT":
        # Ensure user is authenticated
        if not request.user.is_authenticated:
            return Response(
                {"detail": "Authentication credentials were not provided."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # Prevent users from updating another author's profile
        if request.user != author.user:
            return Response(
                {"error": "Permission denied — cannot edit another authors profile"},
                status=status.HTTP_403_FORBIDDEN,
            )
        # check for attempts to modify read-only/protected fields
        protected = {"id", "web", "user", "is_admin"}
        incoming_keys = {str(key) for key in request.data.keys()}
        forbidden = protected.intersection(incoming_keys)
        if forbidden:
            return Response(
                {
                    "error": "Attempt to modify read-only/protected fields",
                    "fields": list(forbidden),
                },
                status=status.HTTP_400_BAD_REQUEST,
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


# ---------------------------------------------------------------------------- #
#                         Single remote author by FQID                         #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        OpenApiParameter(
            "author_fqid",
            OpenApiTypes.STR,
            OpenApiParameter.PATH,
            description="Fully-qualified author ID (FQID)",
        )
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
                        "web": "http://127.0.0.1:8000/authors/2/",
                    },
                    response_only=True,
                )
            ],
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
                OpenApiExample(
                    "Not found example",
                    value={"detail": "No Author matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def author_fqid(request: Request, author_fqid: str):
    """
    GET: Retrieve remote author's public profile.
    Endpoint: /service/api/authors/{AUTHOR_FQID}/
    """
    author = get_object_or_404(Author, fqid=author_fqid)
    serializer = AuthorSerializer(author, context={"request": request})
    return Response(serializer.data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------- #
#                                  Author list                                 #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
            required=False,
        ),
        OpenApiParameter(
            name="size",
            type=OpenApiTypes.INT,
            location=OpenApiParameter.QUERY,
            description="Number of items per page.",
            required=False,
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
                        "authors": [
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/1",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 1",
                                "github": "https://github.com/1",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                                "web": "http://127.0.0.1:8000/profile/1/",
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/10",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 10",
                                "github": "https://github.com/10",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D10",
                                "web": "http://127.0.0.1:8000/profile/10/",
                            },
                            # 3rd author object...
                        ],
                    },
                    response_only=True,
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
                        "authors": [
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/3",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 3",
                                "github": "https://github.com/3",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D3",
                                "web": "http://127.0.0.1:8000/profile/3/",
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/4",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 4",
                                "github": "https://github.com/4",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D4",
                                "web": "http://127.0.0.1:8000/profile/4/",
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/5",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 5",
                                "github": "https://github.com/5",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D5",
                                "web": "http://127.0.0.1:8000/profile/5/",
                            },
                        ],
                    },
                    response_only=True,
                ),
            ],
        ),
    },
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
    paginator = AuthorResultsSetPagination()
    page = paginator.paginate_queryset(authors, request)
    serializer = AuthorSerializer(page, many=True, context={"request": request})

    api_url = f"{request.build_absolute_uri('/api/authors')}"

    return paginator.get_paginated_response(serializer.data, "authors", api_url)
