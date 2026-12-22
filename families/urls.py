from django.urls import path

from . import views

urlpatterns = [
    path("family", views.FamilyView.as_view()),
    path("family/members", views.MemberListView.as_view()),
    path("family/members/<int:pk>", views.MemberDetailView.as_view()),
    path("family/invites", views.InviteCreateView.as_view()),
    path("family/invites/accept", views.InviteAcceptView.as_view()),
]
