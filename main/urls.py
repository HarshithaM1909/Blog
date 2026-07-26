from django.urls import path
from . import views

urlpatterns=[
    path('', views.home, name='home'),
    path('logout/', views.logout_view, name='logout'),
    path('sign-up/', views.sign_up, name='sign_up'),
    path('create-post/', views.create_post, name='create_post'),
    path('post/<int:pk>/edit/', views.edit_post, name='edit_post'),
    path('post/<int:pk>/', views.post_detail, name='post_detail'),
    path('post/<int:pk>/like/', views.toggle_like, name='toggle_like'),
]