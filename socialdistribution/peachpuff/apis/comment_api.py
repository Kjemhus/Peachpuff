"""
comment_apis.py

API endpoints for creating, retrieving, and listing comments.

Endpoints:
- /service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments
    - GET [local, remote]: retrieve all comments from entry ENTRY_SERIAL (paginated)

- /service/api/entries/{ENTRY_FQID}/comments
    - GET [local, remote]: retrieve all comments from entry ENTRY_FQID (paginated)

- /service/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comment/{REMOTE_COMMENT_FQID}
    - GET [local, remote]: get the comment REMOTE_COMMENT_FQID

- /service/api/authors/{AUTHOR_SERIAL}/commented
    - GET [local, remote]: retrieve all comments that AUTHOR_SERIAL has made (paginated)
    - POST [local]: create a comment to the entry whose ID is in the entry field

- /service/api/authors/{AUTHOR_FQID}/commented
    - GET [local]: retrieve all comments that AUTHOR_FQID has made on any entry (paginated)

- /service/api/authors/{AUTHOR_SERIAL}/commented/{COMMENT_SERIAL}
    - GET [local, remote]: retrieve the comment COMMENT_SERIAL

- /service/api/commented/{COMMENT_FQID}
    - GET [local]: retrieve the comment COMMENT_FQID
"""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, BasicAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse

from ..models import Author, Entry, Comment
from ..serializers import StandardResultsSetPagination, CommentSerializer
from .utils import verify_entry_read_access_or_error


# ---------------------------------------------------------------------------- #
#                      Comment list for an entry by serial                     #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
            "page", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Page number (1-indexed)"
        ),
        OpenApiParameter(
            "size", OpenApiTypes.INT, OpenApiParameter.QUERY, description="Items per page"
        ),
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
                                    "web": "http://127.0.0.1:8000/authors/1/",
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
                                    "id": "http://127.0.0.1:8000/api/authors/1/liked",
                                },
                            }
                        ],
                        "web": "http://127.0.0.1:8000/authors/10",
                        "id": "http://127.0.0.1:8000/api/authors/10/comments",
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


# ---------------------------------------------------------------------------- #
#                       Comment list for an entry by FQID                      #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
            description="Paginated comments wrapper (type='comments').",
            examples=[
                OpenApiExample(
                    "Comments (by FQID) example",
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
                                    "web": "http://127.0.0.1:8000/authors/1/",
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
                                    "id": "http://127.0.0.1:8000/api/authors/1/liked",
                                },
                            }
                        ],
                        "web": "http://127.0.0.1:8000/authors/9",
                        "id": "http://127.0.0.1:8000/api/authors/9/comments",
                    },
                    response_only=True,
                )
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Authentication required for private/friends-only entries",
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


# ---------------------------------------------------------------------------- #
#                            Single comment by FQID                            #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Comments"],
    summary="Get specific comment",
    description="Retrieve a specific comment from an entry.",
    responses={200: CommentSerializer, 403: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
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


# ---------------------------------------------------------------------------- #
#                 Author comment list, author comment creation                 #
#                                  (GET, POST)                                 #
# ---------------------------------------------------------------------------- #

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
    },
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
            return Response(
                {"detail": "Only text/plain content is supported for comments"},
                status=status.HTTP_400_BAD_REQUEST,
            )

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


# ---------------------------------------------------------------------------- #
#                          Author comment list by FQID                         #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Comments"],
    summary="List comments made by an author (by FQID)",
    description="GET: Return comments authored by the given author (identified by FQID). Paginated.\n\nExample: GET api/authors/http://127.0.0.1:8000/api/authors/1/commented",
    parameters=[
        OpenApiParameter(
            "author_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Author FQID"
        )
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Paginated comments list",
            examples=[
                OpenApiExample(
                    "Author commented (by FQID) example",
                    value={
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
                                    "web": "http://127.0.0.1:8000/authors/user1/",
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
                                                "web": "http://127.0.0.1:8000/authors/user1/",
                                            },
                                            "published": "2025-11-03T08:17:06.930824Z",
                                            "id": "http://127.0.0.1:8000/api/authors/1/liked/228",
                                            "object": "http://127.0.0.1:8000/api/authors/1/commented/7",
                                        },
                                        # more likes...
                                    ],
                                    "web": "http://127.0.0.1:8000/authors/3/entries/2",
                                    "id": "http://127.0.0.1:8000/api/authors/3/entries/2/comments/http%3A%2F%2F127.0.0.1%3A8000%2Fapi%2Fauthors%2F1%2Fcommented%2F7/likes",
                                },
                            },
                            # more comments...
                        ],
                        "web": "http://127.0.0.1:8000/authors/user1",
                        "id": "http://127.0.0.1:8000/api/authors/1/commented",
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


# ---------------------------------------------------------------------------- #
#                           Single comment by serial                           #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

@extend_schema(
    tags=["Comments"],
    summary="Get a single comment by serial",
    description="GET: Retrieve a single comment by the author's serial ID and the comment's serial id.\n\nExample usage: GET http://127.0.0.1:8000/api/authors/1/commented/41",
    parameters=[
        OpenApiParameter(
            "author_serial", OpenApiTypes.INT, OpenApiParameter.PATH, description="Author serial id"
        ),
        OpenApiParameter(
            "comment_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Comment serial id",
        ),
    ],
    responses={
        200: OpenApiResponse(
            response=CommentSerializer,
            description="A single comment object",
            examples=[
                OpenApiExample(
                    "Comment serial example",
                    value={
                        "type": "comment",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/1",
                            "host": "http://127.0.0.1:8000/api/",
                            "displayName": "User 1",
                            "github": "https://github.com/1",
                            "profileImage": "[http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1](http://127.0.0.1:8000/https:/i.pravatar.cc/150?img=1)",
                            "web": "http://127.0.0.1:8000/authors/1/",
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
                            "id": "http://127.0.0.1:8000/api/authors/1/liked",
                        },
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
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Comment not found",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Author matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def commented_serial(request: Request, author_serial: int, comment_serial: int):
    comment = get_object_or_404(Comment, author__id=author_serial, pk=comment_serial)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(comment.entry, request, user_knows_url=False)
    return Response(CommentSerializer(comment, context={"request": request}).data)


# ---------------------------------------------------------------------------- #
#                            Single comment by FQID                            #
#                                     (GET)                                    #
# ---------------------------------------------------------------------------- #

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
    parameters=[
        OpenApiParameter(
            "comment_fqid", OpenApiTypes.STR, OpenApiParameter.PATH, description="Comment FQID"
        )
    ],
    responses={
        200: OpenApiResponse(
            response=CommentSerializer,
            description="A single comment object",
            examples=[
                OpenApiExample(
                    "Comment by FQID example",
                    value={
                        "type": "comment",
                        "author": {
                            "type": "author",
                            "id": "http://127.0.0.1:8000/api/authors/1",
                            "host": "http://127.0.0.1:8000/api/",
                            "displayName": "User 1",
                            "github": "https://github.com/1",
                            "profileImage": "[http://127.0.0.1:8000/https%3A/i.pravatar.cc/150%3Fimg%3D1](http://127.0.0.1:8000/https:/i.pravatar.cc/150?img=1)",
                            "web": "http://127.0.0.1:8000/authors/1/",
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
                            "id": "http://127.0.0.1:8000/api/authors/1/liked",
                        },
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
                    "Unauthenticated or invalid authentication",
                    value={"detail": "Invalid username/password."},
                    response_only=True,
                )
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Comment not found",
            examples=[
                OpenApiExample(
                    "Not found",
                    value={"detail": "No Author matches the given query."},
                    response_only=True,
                )
            ],
        ),
    },
)
@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def commented_fqid(request: Request, comment_fqid: str):
    comment = get_object_or_404(Comment, fqid=comment_fqid)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(comment.entry, request, user_knows_url=False)
    return Response(CommentSerializer(comment, context={"request": request}).data)
