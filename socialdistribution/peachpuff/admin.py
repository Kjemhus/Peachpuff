from django.contrib import admin

from .models import Author, Entry, Comment, Like, CommentLike, EntryLike, Follow

# class AuthorAdmin(admin.ModelAdmin):
#     list_display = ('id', 'display_name', 'github_url', 'is_admin','follower_count', 'list_followers')
#     fields = ('id', 'display_name', 'password', 'github_url', 'profile_image', 'is_admin',)
#     # filter_horizontal = ('followers',) # allows for the "followers" field to not list out just every user/author registered in database (can select instead or leave empty)

# TODO: Clean this up 
# The following written with completion assistance from OpenAi, ChatGPT, 2025-10-15
class FollowInlineFollowers(admin.TabularInline):
    model = Follow
    fk_name = 'following'  # shows who follows this author
    verbose_name = 'Follower'
    verbose_name_plural = 'Followers'
    extra = 0
    readonly_fields = ('follower', 'status', 'published')

class FollowInlineFollowing(admin.TabularInline):
    model = Follow
    fk_name = 'follower'  # shows who this author follows
    verbose_name = 'Following'
    verbose_name_plural = 'Following'
    extra = 0
    readonly_fields = ('following', 'status', 'published')

class AuthorAdmin(admin.ModelAdmin):
    list_display = ('id', 'display_name', 'github_url', 'is_admin', 'follower_count', 'following_count')
    fields = ('user', 'id', 'display_name', 'password', 'github_url', 'profile_image', 'is_admin')
    inlines = [FollowInlineFollowers, FollowInlineFollowing]

admin.site.register(Author, AuthorAdmin)
admin.site.register(Follow)
admin.site.register(Entry)
admin.site.register(Comment)
admin.site.register(Like)
admin.site.register(CommentLike)
admin.site.register(EntryLike)