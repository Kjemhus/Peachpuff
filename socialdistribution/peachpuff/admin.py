from django.contrib import admin

from .models import Author, Entry, Comment, Follow, ForeignNode, Like

# TODO: Clean this up 
# Nole: The following written with completion assistance from OpenAi, ChatGPT, 2025-10-15

# TabularInline is designed for direct database relationships (like a ForeignKey or ManyToManyField). 
class FollowInlineFollowers(admin.TabularInline):
    model = Follow
    fk_name = 'following'  # shows who follows this author
    verbose_name = 'Follower'
    verbose_name_plural = 'Followers'
    extra = 0

    # For debugging purposed I want to create new data easily on the admin page
    # I need to comment out the readonly_feilds variable for now, but can put it back later:
    #readonly_fields = ('follower', 'status', 'published')

class FollowInlineFollowing(admin.TabularInline):
    model = Follow
    fk_name = 'follower'  # shows who this author follows
    verbose_name = 'Following'
    verbose_name_plural = 'Following'
    extra = 0

    # For debugging purposed I want to create new data easily on the admin page
    # I need to comment out the readonly_feilds variable for now, but can put it back later:
    # readonly_fields = ('following', 'status', 'published')


class AuthorAdmin(admin.ModelAdmin):
    # list_display is a setting in Django's admin that lets you choose which fields to show as columns on a model's list page
    list_display = ('display_name', 'github_url', 'is_admin', 'follower_count', 'following_count')
    # readonly fields only show on the detail view:
    readonly_fields = ('display_friends', 'github_last_checked', 'github_last_event_id') 
    fields = ('user', 'display_name', 'github_url', 'profile_image', 'is_admin', 'display_friends', 'github_last_checked', 'github_last_event_id')
    inlines = [FollowInlineFollowers, FollowInlineFollowing]

    #Created by Sandra: display_friends is uses the admin.friends property and displays it visually on the admin dashboard
    #Input: a list of author objects
    #Return: a list of friend ids to the admin page
    @admin.display(description='Friends') # Sets the column header text
    def display_friends(self, obj):
        # friends is a list is a calculated property, we can't create an inline display.
        friend_names = [friend.id for friend in obj.get_friends]
        return friend_names or "No friends"

    


admin.site.register(Author, AuthorAdmin)
admin.site.register(Follow)
admin.site.register(Entry)
admin.site.register(Comment)
admin.site.register(Like)
admin.site.register(ForeignNode)