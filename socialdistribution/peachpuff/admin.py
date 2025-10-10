from django.contrib import admin
from .models import Author, Entry, Comment, Like, CommentLike, EntryLike

admin.site.register(Author)
admin.site.register(Entry)
admin.site.register(Comment)
admin.site.register(Like)
admin.site.register(CommentLike)
admin.site.register(EntryLike)
