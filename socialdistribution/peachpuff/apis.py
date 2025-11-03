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


@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def comment(request: Request, author_serial: int, entry_serial: int, comment_fqid: str):
    entry = get_object_or_404(Entry, pk=entry_serial, author__id=author_serial)
    comment = get_object_or_404(Comment, fqid=comment_fqid, entry=entry)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(entry, request, user_knows_url=True)

    return Response(CommentSerializer(comment, context={"request": request}).data)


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


@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def commented_serial(request: Request, author_serial: int, comment_serial: int):
    comment = get_object_or_404(Comment, author__id=author_serial, pk=comment_serial)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(comment.entry, request, user_knows_url=False)
    return Response(CommentSerializer(comment, context={"request": request}).data)


@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def commented_fqid(request: Request, comment_fqid: str):
    comment = get_object_or_404(Comment, fqid=comment_fqid)
    if request.user != comment.author.user:
        verify_entry_read_access_or_error(comment.entry, request, user_knows_url=False)
    return Response(CommentSerializer(comment, context={"request": request}).data)


# likes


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


@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def likes_comment(
    request: Request, author_serial: int, entry_serial: int, comment_fqid: str
):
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


@api_view(["GET"])
@authentication_classes([SessionAuthentication, BasicAuthentication])
@permission_classes([AllowAny])
def liked_author_serial(request: Request, author_serial: int):
    author = get_object_or_404(Author, pk=author_serial)
    
    if request.user != author.user:
        viewer = Author.objects.filter(user__username=request.user.username).first()
        accessible_entries = Entry.get_entries(viewer, include_self=True)
    else:
        accessible_entries = Entry.objects.filter(deleted=False)
    entry_type = ContentType.objects.get_for_model(Entry)
    comment_type = ContentType.objects.get_for_model(Comment)
    accessible_comments = Comment.objects.filter(entry__in=accessible_entries).select_related("entry")
    entry_likes = Like.objects.filter(author=author, object_type=entry_type, object__in=accessible_entries.values_list("fqid", flat=True))
    comment_likes = Like.objects.filter(author=author, object_type=comment_type, object__in=accessible_comments.values_list("fqid", flat=True))

    likes = entry_likes.union(comment_likes).order_by("-published")

    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(likes, request)
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{author.fqid}/liked",
        author.get_web(),
    )


@api_view(["GET"])
@authentication_classes([SessionAuthentication])
@permission_classes([AllowAny])
def liked_author_fqid(request: Request, author_fqid: str):
    author = get_object_or_404(Author, fqid=author_fqid)

    if request.user != author.user:
        viewer = Author.objects.filter(user__username=request.user.username).first()
        accessible_entries = Entry.get_entries(viewer, include_self=True)
    else:
        accessible_entries = Entry.objects.filter(deleted=False)
    entry_type = ContentType.objects.get_for_model(Entry)
    comment_type = ContentType.objects.get_for_model(Comment)
    accessible_comments = Comment.objects.filter(entry__in=accessible_entries).select_related("entry")
    entry_likes = Like.objects.filter(author=author, object_type=entry_type, object__in=accessible_entries.values_list("fqid", flat=True))
    comment_likes = Like.objects.filter(author=author, object_type=comment_type, object__in=accessible_comments.values_list("fqid", flat=True))

    likes = entry_likes.union(comment_likes).order_by("-published")

    paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(likes, request)
    return paginator.get_paginated_response(
        LikeSerializer(page, many=True, context={"request": request}).data,
        "likes",
        f"{author.fqid}/liked",
        author.get_web(),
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


# Followers API
# The following specific_follower() was written with completion assistance from Google, Gemini, 2025-10-20
# This view handles actions that require authentication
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
