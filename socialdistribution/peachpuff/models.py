from django.db import models
from datetime import datetime

VISIBILITY_CHOICES = [
    ("PUBLIC", "Public"),
    ("FRIENDS", "Friends"),
    ("UNLISTED", "Unlisted"),
    ("DELETED", "Deleted")
]

class Author(models.Model):
    id = models.CharField(primary_key=True, max_length = 200) # username
    fqid = models.URLField(unique=True)
    display_name = models.CharField(max_length=200) # display name must not be blank/empty
    github_url = models.URLField(blank=True) # don't have to include github url - set blank=True?
    password = models.CharField(max_length=128) # max_length=128: safe margin for hashing schemes
    profile_image = models.ImageField(blank=True) # can be empty - set blank=True later on?
    is_admin = models.BooleanField(default=False)
    follows = models.ManyToManyField("self", symmetrical=False, related_name="followers", blank=True)

    @property
    def friends(self):
        """returns mutual followers (friends)"""
        mutual_friends = self.follows.filter(id__in=self.followers.values_list("id", flat=True))
        return mutual_friends # returns list (flat=True) of mutual friends of this author by ID


class Entry(models.Model):
    fqid = models.URLField(unique=True)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    title = models.CharField(max_length=255) # do we want title to be mandatory?
    description = models.CharField(max_length=500) # do we want description to be mandatory, & how many chars?
    content_type = models.CharField(max_length=100)
    content = models.TextField() # can be empty - set blank=True later on?
    visibility = models.CharField(choices=VISIBILITY_CHOICES, default="PUBLIC")
    deleted = models.BooleanField(default=False)
    published = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class Comment(models.Model):
    fqid = models.URLField(unique=True)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, to_field='fqid')
    published = models.DateTimeField(default=datetime.now)
    content_type = models.CharField()
    content = models.TextField()

class Like(models.Model):
    fqid = models.URLField(unique=True)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    published = models.DateTimeField(default=datetime.now)

    class Meta:
        abstract = True

class CommentLike(Like):
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, to_field='fqid')

class EntryLike(Like):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, to_field='fqid')