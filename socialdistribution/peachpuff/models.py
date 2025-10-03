from django.db import models
from datetime import datetime

VISIBILITY_CHOICES = [
    ("PUBLIC", "Public"),
    ("FRIENDS", "Friends"),
    ("UNLISTED", "Unlisted"),
    ("DELETED", "Deleted")
]

class Author(models.Model):
    id = models.CharField(primary_key=True) # username
    display_name = models.CharField()
    github_url = models.ImageField()
    password = models.CharField()
    # for now a URL to the image, potentially add an ability actual image
    profile_image = models.URLField()
    is_admin = models.BooleanField()

class Entry(models.Model):
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    title = models.CharField()
    description = models.CharField()
    content_type = models.CharField()
    content = models.TextField()
    visibility = models.CharField(choices=VISIBILITY_CHOICES, default="PUBLIC")
    deleted = models.BooleanField()
    published = models.DateTimeField(default=datetime.now)

class Comment(models.Model):
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE)
    published = models.DateTimeField(default=datetime.now)
    content_type = models.CharField()
    content = models.TextField()

class Like(models.Model):
    author = models.ForeignKey(Author, on_delete=models.CASCADE)
    published = models.DateTimeField(default=datetime.now)

class CommentLike(Like):
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE)

class EntryLike(Like):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE)