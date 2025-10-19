from django.urls import path
from . import views, apis

urlpatterns = [
    path('', views.stream, name='stream'),
    path('create/', views.create, name='create'),
    path('profile/<str:username>/', views.profile, name='profile'),
    path('profile/<str:username>/edit/', views.edit_profile, name='edit_profile'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register, name='register'),

    # API endpoints
    path('api/authors/', apis.handle_author_list, name='handle_author_list'),
    path('api/authors/<str:AUTHOR_SERIAL>/', apis.handle_author_profile, name='handle_author_profile'),
]
