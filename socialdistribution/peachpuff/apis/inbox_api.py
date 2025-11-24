"""
inbox_apis.py

API endpoints for inbox handling.

Endpoints:
- /service/api/authors/{AUTHOR_SERIAL}/inbox
    - POST [remote]: send an entry to author AUTHOR_SERIAL
"""
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.authentication import BasicAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import ValidationError
from drf_spectacular.utils import extend_schema, OpenApiParameter, OpenApiExample, OpenApiResponse
from drf_spectacular.types import OpenApiTypes

from ..models import Author, Like, Entry, Comment, Follow, ForeignNode
from ..serializers import AuthorSerializer, EntrySerializer, CommentSerializer, LikeSerializer

# citation: the following Swagger API docs assisted by: prompt to OpenAI, GPT-5, "Can you help me write some Swagger documentation for our Inbox API endpoint based on this function..."), https://chatgpt.com/?model=auto, accessed/downloaded 17/11/2025
@extend_schema(
    tags=["Inbox"],
    summary="Inbox: receive remote activity (entry, comment, like, follow, Accept, Reject)",
    description=(
        "Endpoint used by remote nodes to deliver inbox items for a local author.\n\n"
        "This endpoint accepts POST requests from registered foreign nodes (Basic auth). The POST body\n"
        "must include a `type` field whose value is one of: `entry`, `comment`, `like`, `follow`, `Accept`, `Reject`.\n\n"
        "Behavior (high level):\n"
        "- `entry`: create or update an Entry object (payload is an Entry object). The inbox stores the entry for the local author.\n"
        "- `comment`: create or update a Comment object (payload is a Comment object).\n"
        "- `like`: create or update a Like object (payload is a Like object).\n"
        "- `follow`: create or update the remote author, then create a Follow object (follower -> local author) in `REQUESTED` state.\n"
        "- `Accept` / `Reject`: notifications from a remote node indicating acceptance/rejection of a follow — updates existing Follow records.\n\n"
        "Security: this endpoint uses HTTP Basic Authentication (each foreign node must have a corresponding ForeignNode row and use its credentials)."
    ),
    parameters=[
        OpenApiParameter(
            "author_serial",
            OpenApiTypes.INT,
            OpenApiParameter.PATH,
            description="Local author numeric id whose inbox is targeted"
        )
    ],
    request=OpenApiTypes.OBJECT,
    examples=[
        OpenApiExample(
            "Entry example",
            value={
                "type": "entry",
                "id": "http://remote.node/api/authors/12/entries/123",
                "title": "A photo from remote node",
                "description": "A short caption",
                "contentType": "image/png;base64",
                "content": "iVBORw0KGgoAAAANSUhEUgAA...",  # truncated base64
                "author": {
                    "type": "author",
                    "id": "http://remote.node/api/authors/12",
                    "host": "http://remote.node/api/",
                    "displayName": "RemoteUser",
                    "url": "http://remote.node/authors/remoteuser"
                },
                "visibility": "PUBLIC",
                "published": "2025-11-16T12:34:56Z"
            },
            response_only=False,
        ),
        OpenApiExample(
            "Comment example",
            value={
                "type": "comment",
                "id": "http://remote.node/api/authors/12/commented/77",
                "author": {
                    "id": "http://remote.node/api/authors/12",
                    "displayName": "RemoteUser"
                },
                "contentType": "text/plain",
                "content": "Nice photo!",
                "published": "2025-11-16T12:40:00Z",
                "object": "http://local.node/api/authors/1/entries/83"
            },
            response_only=False,
        ),
        OpenApiExample(
            "Like example",
            value={
                "type": "like",
                "id": "http://remote.node/api/authors/12/liked/55",
                "author": {
                    "id": "http://remote.node/api/authors/12",
                    "displayName": "RemoteUser"
                },
                "object": "http://local.node/api/authors/1/entries/83"
            },
            response_only=False,
        ),
        OpenApiExample(
            "Follow request example",
            value={
                "type": "follow",
                "actor": {
                    "type": "author",
                    "id": "http://remote.node/api/authors/12",
                    "host": "http://remote.node/api/",
                    "displayName": "RemoteUser"
                },
                "object": {
                    "type": "author",
                    "id": "http://local.node/api/authors/1",
                    "host": "http://local.node/api/",
                    "displayName": "LocalUser"
                }
            },
            response_only=False,
        ),
        OpenApiExample(
            "Accept (follow accepted) example",
            value={
                "type": "Accept",
                "actor": {
                    "type": "author",
                    "id": "http://remote.node/api/authors/12",
                    "displayName": "RemoteUser"
                },
                "object": {
                    "type": "author",
                    "id": "http://local.node/api/authors/1"
                }
            },
            response_only=False,
        ),
        OpenApiExample(
            "Reject (follow declined) example",
            value={
                "type": "Reject",
                "actor": {
                    "id": "http://remote.node/api/authors/12",
                    "displayName": "RemoteUser"
                },
                "object": {
                    "id": "http://local.node/api/authors/1"
                }
            },
            response_only=False,
        ),
    ],
    responses={
        200: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Success — the object was created/updated or the follow processed.",
            examples=[
                OpenApiExample("Entry received", value={"success": "The entry was received by the inbox"}, response_only=True),
                OpenApiExample("Comment received", value={"success": "The comment was received by the inbox"}, response_only=True),
                OpenApiExample("Like received", value={"success": "The like was received by the inbox"}, response_only=True),
                OpenApiExample("Follow request received", value={"success": "The follow request was received by the inbox"}, response_only=True),
                OpenApiExample("Accept received", value={"success": "The accept notification was received"}, response_only=True),
                OpenApiExample("Reject received", value={"success": "The reject notification was received"}, response_only=True),
            ],
        ),
        400: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Bad request / validation error (missing fields, invalid payload).",
            examples=[
                OpenApiExample("Missing type", value={"error": "Type is required"}, response_only=True),
                OpenApiExample("Invalid payload", value={"detail": "Field 'id' is required"}, response_only=True),
            ],
        ),
        401: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Unauthenticated (no or invalid credentials).",
            examples=[
                OpenApiExample("Unauthenticated", value={"detail": "Authentication credentials were not provided."}, response_only=True)
            ],
        ),
        403: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Forbidden — sender is not a registered foreign node or follow target mismatch.",
            examples=[
                OpenApiExample("Not registered node", value={"error": "Only registered foreign nodes can post to this inbox"}, response_only=True),
                OpenApiExample("Follow target mismatch", value={"error": "Cannot send a follow request to another author's inbox"}, response_only=True),
            ],
        ),
        404: OpenApiResponse(
            response=OpenApiTypes.OBJECT,
            description="Not found — e.g., the author is remote (not local) or follow record not found for Accept/Reject.",
            examples=[
                OpenApiExample("Author remote", value={"error": "Author is from node http://remote.node"}, response_only=True),
                OpenApiExample("Follow not found", value={"error": "No follow request found"}, response_only=True),
            ],
        ),
    },
)
@api_view(["POST"])
@authentication_classes([BasicAuthentication])
@permission_classes([IsAuthenticated])
def inbox(request: Request, author_serial: int):
    local_author = get_object_or_404(Author, pk=author_serial)
    if not local_author.user:
        return Response(data={"error": f"Author is from node {local_author.host}"}, status=status.HTTP_404_NOT_FOUND)

    # Ensure the request is from a registered foreign node
    if not ForeignNode.objects.filter(user=request.user).exists():
        print("blocked node from connecting because user is invalid")
        return Response(
            data={"error": "Only registered foreign nodes can post to this inbox"}, 
            status=status.HTTP_403_FORBIDDEN
        )
    print(request.data)
    
    # Validate object type
    type = request.data.get('type')
    if not type:
        return Response(data={"error": "Type is required"}, status=status.HTTP_400_BAD_REQUEST)
    
    def create_or_update_obj(data, obj_cls, serializer_cls, **kwargs):
        fqid = data.get('id').strip().rstrip("/")
        if not fqid:
            raise ValidationError(f"{obj_cls.__name__.lower()} id is required")
        existing_obj = obj_cls.objects.filter(fqid=fqid).first()
        if existing_obj:
            serializer = serializer_cls(existing_obj, data=data, context={"request": request}, partial=True, many=False)
        else:
            serializer = serializer_cls(data=data, context={"request": request}, many=False)
        if not serializer.is_valid():
            print(data)
            print(serializer.errors)
            raise ValidationError()
        return serializer.save(fqid=fqid, **kwargs)
        
    def update_author(field):
        author_data = request.data.get(field)
        if not author_data:
            raise ValidationError(f"{field} is required")
        
        return create_or_update_obj(author_data, Author, AuthorSerializer)

    def validate_author(field, obj_cls):
        author_data = request.data.get(field)
        if not author_data:
            raise ValidationError(f"{field} is required")
        fqid = author_data.get('id').strip().rstrip("/")
        if not fqid:
            raise ValidationError(f"{obj_cls.__name__.lower()} id is required")
    
    # atomic transaction will rollback author update if entry/like/comment/follow objects aren't valid
    with transaction.atomic():
        if type == 'entry':
            validate_author('author', Author)
            if not verify_node(request.data.get('author')):
                return Response(
                    data={"error": "Connection to this node is disabled by the local admin"},
                    status=status.HTTP_403_FORBIDDEN,
                )
            author = update_author('author')
            create_or_update_obj(request.data, Entry, EntrySerializer, author=author)
            return Response(data={"success": "The entry was received by the inbox"}, status=status.HTTP_200_OK)
        # For now remote nodes can technically edit comments if they sent a comment with the same fqid
        elif type == 'comment':
            validate_author('author', Author)
            if not verify_node(request.data.get('author')):
                return Response(
                    data={"error": "Connection to this node is disabled by the local admin"},
                    status=status.HTTP_403_FORBIDDEN,
                )
            author = update_author('author')
            create_or_update_obj(request.data, Comment, CommentSerializer, author=author)
            return Response(data={"success": "The comment was received by the inbox"}, status=status.HTTP_200_OK)
        elif type == 'like':
            validate_author('author', Author)
            if not verify_node(request.data.get('author')):
                return Response(
                    data={"error": "Connection to this node is disabled by the local admin"},
                    status=status.HTTP_403_FORBIDDEN,
                )
            author = update_author('author')
            create_or_update_obj(request.data, Like, LikeSerializer, author=author)
            return Response(data={"success": "The like was received by the inbox"}, status=status.HTTP_200_OK)
        elif type == 'follow':
            validate_author('actor', Author)
            if not verify_node(request.data.get('actor')):
                return Response(
                    data={"error": "Connection to this node is disabled by the local admin"},
                    status=status.HTTP_403_FORBIDDEN,
                )
            actor = update_author('actor')
            object = request.data.get('object')
            if not object:
                raise ValidationError("object is required")
            
            object_fqid = object.get('id').rstrip("/")
            if not object_fqid:
                raise ValidationError("object id is required")
            if object_fqid != local_author.fqid:
                return Response(data={"error": "Cannot send a follow request to another author's inbox"}, status=status.HTTP_403_FORBIDDEN)
            
            follow, _ = Follow.objects.get_or_create(follower=actor, following=local_author)
            if follow.status == "ACCEPTED":
                return Response(data={"error": "Actor already follows object"}, status=status.HTTP_409_CONFLICT)
            
            follow.status = "REQUESTED"
            follow.save(update_fields=["status"])
            return Response(data={"success": "The follow request was received by the inbox"}, status=status.HTTP_200_OK)
        # Not deleting for now but we should simply assume the follow went through therefore nothing in the inbox
        """
        elif type == 'Accept':
            # Handle accept notification from remote node
            actor = update_author('actor')  # The one who accepted
            object_data = request.data.get('object')
            if not object_data:
                raise ValidationError("object is required")

            # Object should contain the follower's FQID (the one who originally sent the follow request)
            follower_fqid = object_data.get('id').rstrip("/")
            if not follower_fqid:
                raise ValidationError("object id is required")

            # Find the follow record where local_author is the follower and actor is who they're following
            follow = Follow.objects.filter(follower=local_author, following=actor).first()
            if not follow:
                return Response(data={"error": "No follow request found"}, status=status.HTTP_404_NOT_FOUND)

            follow.status = "ACCEPTED"
            follow.save(update_fields=["status"])
            return Response(data={"success": "The accept notification was received"}, status=status.HTTP_200_OK)
        elif type == 'Reject':
            # Handle reject notification from remote node
            actor = update_author('actor')  # The one who rejected
            object_data = request.data.get('object')
            if not object_data:
                raise ValidationError("object is required")

            # Object should contain the follower's FQID
            follower_fqid = object_data.get('id')
            if not follower_fqid:
                raise ValidationError("object id is required")

            # Find the follow record
            follow = Follow.objects.filter(follower=local_author, following=actor).first()
            if not follow:
                return Response(data={"error": "No follow request found"}, status=status.HTTP_404_NOT_FOUND)

            follow.status = "DECLINED"
            follow.save(update_fields=["status"])
            return Response(data={"success": "The reject notification was received"}, status=status.HTTP_200_OK)
        """
    return Response(data={"error": "Invalid object type"}, status=status.HTTP_400_BAD_REQUEST)

def verify_node(author) -> bool:
    if not author:
        print("bad author")
        return False
    host = author.get('host')
    if not host:
        print("bad host")
        return False
    if not host.endswith('/'):
        host += '/'
    url = host.replace("/api/", "/")
    url = url.rstrip('/')
    print(list(ForeignNode.objects.all().values()))
    if not ForeignNode.objects.filter(url=url).exists():
        print(f"blocked inbox from {url}, not in our db")
        return False
    foreign_node = ForeignNode.objects.get(url=url)
    # reject if admin has disabled this node
    if not getattr(foreign_node, "enabled", True):
        print(f"blocked {url} since node is disabled")
        return False
    return True
