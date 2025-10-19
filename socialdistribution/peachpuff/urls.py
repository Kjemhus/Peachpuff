from django.urls import path
from . import views
from . import api

urlpatterns = [
    path('', views.stream, name='stream'),
    path('create/', views.create, name='create'),
    path('profile/', views.profile, name='profile'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register, name='register'),

    # APIs
    
    # Inbox
    path('api/authors/<int:author_serial>/inbox', api.inbox, name='inbox'),

    # Comments
    path('api/authors/<int:author_serial>/entries/<int:entry_serial>/comments', api.comments_serial, name='comments_serial'),
    path('api/entries/<path:entry_fqid>/comments', api.comments_fqid, name='comments_fqid'),
    path('api/authors/<int:author_serial>/entries/<int:entry_serial>/comment/<path:comment_fqid>', api.comment, name='comment'),
    path('api/authors/<int:author_serial>/commented', api.commented_author_serial, name='commented_author_serial'),
    path('api/authors/<path:author_fqid>/commented', api.commented_author_fqid, name='commented_author_fqid'),
    path('api/authors/<int:author_serial>/commented/<int:comment_serial>', api.commented_serial, name='commented_serial'),
    path('api/commented/<path:comment_fqid>', api.commented_fqid, name='commented_fqid'),

    # Likes
    path('api/authors/<int:author_serial>/entries/<int:entry_serial>/likes', api.likes_entry_serial, name='like_entry_serial'),
    path('api/entries/<path:entry_fqid>/likes', api.likes_entry_fqid, name='like_entry_fqid'),
    path('api/authors/<int:author_serial>/entries/<int:entry_serial>/comments/<path:comment_fqid>/likes', api.likes_comment, name='likes_comment'),
    path('api/authors/<int:author_serial>/liked', api.liked_author_serial, name='liked_author_serial'),
    path('api/authors/<path:author_fqid>/liked', api.liked_author_fqid, name='liked_author_fqid'),
    path('api/authors/<int:author_serial>/liked/<int:like_serial>', api.like_serial, name='like_serial'),
    path('api/liked/<path:like_fqid>', api.like_fqid, name='like_fqid')
]