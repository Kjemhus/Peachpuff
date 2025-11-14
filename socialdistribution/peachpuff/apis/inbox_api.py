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

from ..models import Author, Like, Entry, Comment
from ..serializers import AuthorSerializer, EntrySerializer, CommentSerializer

@api_view(["POST"])
@authentication_classes([BasicAuthentication])
@permission_classes([IsAuthenticated])
def inbox(request: Request, author_serial: int):
    local_author = get_object_or_404(Author, pk=author_serial)
    if not local_author.user:
        return Response(data={"error": f"Author is from node {local_author.host}"}, status=status.HTTP_404_NOT_FOUND)
    
    type = request.data.get('type')
    if not type:
        return Response(data={"error": "Type is required"}, status=status.HTTP_400_BAD_REQUEST)
    
    def create_or_update_obj(data, obj_cls, serializer_cls, **kwargs):
        fqid = data.get('id')
        if not fqid:
            raise ValidationError(f"{obj_cls.__name__.lower()} is required")
        existing_obj = obj_cls.objects.filter(fqid=fqid).first()
        if existing_obj:
            serializer = serializer_cls(existing_obj, data=data, context={"request": request}, partial=True, many=False)
        else:
            serializer = serializer_cls(data=data, context={"request": request}, many=False)
        serializer.is_valid(raise_exception=True)
        return serializer.save(fqid=fqid, **kwargs)
        
    def update_author(field):
        author_data = request.data.get(field)
        if not author_data:
            raise ValidationError(f"{field} is required")
        
        return create_or_update_obj(author_data, Author, AuthorSerializer)
    
    # atomic transaction will rollback author update if entry/like/comment objects aren't valid
    with transaction.atomic():
        if type == 'entry':
            author = update_author('author')
            create_or_update_obj(request.data, Entry, EntrySerializer, author=author)
            return Response(data={"success": "The entry was received by the inbox"}, status=status.HTTP_200_OK)
        # For now remote nodes can technically edit comments if they sent a comment with the same fqid
        elif type == 'comment':
            author = update_author('author')
            create_or_update_obj(request.data, Comment, CommentSerializer, author=author)
            return Response(data={"success": "The comment was received by the inbox"}, status=status.HTTP_200_OK)
        elif type == 'like':
            author = update_author('author')
        elif type == 'follow':
            actor = update_author('actor')
            object = update_author('object')
    
    return Response(data={"error": "Invalid object type"}, status=status.HTTP_400_BAD_REQUEST)