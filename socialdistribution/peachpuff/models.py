from django.db import models
from django.db.models import Q, F, Exists, OuterRef
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from itertools import chain
from django.core.exceptions import ValidationError

#for debugging purposes this import, model_to_dict allows us to print the follow object we get back in 
#detail so we can see the atrtributes we can work with
from django.forms.models import model_to_dict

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

class BaseObjectModel(models.Model):
    fqid = models.URLField(unique=True)

    class Meta:
        abstract = True

    def build_fqid(self, base_url):
        raise NotImplementedError("Subclasses must override build_fqid()")

    def save(self, *args, base_url=None, **kwargs):
        creating = self.pk is None
        super().save(*args, **kwargs)
        if creating and not self.fqid:
            if not base_url:
                raise TypeError("Base URL must be provided")
            self.fqid = self.build_fqid(base_url)
            super().save(update_fields=["fqid"])

class ForeignNode(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    url = models.URLField(unique=True)
    # Max length comes from Django User
    username = models.CharField(unique=True, max_length=150)
    password = models.CharField(max_length=128)

    # boolean for whether we should actively communicate with this node (toggled on & off by node admin)
    enabled = models.BooleanField(default=True)

class Author(BaseObjectModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True)
    display_name = models.CharField(max_length=200) # display name must not be blank/empty
    github_url = models.URLField(default="", blank=True, null=True) # don't have to include github url - set blank=True?
    profile_image = models.URLField(max_length=500, blank=True, null=True)
    host = models.URLField(max_length=150) # author's host (without /api/ at the end)
    web = models.URLField(max_length=150)
    is_admin = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    github_last_checked = models.DateTimeField(null=True, blank=True)
    github_last_event_id = models.CharField(max_length=200, blank=True, default="")

    @property
    def followers(self):
        return Author.objects.filter(follows__following=self, follows__status="ACCEPTED")
    
    @property
    def following(self):
        return Author.objects.filter(followed_by__follower=self, followed_by__status="ACCEPTED")
    
    @property
    def remote_followers(self):
        """Returns all followers from remote nodes."""
        return Author.objects.filter(follows__following=self, follows__status="ACCEPTED", user__isnull=True)
    
    def get_class_name(self):
        """Returns the simple name of the class (e.g., 'Author'). for debugging purposes"""
        return self.__class__

    def get_debug_data(self):
        # model_to_dict safely extracts all model field data into a dictionary
        return model_to_dict(self)
    
    def get_followers(self):
        return Follow.objects.filter(following=self, status="ACCEPTED")

    def follower_count(self):
        #ONLY Shows "ACCEPTED" follows, not "REQUESTED"
        return Follow.objects.filter(following=self, status="ACCEPTED").count()
    
    def following_count(self):
        return Follow.objects.filter(follower=self, status="ACCEPTED").count()

    def has_liked_object(self, fqid):
        return Like.objects.filter(author=self, object=fqid).exists()

    def build_fqid(self, base_url):
        return f'{base_url}/api/authors/{self.id.strip().rstrip("/")}'
    
    def get_web(self):
        url = self.fqid.replace("/api/", "/", 1)
        return url[:url.rindex('/') + 1] + self.user.username

    # In Python, a "decorator" is a special tool that makes a method behave like a simple attribute.
    # So, this "@property" is calculated on the fly, but I also want to add it to the admin panel
    @property
    def get_friends(self):
        """returns Author object list of mutual followers (friends)"""
        incoming = Follow.objects.filter(follower=OuterRef("fqid"), following=self, status="ACCEPTED")
        outgoing = Follow.objects.filter(follower=self, following=OuterRef("fqid"), status="ACCEPTED")

        return Author.objects.annotate(is_incoming=Exists(incoming), is_outgoing=Exists(outgoing)).filter(is_incoming=True, is_outgoing=True)

    def get_friends_followobj(self):
        """returns Follower object list of mutual followers (friends)"""
        #Query the Follow objects
        #    a) This author is the 'follower' (outbound follow)
        #    b) The 'following' author's ID is one of the mutual_friend_ids
        #    c) The status is 'ACCEPTED'
        mutual_follows = Follow.objects.filter(
            follower_id__in=list(self.get_friends),
            following=self, 
            status="ACCEPTED"
        )
        return mutual_follows
    
    def friends_count(self):
        return self.get_friends.count()

    def get_follow_requests(self):
        #follower_ids_req = Follow.objects.filter(following=self, status="REQUESTED").values_list('follower_id', flat=True)
        return Follow.objects.filter(following=self,status="REQUESTED")

    def follow_requests_count(self):
        follower_ids_req = Follow.objects.filter(following=self, status="REQUESTED").values_list('follower_id', flat=True)
        return len(follower_ids_req)

    def accept_request(self, follow_request):
        follow_request.status = "ACCEPTED"
        follow_request.save()
        

    def link_github(self):
        """Initializes GitHub tracking when an author links a GitHub account to their profile."""
        from .github_activity import fetch_github_events, get_github_username # Local import to avoid circular imports
        username = get_github_username(self.github_url)
        events = fetch_github_events(username)
        if events:
            self.github_last_event_id = events[0].get("id")
        self.github_last_checked = timezone.now()

    def unlink_github(self):
        """Resets GitHub tracking when an author unlinks a GitHub account from their profile."""
        self.github_last_checked = None
        self.github_last_event_id = ""
        Entry.objects.filter(author=self, title="GitHub Activity").delete() # Delete author's previous GitHub entries

class Follow(models.Model):
    follower = models.ForeignKey(Author, related_name="follows", on_delete=models.CASCADE, to_field='fqid')
    following = models.ForeignKey(Author, related_name="followed_by", on_delete=models.CASCADE, to_field='fqid')
    status = models.CharField(choices=FOLLOW_STATUS_CHOICES, default="REQUESTED")
    published = models.DateTimeField(auto_now_add=True)

    # SQL constraint validation
    def clean(self):
        # Prevent a user from following themselves
        if self.follower == self.following:
            raise ValidationError(
                "A user cannot follow themselves."
            )
        
        # Prevent duplicates before hitting the database
        # This checks if an identical (follower, following) pair already exists in the database.
        if self.pk is None and Follow.objects.filter(
            follower=self.follower, 
            following=self.following
        ).exists():
            raise ValidationError(
                "This follow relationship already exists."
            )

    # 2. OVERRIDE save() TO ENSURE clean() IS ALWAYS RUN
    def save(self, *args, **kwargs):
        # Full clean is called automatically by ModelForm, but NOT when using model.save() directly
        # By calling it here, we ensure validation runs every time model.save() is used.
        self.full_clean()
        super().save(*args, **kwargs)

    def get_debug_data(self):
        # model_to_dict safely extracts all model field data into a dictionary
        return model_to_dict(self)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                name='unique_follower_objs',
                #these two Follow objects can not exsist at the same time: 
                # user1 has follower user3
                # user1 has follower user3 
                # and vice versa with following
                fields=['follower', 'following']
            ),
            models.CheckConstraint(
                # F('following') references the value of the 'following' field
                # Q(follower=F('following')) checks for equality
                # ~Q(...) negates the equality, enforcing "NOT EQUAL"
                check=~Q(follower=F('following')),
                name='check_no_self_follow'
            )
        ]

class Like (BaseObjectModel):
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    published = models.DateTimeField(auto_now_add=True)

    object_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object = models.URLField()

    @property
    def content_object(self):
        model_class = self.object_type.model_class()
        return model_class.objects.filter(fqid=self.object).first()

    @staticmethod
    def get_accessible_author_likes(author, request_user):
        if request_user != author.user:
            viewer = Author.objects.filter(user__username=request_user.username).first()
            accessible_entries = Entry.get_entries(viewer, include_self=True)
        else:
            accessible_entries = Entry.objects.filter(deleted=False)
        entry_type = ContentType.objects.get_for_model(Entry)
        comment_type = ContentType.objects.get_for_model(Comment)
        accessible_comments = Comment.objects.filter(entry__in=accessible_entries).select_related("entry")
        entry_likes = Like.objects.filter(author=author, object_type=entry_type, object__in=accessible_entries.values_list("fqid", flat=True))
        comment_likes = Like.objects.filter(author=author, object_type=comment_type, object__in=accessible_comments.values_list("fqid", flat=True))

        return entry_likes.union(comment_likes).order_by("-published")

    def build_fqid(self, base_url):
        return f'{base_url}/api/authors/{self.author.id}/liked/{self.id}'
    
    class Meta:
        unique_together = ('author', 'object')

class Entry(BaseObjectModel):
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    title = models.CharField(max_length=255) # do we want title to be mandatory?
    description = models.CharField(max_length=500) # do we want description to be mandatory, & how many chars?
    content_type = models.CharField(max_length=100)
    content = models.TextField() # can be empty - set blank=True later on?
    visibility = models.CharField(choices=VISIBILITY_CHOICES, default="PUBLIC")
    deleted = models.BooleanField(default=False)
    published = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def build_fqid(self, base_url):
        return f'{base_url}/api/authors/{self.author.id}/entries/{self.id}'

    def has_read_access(self, user, user_knows_url):
        if self.deleted:
            return False
        if self.visibility == "PUBLIC" or (self.visibility == "UNLISTED" and user_knows_url):
            return True
        if not user.is_authenticated:
            return False
        if self.author.user and self.author.user.username == user.username:
            return True
        requesting_author = Author.objects.get(user__username=user.username)
        if self.visibility == "UNLISTED":
            return requesting_author in self.author.followers
        return requesting_author in self.author.get_friends
    
    def has_write_access(self, user):
        if not user.is_authenticated or self.deleted:
            return False
        if self.author.user and self.author.user.username == user.username:
            return True
        return False
    
    @staticmethod
    def get_entries(viewer, author=None, include_self=False):
        # entries & visibility logic:
        # citation/source for the .filter(Q()...) part to allow any entries matching the different visibility filters to be shown in stream:
        # https://stackoverflow.com/questions/5783588/django-filter-on-same-option-with-multiple-possibilities 
        if viewer:
            # in the api, viewer needs to see their own unlisted and friends-only entries, so we add it to following and friends
            following = chain(viewer.following, [viewer])
            author_friends = chain(viewer.get_friends, [viewer])   # mutual friends: if user follows another user who follows them back, this is a friend-relationship
        else:
            following = author_friends = []

        entry_filter = (
            Q(visibility='PUBLIC', deleted=False) |
            Q(visibility='FRIENDS', author__in=author_friends, deleted=False) |
            Q(visibility='UNLISTED', author__in=following, deleted=False)
        )

        if author:
            entry_filter &= Q(author=author)

        entries = Entry.objects.filter(entry_filter).select_related('author').order_by('-published') # order by attribute "published" to see most recent entries first!
        
        if include_self:
            # in the api, we need to include author's own entries
            return entries.all()

        # exclude author's own entries in their stream
        return entries.exclude(author=viewer).all()
    
class DeliveryRecord(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE)
    remote_author = models.ForeignKey(Author, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('entry', 'remote_author')

class Comment(BaseObjectModel):
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, to_field='fqid')
    published = models.DateTimeField(auto_now_add=True)
    content_type = models.CharField()
    content = models.TextField()

    def build_fqid(self, base_url):
        return f'{base_url}/api/authors/{self.author.id}/commented/{self.id}'

