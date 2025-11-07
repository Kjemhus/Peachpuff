"""
follower_apis.py

API endpoints for creating, retrieving, and listing follower/following relationships.

Endpoints:
- /service/api/authors/{AUTHOR_SERIAL}/following
    - GET [local]: retrieve all authors who AUTHOR_SERIAL is following

- /service/api/authors/{AUTHOR_SERIAL}/following/{FOREIGN_AUTHOR_FQID}
    - GET [local]: check if AUTHOR_SERIAL is following FOREIGN_AUTHOR_FQID
    - PUT [local]: create a follow request from AUTHOR_SERIAL to FOREIGN_AUTHOR_FQID
    - DELETE [local]: AUTHOR_SERIAL unfollows FOREIGN_AUTHOR_FQID

- /service/api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID}
    - GET [local, remote]: check if FOREIGN_AUTHOR_FQID is a follower of AUTHOR_SERIAL
    - PUT [local]: accept FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL
    - DELETE [local]: remove FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL

- /service/api/authors/{AUTHOR_SERIAL}/follow_requests
    - GET [local]: check who wants to follow AUTHOR_SERIAL
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from urllib.parse import unquote

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse

from ..models import Author, Follow
from ..serializers import AuthorSerializer


# ---------------------------------------------------------------------------- #
#                            Follower list by serial                           #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local author serial id",
        )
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
                                "web": "http://127.0.0.1:8000/authors/user2/",
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/6",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 6",
                                "github": "https://github.com/user6",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D6",
                                "web": "http://127.0.0.1:8000/authors/user6/",
                            },
                            {
                                "type": "author",
                                "id": "http://127.0.0.1:8000/api/authors/7",
                                "host": "http://127.0.0.1:8000/api/",
                                "displayName": "User 7",
                                "github": "https://github.com/user7",
                                "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D7",
                                "web": "http://127.0.0.1:8000/authors/user7/",
                            },
                        ],
                    },
                    response_only=True,
                ),
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Author not found (invalid author_serial).",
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
# Sandra: The following follower_list() was written with completion assistance from Google, Gemini, 2025-10-20
# This view is for public consumption and does not need authentication
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def follower_list(request: Request, author_serial: int):
    """
    Handles GET for the followers list.
    """
    author = get_object_or_404(Author, pk=author_serial)

    followers = Author.objects.filter(follows__following=author, follows__status="ACCEPTED")

    serializer = AuthorSerializer(followers, many=True, context={"request": request})
    return Response({"type": "followers", "followers": serializer.data})


# ---------------------------------------------------------------------------- #
#                             Follower relationship                            #
#                              (GET, PUT, DELETE)                              #
# ---------------------------------------------------------------------------- #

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
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local author serial id",
        ),
        OpenApiParameter(
            "foreign_author_fqid",
            OpenApiTypes.STR,
            OpenApiParameter.PATH,
            description="Percent-encoded fully-qualified ID (FQID) of the foreign author",
        ),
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
                        "web": "http://127.0.0.1:8000/authors/user1/",
                    },
                    response_only=True,
                )
            ],
        ),
        204: OpenApiResponse(
            response=OpenApiTypes.NONE,
            description="PUT or DELETE successful - no content returned (204).",
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for PUT/DELETE.",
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
            description="Forbidden - remote requests or unauthorized user attempts to modify followers.",
            examples=[
                OpenApiExample("Forbidden due to remote Basic auth", value={}, response_only=True),
                OpenApiExample(
                    "Forbidden due to owner mismatch",
                    value={"error": "Permission denied - cannot modify another author's followers"},
                    response_only=True,
                ),
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Either the author, the foreign author FQID, or the follower relationship was not found.",
            examples=[
                OpenApiExample(
                    "Author not found example",
                    value={"detail": "No Author matches the given query."},
                    response_only=True,
                ),
                OpenApiExample(
                    "Follower check not found (not a follower)",
                    value={"detail": "No Author matches the given query."},
                    response_only=True,
                ),
            ],
        ),
    },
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
            Follow.objects.get(following=author, follower=foreign_author, status="ACCEPTED")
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
        follow, created = Follow.objects.get_or_create(follower=foreign_author, following=author)
        follow.status = "ACCEPTED"
        follow.save()
        return Response(status=status.HTTP_204_NO_CONTENT)

    elif request.method == "DELETE":
        # remove FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL
        follow_rel = get_object_or_404(Follow, following=author, follower=foreign_author)
        follow_rel.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
