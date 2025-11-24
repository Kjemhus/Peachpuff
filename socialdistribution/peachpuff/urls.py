from django.urls import path, re_path

from .apis import author_api, comment_api, entry_api, follower_api, inbox_api, like_api
from .views import admin_views, auth_views, entry_views, follower_views, profile_views, stream_views

urlpatterns = [
    path('create/', entry_views.create, name='create'),
    path('authors/<str:username>/edit/', profile_views.edit_profile, name='edit_profile'),
    path('authors/<path:username>/', profile_views.profile, name='profile'),
    path('login/', auth_views.login_view, name='login'),
    path('logout/', auth_views.logout_view, name='logout'),
    path('register/', auth_views.register, name='register'),
    path('entry/<int:entry_id>/edit', entry_views.edit_entry, name='edit_entry'),
    path('entry/<int:entry_id>/delete', entry_views.delete_entry, name='delete_entry'),
    path('authors/<int:author_serial>/entries/<int:entry_serial>', entry_views.entry_view, name='entry_view'),
    path('authors/<int:author_serial>/entries/<int:entry_serial>/image', entry_views.entry_view_image, name='entry_view_image'),

    #Followers

    #Request drop down
    path('accept_request/<int:request_id>/', follower_views.accept_request, name='accept_request'),
    path('reject_request/<int:request_id>/', follower_views.reject_request, name='reject_request'),

    #These two follow buttons are for the main follow/unfollow button on the top right corner of the profile page
    path('follow_author/<int:author_serial>/', follower_views.follow_author, name='follow_author'),
    path('unfollow_author/<int:author_serial>/', follower_views.unfollow_author, name='unfollow_author'),

    path('is_friend/<int:author_id>/<int:asking_author_id>/', follower_views.is_friend, name='is_friend_api'),

    #This is for the followers and friends drop down hover box buttons, unfollow and unfriend
    path('remove_follower/<int:request_id>/', follower_views.remove_follower, name='remove_follower'),

    # APIs

    # search by authors

    # followers
    re_path(r'^api/authors/(?P<author_serial>\d+)/followers/(?P<foreign_author_fqid>.+)/?$', follower_api.specific_follower, name='specific-follower'),
    #this one already exists under # entries in this file
    #path('api/authors/(?P<author_serial>d+)/followers', follower_api.follower_list, name='follower-list'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/following/(?P<foreign_author_fqid>.+)/?$', follower_api.specific_following, name='specific-following'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/following/?$', follower_api.following_list, name='following-list'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/follow_requests/?$', follower_api.follow_request_list, name='follow-requests'),

    # commented
    re_path(r'^api/authors/(?P<author_serial>\d+)/commented/(?P<comment_serial>\d+)/?$', comment_api.commented_serial, name='commented_serial'),

    # entries
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/(?P<entry_serial>\d+)/comments/(?P<comment_fqid>.+)/likes/?$', like_api.likes_comment, name='likes_comment'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/(?P<entry_serial>\d+)/comment/(?P<comment_fqid>.+)/?$', comment_api.comment, name='comment'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/(?P<entry_serial>\d+)/likes/?$', like_api.likes_entry_serial, name='like_entry_serial'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/(?P<entry_serial>\d+)/image/?$', entry_api.get_author_image_entry, name='author_image_entry'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/(?P<entry_serial>\d+)/comments/?$', comment_api.comments_serial, name='comments_serial'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/(?P<entry_serial>\d+)/?$', entry_api.handle_author_entry, name='author_entry'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/liked/(?P<like_serial>\d+)/?$', like_api.like_serial, name='like_serial'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/liked/(?P<object_fqid>.+)/?$', like_api.like_object_fqid, name='like_object_fqid'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/followers/?$', follower_api.follower_list, name='follower-list'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/inbox/?$', inbox_api.inbox),
    re_path(r'^api/authors/(?P<author_serial>\d+)/commented/?$', comment_api.commented_author_serial, name='commented_author_serial'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/liked/?$', like_api.liked_author_serial, name='liked_author_serial'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/?$', entry_api.handle_author_entries, name='author_entries'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/?$', author_api.author_serial, name='author_serial'),
    re_path(r'^api/authors/(?P<author_serial>\d+)/entries/(?P<entry_serial>\d+)/share/?$', entry_api.share_image_entry_admin, name='share_image_entry_admin'),

    # author using fqid
    re_path(r'^api/authors/(?P<author_fqid>.+)/commented/?$', comment_api.commented_author_fqid, name='commented_author_fqid'),
    re_path(r'^api/authors/(?P<author_fqid>.+)/liked/?$', like_api.liked_author_fqid, name='liked_author_fqid'),
    re_path(r'^api/authors/(?P<author_fqid>.+)/?$', author_api.author_fqid, name='author_fqid'),

    re_path(r'^api/authors/?$', author_api.author_list, name='author_list'),
    
    # entries using fqid
    re_path(r'^api/entries/(?P<entry_fqid>.+)/comments/?$', comment_api.comments_fqid, name='comments_fqid'),
    re_path(r'^api/entries/(?P<entry_fqid>.+)/image/?$', entry_api.get_image_entry, name='get_image_entry'),
    re_path(r'^api/entries/(?P<entry_fqid>.+)/likes/?$', like_api.likes_entry_fqid, name='like_entry_fqid'),
    re_path(r'^api/entries/(?P<entry_fqid>.+)/?$>', entry_api.handle_entry, name='entry'),

    re_path(r'^api/commented/(?P<comment_fqid>.+)/?$', comment_api.commented_fqid, name='commented_fqid'),

    re_path(r'^api/liked/(?P<like_fqid>.+)/?$', like_api.like_fqid, name='like_fqid'),
    
    # Admin Panel
    path('admin-panel/author/<str:username>/edit/', admin_views.admin_edit_author, name='admin_edit_author'),
    path('admin-panel/author/<str:username>/delete/', admin_views.admin_delete_author, name='admin_delete_author'),
    path('admin-panel/author/create/', admin_views.admin_create_author, name='admin_create_author'),
    path('admin-panel/verify/', admin_views.admin_verify_authors, name='admin_verify_authors'),
    path('admin-panel/node/add', admin_views.admin_add_node, name='admin_add_node'),
    path('admin-panel/node/<path:url>/delete', admin_views.admin_delete_node, name='admin_delete_node'),
    path('admin-panel/node/<path:url>/edit', admin_views.admin_edit_node, name='admin_edit_node'),
    path('admin-panel/', admin_views.admin_panel, name='admin_panel'),
    path('admin-panel/node/<path:url>/toggle', admin_views.admin_toggle_node, name='admin_toggle_node'),
    
    path('', stream_views.stream, name='stream'),
]
