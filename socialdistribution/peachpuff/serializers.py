from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from .models import Author, Entry, Like, Comment
from django.contrib.contenttypes.models import ContentType

class StandardResultsSetPagination(PageNumberPagination):
    page_query_param = 'page'
    page_size_query_param = 'size'

    def get_paginated_response(self, data, type, id, web):
        return Response({
            'type': type,
            'web': web,
            'id': id,
            'page_number': self.page.number,
            'size': self.page.paginator.per_page,
            'count': self.page.paginator.count,
            'src': data
        })
    
class AuthorSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default="author")
    id = serializers.URLField(source="fqid")
    host = serializers.SerializerMethodField()
    displayName = serializers.CharField(source="display_name")
    github = serializers.CharField(source="github_url")
    profileImage = serializers.ImageField(source="profile_image", allow_null=True, required=False)
    web = serializers.SerializerMethodField()

    class Meta:
        model = Author
        fields = ['type', 'id', 'host', 'displayName', 'github', 'profileImage', 'web']
        read_only_fields = ['type', 'id', 'web', 'user', 'is_admin']
    
    # Return the full API URL for the author's node
    # Format: "http://<node>/api/"
    def get_host(self, author_obj):
        request = self.context.get("request")
        base_url = request.build_absolute_uri("/").rstrip("/")
        return f"{base_url}/api/"
    
    # Return the full URL to author's HTML profile page
    # Format: "http://<node>/authors/<id>"
    def get_web(self, author_obj):
        request = self.context.get("request")
        base_url = request.build_absolute_uri("/").rstrip("/")
        return f"{base_url}/profile/{author_obj.id}/"

class LikeSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default='like')
    id = serializers.URLField(source='fqid')
    author = AuthorSerializer(read_only=True)

    class Meta:
        model = Like
        fields = ['type', 'author', 'published', 'id', 'object']

class EntrySerializer(serializers.Serializer):
    class Meta:
        model = Entry
        fields = ['author', 'title', 'description', 'content_type', 'visibility']
