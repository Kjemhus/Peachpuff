from rest_framework import serializers
from .models import Author, Entry

class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = ['id', 'display_name', 'github_url', 'profile_image', 'is_admin']

        # TODO: should username should be read only (not changeable)?


class EntrySerializer(serializers.Serializer):
    class Meta:
        model = Entry
        fields = ['author', 'title', 'description', 'content_type', 'visibility']
