from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from .models import Author, Entry, Like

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
    id = serializers.URLField(source='fqid')

    class Meta:
        model = Author
        fields = ['id', 'display_name', 'github_url', 'profile_image', 'is_admin']

        # TODO: should username should be read only (not changeable)?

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
