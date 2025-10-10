from django.urls import path
from . import views

app_name = 'peachpuff'
urlpatterns = [
    path('', views.stream, name='stream'),
    path('create/', views.create, name='create'),
    path('profile/<str:username>/', views.profile, name='profile'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register, name='register'),
]
