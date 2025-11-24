"""
like_apis.py

API endpoints for creating, retrieving, and listing likes.

Endpoints:
- /service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes
    - GET [local, remote]: retrieve all likes from AUTHOR_SERIAL's entry ENTRY_SERIAL (paginated)

- /service/api/entries/{ENTRY_FQID}/likes
    - GET [local]: retrieve all likes from entry ENTRY_FQID (paginated)

- /service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{COMMENT_FQID}/likes
    - GET [local, remote]: retrieve all likes from comment COMMENT_FQID on AUTHOR_SERIAL's entry ENTRY_SERIAL (paginated)

- /service/api/authors/{AUTHOR_SERIAL}/liked
    - GET [local, remote]: retrieve all likes from AUTHOR_SERIAL (paginated)

- /service/api/authors/{AUTHOR_SERIAL}/liked/{LIKE_SERIAL}
    - GET [local, remote]: get the like LIKE_SERIAL from AUTHOR_SERIAL 

- /service/api/authors/{AUTHOR_FQID}/liked
    - GET [local]: retrieve all likes from AUTHOR_FQID (paginated)

- /service/api/liked/{LIKE_FQID}
    - GET [local, remote]: get the like LIKE_FQID
"""

from django.contrib.contenttypes.models import ContentType
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from urllib.parse import quote

from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse
from drf_spectacular.types import OpenApiTypes

from ..models import Author, Like, Entry, Comment
from ..serializers import LikeSerializer, StandardResultsSetPagination
from .utils import verify_entry_read_access_or_error, send_to_inbox


# ---------------------------------------------------------------------------- #
#                       Like list for an entry by serial                       #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        OpenApiParameter(
            "page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number"
        ),
        OpenApiParameter(
            "size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page"
        ),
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
                                    "web": "http://127.0.0.1:8000/authors/user10/",
                                },
                                "published": "2025-11-03T18:14:16.244952Z",
                                "id": "http://127.0.0.1:8000/api/authors/10/liked/158",
                                "object": "http://127.0.0.1:8000/api/authors/1/entries/20",
                            },
                            # more likes...
                        ],
                        "web": "http://127.0.0.1:8000/authors/1/entries/20",
                        "id": "http://127.0.0.1:8000/api/authors/1/entries/20/likes",
                    },
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for friends-only entries",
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
            description="Entry not found",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Entry matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def likes_entry_serial(request: Request, author_serial: int, entry_serial: int):
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)
    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(
        Like.objects.filter(object=entry.fqid, object_type=ContentType.objects.get_for_model(Entry))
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


# ---------------------------------------------------------------------------- #
#                        Like list for an entry by FQID                        #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        OpenApiParameter(
            "entry_fqid",
            OpenApiTypes.STR,
            OpenApiParameter.PATH,
            description="Fully-qualified entry ID (FQID)",
        ),
        OpenApiParameter(
            "page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number"
        ),
        OpenApiParameter(
            "size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page"
        ),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated likes wrapper (type='likes').",
            examples=[
                OpenApiExample(
                    "Valid - likes by FQID",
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
                                    "web": "http://127.0.0.1:8000/authors/user10/",
                                },
                                "published": "2025-11-03T18:14:16.244952Z",
                                "id": "http://127.0.0.1:8000/api/authors/10/liked/158",
                                "object": "http://127.0.0.1:8000/api/authors/1/entries/20",
                            },
                            # more likes...
                        ],
                        "web": "http://127.0.0.1:8000/authors/1/entries/20",
                        "id": "http://127.0.0.1:8000/api/authors/1/entries/20/likes",
                    },
                    response_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Bad request",
            examples=[
                OpenApiExample(
                    "Invalid request", value={"detail": "Invalid request."}, response_only=True
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Unauthenticated",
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
            description="Entry not found",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Entry matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def likes_entry_fqid(request: Request, entry_fqid: str):
    entry = get_object_or_404(Entry, fqid=entry_fqid)
    verify_entry_read_access_or_error(entry, request, user_knows_url=True)
    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(
        Like.objects.filter(object=entry.fqid, object_type=ContentType.objects.get_for_model(Entry))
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


# ---------------------------------------------------------------------------- #
#                       Like list for a comment by serial                      #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        OpenApiParameter(
            "comment_fqid",
            OpenApiTypes.STR,
            OpenApiParameter.PATH,
            description="Percent-encoded comment FQID in path",
        ),
        OpenApiParameter("page", OpenApiTypes.INT, OpenApiParameter.QUERY),
        OpenApiParameter("size", OpenApiTypes.INT, OpenApiParameter.QUERY),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated likes for the comment.",
            examples=[
                OpenApiExample(
                    "Valid - comment likes",
                    value={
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
                                    "web": "http://127.0.0.1:8000/authors/user9/",
                                },
                                "published": "2025-11-03T19:04:58.896497Z",
                                "id": "http://127.0.0.1:8000/api/authors/9/liked/360",
                                "object": "http://127.0.0.1:8000/api/authors/1/commented/22",
                            },
                            # more likes...
                        ],
                        "web": "http://127.0.0.1:8000/authors/8/entries/7",
                        "id": "http://127.0.0.1:8000/api/authors/8/entries/7/comments/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F1%2Fcommented%2F22/likes",
                    },
                    response_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Bad request / invalid comment FQID",
            examples=[
                OpenApiExample(
                    "Bad comment fqid",
                    value={"detail": "Invalid comment FQID."},
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Unauthenticated for friends-only comment",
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
            description="Comment or entry not founde, e.g. from request: GET http://127.0.0.1:8000/api/authors/8/entries/7/comments/http://127.0.0.1:8000/api/authors/1/commented/1/likes",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Comment matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def likes_comment(request: Request, author_serial: int, entry_serial: int, comment_fqid: str):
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


# ---------------------------------------------------------------------------- #
#                          Author like list by serial                          #
#                                  (GET, POST)                                 #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Likes"],
    summary="List things liked by an author or like a new thing",
    description=(
        "Return a paginated list of objects the author has liked (their 'liked' collection)."
        "Why to use: to see things liked by an author (AUTHOR_SERIAL), i.e. their liked collection. or to make a new like if you are the author"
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
                OpenApiExample(
                    "Valid - liked list",
                    value={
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
                                    "web": "http://127.0.0.1:8000/authors/user1/",
                                },
                                "published": "2025-11-03T19:04:58.962271Z",
                                "id": "http://127.0.0.1:8000/api/authors/1/liked/447",
                                "object": "http://127.0.0.1:8000/api/authors/8/commented/33",
                            },
                            # more likes...
                        ],
                        "web": "http://127.0.0.1:8000/authors/user1",
                        "id": "http://127.0.0.1:8000/api/authors/1/liked",
                    },
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required (must be the author)",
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
            description="Forbidden",
            examples=[
                OpenApiExample("Forbidden", value={"detail": "Forbidden."}, response_only=True)
            ],
        ),
    },
)
@api_view(["GET", "POST"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def liked_author_serial(request: Request, author_serial: int):
    author = get_object_or_404(Author, pk=author_serial)
    if request.method == "GET":
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(
            Like.get_accessible_author_likes(author, request.user), request
        )
        return paginator.get_paginated_response(
            LikeSerializer(page, many=True, context={"request": request}).data,
            "likes",
            f"{author.fqid}/liked",
            author.get_web(),
        )
    elif request.method == "POST":
        if request.user != author.user:
            return Response(
                {"error": "Permission denied — cannot like as another author"},
                status=403,
            )
        
        serializer = LikeSerializer(data=request.data, context={"request": request}, many=False)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        comment_author = None
        if serializer.validated_data['object_type'] == ContentType.objects.get_for_model(Entry):
            entry = get_object_or_404(Entry, fqid=serializer.validated_data.get('object'))
        else:
            comment = get_object_or_404(Comment, fqid=serializer.validated_data.get('object'))
            entry = comment.entry
            comment_author = comment.author
        
        verify_entry_read_access_or_error(entry, request, user_knows_url=True)
        like = serializer.save()
        payload = LikeSerializer(like, context={"request": request}).data
        # send like to inbox if entry is not from this node
        if not entry.author.user:
            send_to_inbox(entry.author, payload)

        if comment_author and not comment_author.user and entry.author.fqid != comment_author.fqid:
            send_to_inbox(comment_author, payload)

        return Response(payload, status=status.HTTP_201_CREATED)

# ---------------------------------------------------------------------------- #
#                           Author like list by FQID                           #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated liked items list",
            examples=[
                OpenApiExample(
                    "Valid - liked by fqid",
                    value={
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
                                    "web": "http://127.0.0.1:8000/authors/user2/",
                                },
                                "published": "2025-11-03T19:04:58.961386Z",
                                "id": "http://127.0.0.1:8000/api/authors/2/liked/446",
                                "object": "http://127.0.0.1:8000/api/authors/8/commented/33",
                            },
                            # more likes...
                        ],
                        "web": "http://127.0.0.1:8000/authors/user2",
                        "id": "http://127.0.0.1:8000/api/authors/2/liked",
                    },
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required",
            examples=[
                OpenApiExample(
                    "Unauthenticated",
                    value={"detail": "Authentication credentials were not provided."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def liked_author_fqid(request: Request, author_fqid: str):
    author = get_object_or_404(Author, fqid=author_fqid)

    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(
        Like.get_accessible_author_likes(author, request.user), request
    )
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{author.fqid}/liked",
        author.get_web(),
    )


# ---------------------------------------------------------------------------- #
#                             Single like by serial                            #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="A like object.",
            examples=[
                OpenApiExample(
                    "Valid - like object",
                    value={
                        "type": "like",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/5",
                            "host": "http://127.0.0.1:8000/api/",
                            "displayName": "User 5",
                            "github": "https://github.com/user5",
                            "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D5",
                            "web": "http://127.0.0.1:8000/authors/user5/",
                        },
                        "published": "2025-11-03T19:04:58.964869Z",
                        "id": "http://127.0.0.1:8000/api/authors/5/liked/450",
                        "object": "http://127.0.0.1:8000/api/authors/8/commented/33",
                    },
                    response_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Invalid like (missing content_object)",
            examples=[
                OpenApiExample("Bad like", value={"status": "bad like object"}, response_only=True)
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required",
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
            description="Like not found",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Like matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def like_serial(request: Request, author_serial: int, like_serial: int):
    like = get_object_or_404(Like, author__id=author_serial, pk=like_serial)
    if not like.content_object:
        return Response(
            {"detail": "Like source object not found"}, status=status.HTTP_404_NOT_FOUND
        )

    if like.object_type == ContentType.objects.get_for_model(Comment):
        entry = like.content_object.entry
    else:
        entry = like.content_object

    verify_entry_read_access_or_error(entry, request, user_knows_url=False)

    return Response(LikeSerializer(like, context={"request": request}).data)


# ---------------------------------------------------------------------------- #
#                              Single like by FQID                             #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Like object",
            examples=[
                OpenApiExample(
                    "Like by FQID",
                    value={
                        "type": "like",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/5",
                            "host": "http://127.0.0.1:8000/api/",
                            "displayName": "User 5",
                            "github": "https://github.com/user5",
                            "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D5",
                            "web": "http://127.0.0.1:8000/authors/user5/",
                        },
                        "published": "2025-11-03T19:04:58.964869Z",
                        "id": "http://127.0.0.1:8000/api/authors/5/liked/450",
                        "object": "http://127.0.0.1:8000/api/authors/8/commented/33",
                    },
                    response_only=True,
                )
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Invalid like (missing content_object)",
            examples=[
                OpenApiExample("Bad like", value={"status": "bad like object"}, response_only=True)
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required",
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
            description="Like not found",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Like matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def like_fqid(request: Request, like_fqid: str):
    like = get_object_or_404(Like, fqid=like_fqid)
    if not like.content_object:
        return Response(
            {"detail": "Like source object not found"}, status=status.HTTP_404_NOT_FOUND
        )

    if like.object_type == ContentType.objects.get_for_model(Comment):
        entry = like.content_object.entry
    else:
        entry = like.content_object

    verify_entry_read_access_or_error(entry, request, user_knows_url=False)

    return Response(LikeSerializer(like, context={"request": request}).data)

# ---------------------------------------------------------------------------- #
#                           Single like by object FQID                         #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #
@extend_schema(
    tags=["Likes"],
    summary="Get a like object of an author on an object (by fqid) or delete that like object",
    description=(
        "Return a single like object if the author has liked the object identified by an fqid, or return 204 if the object was deleted."
        "How to use: GET http://127.0.0.1:8000/api/authors/{AUTHOR_SERIAL}/liked/{OBJECT_FQID}"
        "Example usage: GET http://127.0.0.1:8000/api/authors/1/liked/http://127.0.0.1:8000/api/authors/2/entries/1"
    ),
    parameters=[OpenApiParameter("author_serial", OpenApiTypes.INT, OpenApiParameter.PATH), OpenApiParameter("object_fqid", OpenApiTypes.STR, OpenApiParameter.PATH)],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Like object",
            examples=[
                OpenApiExample(
                    "Like by object FQID",
                    value={
                        "type": "like",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/5",
                            "host": "http://127.0.0.1:8000/api/",
                            "displayName": "User 5",
                            "github": "https://github.com/user5",
                            "profileImage": "http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D5",
                            "web": "http://127.0.0.1:8000/authors/user5/",
                        },
                        "published": "2025-11-03T19:04:58.964869Z",
                        "id": "http://127.0.0.1:8000/api/authors/5/liked/450",
                        "object": "http://127.0.0.1:8000/api/authors/8/commented/33",
                    },
                    response_only=True,
                )
            ],
        ),
        204: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Either the author has not liked that object or it was successfully deleted",
            examples=[OpenApiExample("No content", value="", response_only=True)]
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Invalid like (missing content_object)",
            examples=[
                OpenApiExample("Bad like", value={"status": "bad like object"}, response_only=True)
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required",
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
            description="Like not found",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Like matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET", "DELETE"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def like_object_fqid(request: Request, author_serial: int, object_fqid: str):
    author = get_object_or_404(Author, pk=author_serial)
    like = Like.objects.filter(author=author, object=object_fqid).first()
    if not like:
        return Response(status=status.HTTP_204_NO_CONTENT)
    
    if request.method == "GET":
        if like.object_type == ContentType.objects.get_for_model(Comment):
            entry = like.content_object.entry
        else:
            entry = like.content_object

        verify_entry_read_access_or_error(entry, request, user_knows_url=True)
        return Response(LikeSerializer(like, context={"request": request}).data)
    else:
        like.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)