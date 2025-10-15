from django.contrib import admin

from .models import Author, Entry, Comment, Like, CommentLike, EntryLike, Follow

class AuthorAdmin(admin.ModelAdmin):
    list_display = ('id', 'display_name', 'github_url', 'is_admin')
    fields = ('id', 'display_name', 'password', 'github_url', 'profile_image', 'is_admin', 'follows')
    filter_horizontal = ('follows',) # allows for the "follows" field to not list out just every user/author registered in database (can select instead or leave empty)

admin.site.register(Author, AuthorAdmin)
admin.site.register(Follow)
admin.site.register(Entry)
admin.site.register(Comment)
admin.site.register(Like)
admin.site.register(CommentLike)
admin.site.register(EntryLike)