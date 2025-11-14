from django.core.paginator import InvalidPage

from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from rest_framework.exceptions import NotFound

from .models import Author, Entry, Like, Comment

from django.contrib.contenttypes.models import ContentType

from urllib.parse import quote

class StandardResultsSetPagination(PageNumberPagination):
    page_query_param = 'page'
    page_size_query_param = 'size'

    def __init__(self, nested=False):
        super().__init__()
        self.nested = nested

    def paginate_queryset(self, queryset, request, view=None):
        self.request = request
        page_size = self.get_page_size(request)
        if not page_size:
            return None

        paginator = self.django_paginator_class(queryset, page_size)
        # for nested objects (e.g., comments within an entry object), always return the first page
        page_number = 1 if self.nested else self.get_page_number(request, paginator)

        try:
            self.page = paginator.page(page_number)
        except InvalidPage as e:
            msg = self.invalid_page_message.format(
                page_number=page_number, message=str(e)
            )
            raise NotFound(msg)

        if paginator.num_pages > 1 and self.template is not None:
            # The browsable API should display pagination controls.
            self.display_page_controls = True

        return list(self.page)

    def get_paginated_response(self, data, type, id=None, web=None):
        response = {
            'type': type,
            'page_number': self.page.number,
            'size': self.page.paginator.per_page,
            'count': self.page.paginator.count,
            'src': data
        }
        if web is not None:
            response['web'] = web
        if id is not None:
            response['id'] = id
        return Response(response)
    
class BaseSerializer(serializers.ModelSerializer):
    type = serializers.SerializerMethodField()

    def get_type(self, obj):
        raise NotImplementedError("Child serializers must implement get_type")
    
    def validate(self, attrs):
        if (self.initial_data.get('type') != self.get_type(None)):
            raise serializers.ValidationError("Invalid or missing type")
        return attrs
    
class AuthorSerializer(BaseSerializer):
    id = serializers.URLField(source="fqid", read_only=True, help_text="Fully-qualified ID URL for this author (must match GET URL).")
    host = serializers.SerializerMethodField(help_text="The host base URL where this author is located (e.g. http://nodeaaaa/api/).")
    displayName = serializers.CharField(source="display_name", help_text="Human-readable display name for the author (used in UI).")
    github = serializers.CharField(source="github_url", help_text="The public Github URL for the author (optional).", required=False, allow_null=True)
    profileImage = serializers.ImageField(source="profile_image", allow_null=True, required=False, help_text="URL of the author's profile image (recommended to be an absolute URL).")
    web = serializers.SerializerMethodField(help_text="HTML profile page for the author.")

    class Meta:
        model = Author
        fields = ['type', 'id', 'host', 'displayName', 'github', 'profileImage', 'web']
        read_only_fields = ['type', 'id', 'web', 'user', 'is_admin']
    
    # Return the full API URL for the author's node
    # Format: "http://<node>/api/"
    def get_host(self, author_obj) -> str:
        request = self.context.get("request")
        base_url = request.build_absolute_uri("/").rstrip("/")
        return f"{base_url}/api/"
    
    # Return the full URL to author's HTML profile page
    # Format: "http://<node>/authors/<id>"
    def get_web(self, author_obj):
        request = self.context.get("request")
        base_url = request.build_absolute_uri("/").rstrip("/")
        return f"{base_url}/authors/{author_obj.user.username}/"
    
    def get_type(self, obj):
        return 'author'
    
class LikeSerializer(BaseSerializer):
    id = serializers.URLField(source='fqid', read_only=True)
    author = AuthorSerializer(read_only=True)

    def get_type(self, obj):
        return 'like'

    class Meta:
        model = Like
        fields = ['type', 'author', 'published', 'id', 'object']

class EntrySerializer(BaseSerializer):
    id = serializers.URLField(source='fqid', read_only=True)
    web = serializers.SerializerMethodField()
    contentType = serializers.CharField(source='content_type')
    author = AuthorSerializer(read_only=True)
    comments = serializers.SerializerMethodField()
    likes = serializers.SerializerMethodField()

    def get_likes(self, obj):
        request = self.context.get('request')
        paginator = StandardResultsSetPagination(nested=True)
        likes_qs = Like.objects.filter(
            object=obj.fqid,
            object_type=ContentType.objects.get_for_model(Entry)
        ).order_by('-published').all()
        page = paginator.paginate_queryset(likes_qs, request)

        web_url = obj.fqid.replace('/api/', '/', 1)
        response = paginator.get_paginated_response(
            LikeSerializer(page, many=True, context=self.context).data,
            'likes',
            f'{obj.fqid}/likes',
            web_url
        )
        return response.data
    
    def get_comments(self, obj):
        request = self.context.get('request')
        paginator = StandardResultsSetPagination(nested=True)
        comments_qs = Comment.objects.filter(
            entry=obj,
        ).order_by('-published').all()
        page = paginator.paginate_queryset(comments_qs, request)

        web_url = obj.fqid.replace('/api/', '/', 1)
        response = paginator.get_paginated_response(
            CommentSerializer(page, many=True, context=self.context).data,
            'comments',
            f'{obj.fqid}/comments',
            web_url
        )
        return response.data

    def get_web(self, obj):
        web_url = obj.fqid.replace('/api/', '/', 1)
        return web_url
    
    def get_type(self, obj):
            return 'entry'
    
    def create(self, validated_data):
        request = self.context.get('request')
        validated_data['author'] = Author.objects.get(user=request.user)
        entry = Entry(**validated_data)
        entry.save(base_url=f"{request.scheme}://{request.get_host()}")
        return entry

    class Meta:
        model = Entry
        fields = ['type',
                  'title',
                  'id',
                  'web',
                  'description',
                  'contentType',
                  'content',
                  'author',
                  'comments',
                  'likes',
                  'published',
                  'visibility'
                  ]


class CommentSerializer(BaseSerializer):
    id = serializers.URLField(source='fqid', read_only=True)
    author = AuthorSerializer(read_only=True)
    comment = serializers.CharField(source='content')
    contentType = serializers.CharField(source='content_type', default='text/plain')
    likes = serializers.SerializerMethodField()

    def get_likes(self, obj):
        request = self.context.get('request')
        paginator = StandardResultsSetPagination(nested=True)
        likes_qs = Like.objects.filter(
            object=obj.fqid,
            object_type=ContentType.objects.get_for_model(Comment)
        ).order_by('-published').all()
        page = paginator.paginate_queryset(likes_qs, request)

        web_url = obj.entry.fqid.replace('/api/', '/', 1)
        response = paginator.get_paginated_response(
            LikeSerializer(page, many=True, context=self.context).data,
            'likes',
            f'{obj.entry.fqid}/comments/{quote(obj.fqid, safe="")}/likes',
            web_url
        )
        return response.data
    
    def get_type(self, obj):
        return 'comment'
    
    def validate(self, attrs):
        attrs = super().validate(attrs)

        if attrs.get("content_type") != "text/plain" and attrs.get("content_type") is not None:
            raise serializers.ValidationError("Only text content is supported for comments")
        return attrs
    
    def create(self, validated_data):
        request = self.context.get('request')
        validated_data['author'] = Author.objects.get(user=request.user)
        entry = Comment(**validated_data)
        entry.save(base_url=f"{request.scheme}://{request.get_host()}")
        return entry

    class Meta:
        model = Comment
        fields = ['type', 'author', 'comment', 'contentType', 'published', 'id', 'entry', 'likes']

"""
paginator = StandardResultsSetPagination()
    page = paginator.paginate_queryset(Like.objects.filter(object=comment_fqid, object_type=ContentType.objects.get_for_model(Comment)).all(), request)
    return paginator.get_paginated_response(likeserializer(page, many=true).data, 'likes', f'{author.fqid}/liked', author.fqid.replace('/api/', '/', 1))
"""
