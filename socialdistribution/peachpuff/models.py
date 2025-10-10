from django.db import models
from datetime import datetime

VISIBILITY_CHOICES = [
    ("PUBLIC", "Public"),
    ("FRIENDS", "Friends"),
    ("UNLISTED", "Unlisted"),
    ("DELETED", "Deleted")
]

FOLLOW_STATUS_CHOICES = [
    ("REQUESTED", "Requested"),
    ("ACCEPTED", "Accepted"),
    ("DECLINED", "Declined"),
]

class Author(models.Model):
    id = models.CharField(primary_key=True) # username
    display_name = models.CharField(null=True, blank=True)
    github_url = models.URLField(null=True, blank=True)
    password = models.CharField(null=True, blank=True)
    profile_image = models.ImageField(null=True, blank=True)
    is_admin = models.BooleanField(null=True, blank=True)
    followers = models.ManyToManyField("self", symmetrical=False, through="Follow", related_name="following")

    def follower_count(self):
        return Follow.objects.filter(following=self, status="ACCEPTED").count()
    
    def following_count(self):
        return Follow.objects.filter(follower=self, status="ACCEPTED").count()

class Follow(models.Model):
    follower = models.ForeignKey(Author, related_name="follows", on_delete=models.CASCADE)
    following = models.ForeignKey(Author, related_name="followed_by", on_delete=models.CASCADE)
    status = models.CharField(choices=FOLLOW_STATUS_CHOICES, default="REQUESTED")
    published = models.DateTimeField(auto_now_add=True)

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
