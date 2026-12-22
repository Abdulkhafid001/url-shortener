from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("register/", views.register, name="register"),
    path("login/", auth_views.LoginView.as_view(
        template_name="login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("v1/urls/", views.urls_collection, name="urls"),
    path("v1/urls/<str:shortcode>/", views.url_detail, name="url detail"),
    path("<str:shortcode>/", views.visit_url, name="visit url"),  # keep last
]
    