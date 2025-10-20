from django.urls import path
from . import views, apis

urlpatterns = [
    path('', views.stream, name='stream'),
    path('create/', views.create, name='create'),
    path('accept_request/<str:request_id>/', views.accept_request, name='accept_request'),
    path('profile/<str:username>/', views.profile, name='profile'),
    path('profile/<str:username>/edit/', views.edit_profile, name='edit_profile'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register, name='register'),
]
