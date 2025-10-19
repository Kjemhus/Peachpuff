from rest_framework import serializers
from .models import Author, Entry

class AuthorSerializer(serializers.ModelSerializer):
    type = serializers.CharField(default="author")
    id = serializers.SerializerMethodField()
    host = serializers.SerializerMethodField()
    displayName = serializers.CharField(source="display_name")
    github = serializers.CharField(source="github_url")
    profileImage = serializers.ImageField(source="profile_image", allow_null=True, required=False)
    web = serializers.SerializerMethodField()

    class Meta:
        model = Author
        fields = ['type', 'id', 'host', 'displayName', 'github', 'profileImage', 'web']
        read_only_fields = ['type', 'id', 'web', 'user', 'is_admin']

    # Return the full API URL for the author
    # Format: "http://<node>/api/authors/<id>"
    def get_id(self, author_obj):
        request = self.context.get("request")
        base_url = request.build_absolute_uri("/").rstrip("/")
        return f"{base_url}/api/authors/{author_obj.id}/"
    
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

class EntrySerializer(serializers.Serializer):
    class Meta:
        model = Entry
        fields = ['author', 'title', 'description', 'content_type', 'visibility']
