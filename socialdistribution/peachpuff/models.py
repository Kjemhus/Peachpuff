from django.db import models
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey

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

class Author(BaseObjectModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    id = models.CharField(primary_key=True, max_length = 200) # username
    display_name = models.CharField(max_length=200) # display name must not be blank/empty
    github_url = models.URLField(blank=True) # don't have to include github url - set blank=True?
    password = models.CharField(max_length=128) # max_length=128: safe margin for hashing schemes
    profile_image = models.ImageField(blank=True) # can be empty - set blank=True later on?
    is_admin = models.BooleanField(default=False)

    followers = models.ManyToManyField("self", symmetrical=False, through="Follow", related_name="following")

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
        return f'{base_url}/api/authors/{self.id}'

    # In Python, a "decorator" is a special tool that makes a method behave like a simple attribute.
    # So, this "@property" is calculated on the fly, but I also want to add it to the admin panel
    @property
    def get_friends(self):
        """returns Author object list of mutual followers (friends)"""
        follower_ids = Follow.objects.filter(following=self, status="ACCEPTED").values_list('follower_id', flat=True)
        following_ids = Follow.objects.filter(follower=self, status="ACCEPTED").values_list('following_id', flat=True)
        mutual_friends = Author.objects.filter(id__in=follower_ids).filter(id__in=following_ids)
        return mutual_friends # returns list (flat=True) of mutual friends of this author by ID

    def get_friends_followobj(self):
        """returns Follower object list of mutual followers (friends)"""
        follower_ids = Follow.objects.filter(following=self, status="ACCEPTED").values_list('follower_id', flat=True)
        following_ids = Follow.objects.filter(follower=self, status="ACCEPTED").values_list('following_id', flat=True)
        # find the set of Author IDs that are in BOTH lists (mutual friends)
        mutual_friend_ids = set(follower_ids) & set(following_ids)
        
        #Query the Follow objects
        #    a) This author is the 'follower' (outbound follow)
        #    b) The 'following' author's ID is one of the mutual_friend_ids
        #    c) The status is 'ACCEPTED'
        mutual_follows = Follow.objects.filter(
            follower=self, 
            following_id__in=list(mutual_friend_ids),
            status="ACCEPTED"
        )
        return mutual_follows
    
    def friends_count(self):
        follower_ids = Follow.objects.filter(following=self, status="ACCEPTED").values_list('follower_id', flat=True)
        following_ids = Follow.objects.filter(follower=self, status="ACCEPTED").values_list('following_id', flat=True)
        mutual_friends = Author.objects.filter(id__in=follower_ids).filter(id__in=following_ids)
        return len(mutual_friends)

    def get_follow_requests(self):
        #follower_ids_req = Follow.objects.filter(following=self, status="REQUESTED").values_list('follower_id', flat=True)
        return Follow.objects.filter(following=self,status="REQUESTED")

    def follow_requests_count(self):
        follower_ids_req = Follow.objects.filter(following=self, status="REQUESTED").values_list('follower_id', flat=True)
        return len(follower_ids_req)

    def accept_request(self, follow_request):
        follow_request.status = "ACCEPTED"
        follow_request.save()

    #def is following. Return true if userid is following this user.

class Follow(models.Model):
    follower = models.ForeignKey(Author, related_name="follows", on_delete=models.CASCADE)
    following = models.ForeignKey(Author, related_name="followed_by", on_delete=models.CASCADE)
    status = models.CharField(choices=FOLLOW_STATUS_CHOICES, default="REQUESTED")
    published = models.DateTimeField(auto_now_add=True)

    def get_debug_data(self):
        # model_to_dict safely extracts all model field data into a dictionary
        return model_to_dict(self)

class Like (BaseObjectModel):
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    published = models.DateTimeField(auto_now_add=True)

    object_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object = models.URLField()
    content_object = GenericForeignKey('object_type', 'object')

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
    published = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def build_fqid(self, base_url):
        return f'{base_url}/api/authors/{self.author.id}/entries/{self.id}'

class Comment(BaseObjectModel):
    author = models.ForeignKey(Author, on_delete=models.CASCADE, to_field='fqid')
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, to_field='fqid')
    published = models.DateTimeField(auto_now_add=True)
    content_type = models.CharField()
    content = models.TextField()

    def build_fqid(self, base_url):
        return f'{base_url}/api/authors/{self.author.id}/commented/{self.id}'

