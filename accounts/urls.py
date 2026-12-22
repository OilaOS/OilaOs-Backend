from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("auth/otp/request", views.OTPRequestView.as_view()),
    path("auth/otp/verify", views.OTPVerifyView.as_view()),
    path("auth/token/refresh", TokenRefreshView.as_view()),
    path("auth/logout", views.LogoutView.as_view()),
    path("me", views.MeView.as_view()),
]
