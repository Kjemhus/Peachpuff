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

 - /service/api/authors/{AUTHOR_SERIAL}/followers
    - GET [local]: retrieve all authors who are followers of AUTHOR_SERIAL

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
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from urllib.parse import unquote

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse

from ..models import Author, Follow, ForeignNode
from ..serializers import AuthorSerializer, StandardResultsSetPagination
from .utils import send_to_inbox

from django.core.exceptions import ValidationError 
from django.db import IntegrityError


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
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
#  All requests must be authenticated for AUTHOR_SERIAL [local]
@permission_classes([IsAuthenticated])
def follower_list(request: Request, author_serial: int):
    """
    Handles GET for the followers list.
    """

    author = get_object_or_404(Author, pk=author_serial)

    if author.user != request.user:
        return Response(
            {"error": "Permission denied - cannot modify another author's followers"},
            status=status.HTTP_403_FORBIDDEN,
        )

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
        "GET [local, remote]: Check whether FOREIGN_AUTHOR_FQID is an accepted follower of AUTHOR_SERIAL. Returns the follower author object if the relationship exists, otherwise 404.\n\n"
        "- **Local GET**: Session-authenticated users can check any follower relationship for authors they have permission to view.\n"
        "- **Remote GET**: Remote nodes (BasicAuth) can check if their own authors are followers of local authors. The authenticated foreign node can only query about authors from their own node.\n\n"
        "PUT [local]: Add the foreign author (by FQID) as an accepted follower of the local author. Only allowed for the local author (session authentication required).\n\n"
        "DELETE [local]: Remove the foreign author as a follower of the local author (soft delete - sets status to DECLINED). Same restrictions as PUT.\n\n"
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
            description="Return the follower author object when GET check succeeds (local or remote).",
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
            description="Authentication required for all methods.",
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
            description="Forbidden - various authorization failures.",
            examples=[
                OpenApiExample(
                    "Remote node using PUT/DELETE",
                    value={"error": "Remote nodes can only use GET on this endpoint"},
                    response_only=True
                ),
                OpenApiExample(
                    "Unregistered foreign node",
                    value={"error": "Only registered foreign nodes can access this endpoint"},
                    response_only=True
                ),
                OpenApiExample(
                    "Remote checking wrong author",
                    value={"error": "You can only check status for authors from your own node"},
                    response_only=True
                ),
                OpenApiExample(
                    "Local user - permission denied",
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
                    value={"detail": "Not found."},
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
    foreign_author_fqid = foreign_author_fqid.strip().rstrip("/")
    foreign_author = get_object_or_404(Author, fqid=foreign_author_id)


    # Remote is only allowed to GET if authenticated correctly
    # URL: ://service/api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID} (local author is being followed)
    # GET [local, remote] check if FOREIGN_AUTHOR_FQID is a follower of AUTHOR_SERIAL

    if isinstance(request.successful_authenticator, BasicAuthentication):
        # Remote node (BasicAuth) - only GET is allowed
        if request.method != "GET":
            return Response(
                {"error": "Remote nodes can only use GET on this endpoint"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Verify the remote node is authenticated via ForeignNode
        try:
            foreign_node = ForeignNode.objects.get(user=request.user)
        except ForeignNode.DoesNotExist:
            return Response(
                {"error": "Only registered foreign nodes can access this endpoint"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # FOREIGN_AUTHOR's server must be authenticated [remote]
        # Verify that the foreign_author belongs to the authenticated foreign_node
        if not foreign_author.fqid.startswith(foreign_node.url.rstrip("/")):
            return Response(
                {"error": "You can only check status for authors from your own node"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Check if the follow relationship exists
        try:
            Follow.objects.get(following=author, follower=foreign_author, status="ACCEPTED")
            serializer = AuthorSerializer(foreign_author, context={"request": request})
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Follow.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

    #else...:

    # --- Authentication + Authorization check ---
    if author.user != request.user:
        return Response(
            {"error": "Permission denied - cannot modify another author's followers"},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "GET":
        # if FOREIGN_AUTHOR_FQID is a follower of AUTHOR_SERIAL
        try:
            # Check if an accepted follow relationship exists by trying to get it
            Follow.objects.get(following=author, follower=foreign_author, status="ACCEPTED")
            # If it exists, serialize the FOREIGN author (the follower)
            serializer = AuthorSerializer(foreign_author, context={"request": request})
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Follow.DoesNotExist:
            # or means that the status is simply not ACCEPTED
            # If the relationship does not exist, return 404
            return Response(status=status.HTTP_404_NOT_FOUND)

    if request.method == "PUT":
        # # Add FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL (must be authenticated)
        try:
            # Add FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL
            follow, created = Follow.objects.get_or_create(follower=foreign_author, following=author)
            
            # This save() call is where the IntegrityError/ValidationError will be triggered
            follow.status = "ACCEPTED"
            follow.save()
        
            return Response(status=status.HTTP_204_NO_CONTENT)

        # CATCH the custom error raised by your model's save() method
        except ValidationError as e:
            # e.detail contains the error message(s)
            error_details = e.message_dict if hasattr(e, 'message_dict') else str(e)
        
            return Response(
                {"detail": "Follow request failed due to validation.", "errors": error_details},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # CATCH the raw database error as a fallback
        except IntegrityError:
            return Response(
                {"detail": "Follow request failed. The follow relationship may already exist or is invalid (e.g., self-follow)."},
                status=status.HTTP_400_BAD_REQUEST
            )

    elif request.method == "DELETE":
        try:
            # remove FOREIGN_AUTHOR_FQID as a follower of AUTHOR_SERIAL
            follow_rel = get_object_or_404(Follow, following=author, follower=foreign_author)
            # To deny follow request or revoke follow request once it's already been accepted.
            
            # You changed this from hard delete to soft delete
            follow_rel.status = "DECLINED" # Or "REMOVED"
            follow_rel.save()
            
            # THE FIX: Add the return statement
            return Response(status=status.HTTP_204_NO_CONTENT)
        except IntegrityError:
            return Response(
                {"detail": "Failed to update follow due to a database integrity issue."},
                status=status.HTTP_400_BAD_REQUEST
            )
    
# ---------------------------------------------------------------------------- #
#                            Following list by serial                          #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #
@extend_schema(
    tags=["Following"],
    summary="List authors the local author is following",
    description=(
        "GET: Return a list of authors who the given local author (AUTHOR_SERIAL) is following (only those with an accepted follow status).\n\n"
        "If the author is not following anyone, this endpoint will return an empty list `[]`.\n\n"
        "Security: All requests must be authenticated for the local author.\n\n"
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
            description="Wrapper object containing type 'following' & an array of author objects being followed.",
            examples=[
                OpenApiExample(
                    "Example following list request (GET http://127.0.0.1:8000/api/authors/1/following)",
                    value={
                        "type": "following",
                        "following": [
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
                            }
                        ],
                    },
                    response_only=True,
                ),
                OpenApiExample(
                    "Example following list (empty)",
                    value={
                        "type": "following",
                        "following": [],
                    },
                    response_only=True,
                ),
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication credentials were not provided.",
            examples=[
                OpenApiExample(
                    "Unauthenticated example",
                    value={"detail": "Authentication credentials were not provided."},
                    response_only=True,
                )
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
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def following_list(request: Request, author_serial: int):
    """
    Handles GET for the following list, does not need to be Author Serial.
    """
    #  All requests must be authenticated for AUTHOR_SERIAL [local]
    # Get author first before checking anything
    author = get_object_or_404(Author, pk=author_serial)
    
    # only local requests are allowed for PUT, DELETE and GET
    # this checks if you are remote node or local user. FOLLOWING is local ONLY.
    if isinstance(request.successful_authenticator, BasicAuthentication):
        return Response(status=status.HTTP_403_FORBIDDEN)
    
    # --- Authentication + Authorization check ---
    # this checks if the local user is the actual author in question. All requests must be authenticated for AUTHOR_SERIAL.
    if author.user != request.user:
        return Response(
            {"error": "Permission denied - cannot modify another author's followings"},
            status=status.HTTP_403_FORBIDDEN,
        )

    following = author.following
    serializer = AuthorSerializer(following, many=True, context={"request": request})
    return Response({"type": "following", "following": serializer.data})


# ---------------------------------------------------------------------------- #
#                            Following Relationship                            #
#                               (GET, PUT, DELETE)                             #
# ---------------------------------------------------------------------------- #
@extend_schema(
    tags=["Following"],
    summary="Check, add, or remove a specific author the local author is following",
    description=(
        "GET [local]: Check whether AUTHOR_SERIAL is following FOREIGN_AUTHOR_FQID (and the request is accepted). Returns the author object being followed if true, otherwise 404.\n\n"
        "PUT [local]: Add the foreign author (by FQID) to AUTHOR_SERIAL's 'following' list. This creates an outbound follow request with status 'REQUESTED'.\n"
        "- **Local follows**: Creates Follow object with status='REQUESTED' in local database.\n"
        "- **Remote follows**: If the foreign author is from a remote node (detected by absence of user field), the follow request is also sent to the remote author's inbox using send_to_inbox(). This enables federated follow requests across different social network nodes.\n\n"
        "DELETE [local only]: Remove FOREIGN_AUTHOR_FQID from AUTHOR_SERIAL's 'following' list. This is a soft delete that sets the follow status to 'DECLINED'.\n\n"
        "**Security Note**: All methods (GET, PUT, DELETE) are restricted to local users authenticated via session. Requests using BasicAuthentication will be forbidden (403).\n\n"
        "Notes about foreign_author_fqid: The path parameter MUST be a percent-encoded full URL of the foreign author (example shown below).\n\n"
        "Examples of percent-encoded path:\n"
        "GET http://127.0.0.1:8000/api/authors/1/following/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F6\n\n"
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
            description="Percent-encoded fully-qualified ID (FQID) of the foreign author being followed",
        ),
    ],
    responses={
        200: OpenApiResponse(
            response=AuthorSerializer,
            description="Return the author object being followed when GET check succeeds.",
            examples=[
                OpenApiExample(
                    "Example GET 'following' exists (GET http://127.0.0.1:8000/api/authors/1/following/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F6)",
                    value={
                        "type": "author",
                        "id": "http://1://127.0.0.1:8000/api/authors/6",
                        "host": "http://127.0.0.1:8000/api/",
                        "displayName": "User 6",
                        "github": "https://github.com/user6",
                        "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D6",
                        "web": "http://127.0.0.1:8000/authors/user6/",
                    },
                    response_only=True,
                )
            ],
        ),
        204: OpenApiResponse(
            response=OpenApiTypes.NONE,
            description="PUT or DELETE successful - no content returned (204).",
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Bad Request - The follow request failed validation (e.g., self-follow or duplicate follow).",
            examples=[
                OpenApiExample(
                    "Validation error example",
                    value={"detail": "Follow request failed due to validation.", "errors": "{'follower': ['A user cannot follow themselves.']}"},
                    response_only=True,
                ),
                OpenApiExample(
                    "Integrity error example",
                    value={"detail": "Follow request failed. The follow relationship may already exist or is invalid (e.g., self-follow)."},
                    response_only=True,
                ),
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication credentials were not provided.",
            examples=[
                OpenApiExample(
                    "Unauthenticated example",
                    value={"detail": "Authentication credentials were not provided."},
                    response_only=True,
                )
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.NONE,
            description="Forbidden - This endpoint is restricted to local (session) users. All remote (Basic Auth) requests are denied.",
            examples=[
                OpenApiExample("Forbidden due to Basic auth", value={}, response_only=True),
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Either the local author, the foreign author FQID, or the 'following' relationship was not found.",
            examples=[
                OpenApiExample(
                    "Author not found example",
                    value={"detail": "No Author matches the given query."},
                    response_only=True,
                ),
                OpenApiExample(
                    "'Following' check not found (not following)",
                    value={"detail": "Not found."},
                    response_only=True,
                ),
            ],
        ),
    },
)
@api_view(["GET", "PUT", "DELETE"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def specific_following(request: Request, author_serial: int, foreign_author_fqid: str):
    """
    Handles GET, PUT, and DELETE for a specific following relationship.
    """
    author = get_object_or_404(Author, pk=author_serial)
    foreign_author_id = unquote(foreign_author_fqid)
    foreign_author = get_object_or_404(Author, fqid=foreign_author_id)

    # only local requests are allowed for PUT, DELETE and GET
    # this checks if you are remote node or local user. FOLLOWING is local ONLY.
    if isinstance(request.successful_authenticator, BasicAuthentication):
        return Response(status=status.HTTP_403_FORBIDDEN)
    
    # --- Authentication + Authorization check ---
    # this checks if the local user is the actual author in question. All requests must be authenticated for AUTHOR_SERIAL.
    if author.user != request.user:
        return Response(
            {"error": "Permission denied - cannot modify another author's followings"},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "GET":
        # if FOREIGN_AUTHOR_FQID is a following of AUTHOR_SERIAL
        try:
            Follow.objects.get(following=foreign_author, follower=author, status="ACCEPTED")
            serializer = AuthorSerializer(foreign_author, context={"request": request})
            return Response(serializer.data, status=status.HTTP_200_OK)

        except Follow.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
    

    if request.method == "PUT":
        # --- Authentication + Authorization check ---
        if request.user != author.user:
            #must be the author inorder to add a follower
            return Response(
                {"detail": "You do not have permission to add this follower."},
                status=status.HTTP_403_FORBIDDEN
            )
        try:
            # AUTHOR_SERIAL generates a follow request (if none exists) for FOREIGN_AUTHOR_FQID
            follow, created = Follow.objects.get_or_create(follower=author, following=foreign_author)
            # This save() call is where the IntegrityError/ValidationError will be triggered
            follow.status = "REQUESTED"
            follow.save()
            
            # If foreign author is on a different node, send follow request to their inbox
            if not foreign_author.user:
                # Create the follow activity payload
                actor_serializer = AuthorSerializer(author, context={"request": request})
                object_serializer = AuthorSerializer(foreign_author, context={"request": request})
                
                follow_payload = {
                    "type": "follow",
                    "summary": f"{author.display_name} wants to follow {foreign_author.display_name}",
                    "actor": actor_serializer.data,
                    "object": object_serializer.data
                }
                
                # Send to the foreign author's inbox
                send_to_inbox(foreign_author, follow_payload)
            
            # If successful, return 204
            return Response(status=status.HTTP_204_NO_CONTENT)

        # CATCH the custom error raised by your model's save() method
        except ValidationError as e:
            # e.detail contains the error message(s)
            error_details = e.message_dict if hasattr(e, 'message_dict') else str(e)
            
            # Return a 400 Bad Request with the error details
            return Response(
                {"detail": "Follow request failed due to validation.", "errors": error_details},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # CATCH the raw database error as a fallback
        except IntegrityError:
            return Response(
                {"detail": "Follow request failed. The follow relationship may already exist or is invalid (e.g., self-follow)."},
                status=status.HTTP_400_BAD_REQUEST
            )
        
    elif request.method == "DELETE":
        try:
            # Remove FOREIGN_AUTHOR_FQID as a following of AUTHOR_SERIAL
            # To unfollow: author is the follower, foreign_author is the one being followed
            follow_rel = get_object_or_404(Follow, following=foreign_author, follower=author)
            # changed from hard to soft delete
            follow_rel.status = "DECLINED" 
            follow_rel.save()
            
            # THE FIX: Add the return statement
            return Response(status=status.HTTP_204_NO_CONTENT)
        
        except IntegrityError:
            return Response(
                {"detail": "Failed to update follow due to a database integrity issue."},
                status=status.HTTP_400_BAD_REQUEST
            )

# ---------------------------------------------------------------------------- #
#                                Follow Requests                               #
#                                    (GET)                               #
# ---------------------------------------------------------------------------- #
@extend_schema(
    tags=["Follow Requests"],
    summary="List pending follow requests for the local author",
    description=(
        "GET: Return a paginated list of pending follow requests for the given local author (AUTHOR_SERIAL).\n\n"
        "This endpoint shows which authors have requested to follow `AUTHOR_SERIAL` but have not yet been accepted or denied. The response is a list of 'follow' activity objects, not just author objects.\n\n"
        "**Security**: This endpoint is strictly for the author whose requests are being viewed. It requires session authentication (a local user) and will return a 403 Forbidden error if accessed by any other user or a remote node (via Basic Auth).\n\n"
    ),
    parameters=[
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="The local author's serial id whose follow requests are to be retrieved.",
        )
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="A paginated list of 'follow' activity objects.",
            examples=[
                OpenApiExample(
                    "Example follow requests list (GET http://127.0.0.1:8000/api/authors/1/followrequests)",
                    value={
                        "type": "follows",
                        "page_number": 1,
                        "size": 5,
                        "count": 1,
                        "src": [
                            {
                                "type": "follow",
                                "summary": "User 2 wants to follow User 1",
                                "actor": {
                                    "type": "author",
                                    "id": "http://127.0.0.1:8000/api/authors/2",
                                    "host": "http://127.0.0.1:8000/api/",
                                    "displayName": "User 2",
                                    "github": "https://github.com/user2",
                                    "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D2",
                                    "web": "http://127.0.0.1:8000/authors/user2/",
                                },
                                "object": {
                                    "type": "author",
                                    "id": "http://127.0.0.1:8000/api/authors/1",
                                    "host": "http://127.0.0.1:8000/api/",
                                    "displayName": "User 1",
                                    "github": "https://github.com/user1",
                                    "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1",
                                    "web": "http://127.0.0.1:8000/authors/user1/",
                                }
                            }
                        ]
                    },
                    response_only=True,
                ),
                OpenApiExample(
                    "Example with no pending requests",
                    value={
                        "type": "follows",
                        "page_number": 1,
                        "size": 5,
                        "count": 0,
                        "src": []
                    },
                    response_only=True,
                ),
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication credentials were not provided.",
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
            description="Forbidden. The request was either from a remote node (Basic Auth) or from a user who is not the owner of the follow requests.",
            examples=[
                OpenApiExample(
                    "Forbidden (Remote User)",
                    value={}, # Corresponds to Response(status=status.HTTP_403_FORBIDDEN)
                    response_only=True
                ),
                OpenApiExample(
                    "Forbidden (Wrong User)",
                    value={"detail": "You do not have permission to view these follow requests."},
                    response_only=True
                )
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="The author (`author_serial`) was not found.",
            examples=[
                OpenApiExample(
                    "Author not found example",
                    value={"detail": "No Author matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([IsAuthenticated])
def follow_request_list(request: Request, author_serial: int):
    """
    Handles GET for the follow requests list.
    """

    author = get_object_or_404(Author, pk=author_serial)

    # Only local requests are allowed for GET follow requests
    # This checks if you are remote node or local user
    if isinstance(request.successful_authenticator, BasicAuthentication):
        return Response(status=status.HTTP_403_FORBIDDEN)

    # --- Authentication + Authorization check ---
    # Check if the local user is the actual author in question
    if request.user != author.user:
        return Response(
            {"detail": "You do not have permission to view these follow requests."},
            status=status.HTTP_403_FORBIDDEN
        )
    
    paginator = StandardResultsSetPagination()

    #get the subsection of follow requests based on page and size
    page = paginator.paginate_queryset(
            Author.objects.filter(follows__following=author, follows__status="REQUESTED").order_by('pk'), request
    )

    main_author = AuthorSerializer(author, context={"request": request})
    serializer = AuthorSerializer(page, context={"request": request}, many=True)
    
    data = []

    for au in serializer.data:
        insert = {
            "type": "follow",
            "summary": f"{au['displayName']} wants to follow {main_author.data['displayName']}",
            "actor": au,
            "object": main_author.data
        }
        data.append(insert)

    #"id": "",
    #"web": "" // this you could either omit but will need to change when we create a separate page for requests
    return paginator.get_paginated_response(
            data,
            type="follows",
    )


