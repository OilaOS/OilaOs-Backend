from django.urls import path

from . import views

urlpatterns = [
    path("pharmacy/organizations", views.OrganizationCreateView.as_view()),
    path("pharmacy/me", views.ProfileView.as_view()),
    path("pharmacy/branches", views.BranchListView.as_view()),
    path("pharmacy/branches/<int:pk>", views.BranchDetailView.as_view()),
    path("pharmacy/staff", views.StaffListView.as_view()),
    path("pharmacy/staff/<int:pk>", views.StaffDetailView.as_view()),
    path("pharmacy/offers", views.OfferListView.as_view()),
    path("pharmacy/offers/<int:pk>", views.OfferDetailView.as_view()),
    path("pharmacy/api-keys", views.ApiKeyListView.as_view()),
    path("pharmacy/api-keys/<int:pk>", views.ApiKeyDetailView.as_view()),
    path("pharmacy/sync/prices", views.PriceSyncView.as_view()),
    path("pharmacy/imports", views.ImportListView.as_view()),
    path("pharmacy/imports/<int:pk>", views.ImportDetailView.as_view()),
    path("pharmacy/imports/<int:pk>/apply", views.ImportApplyView.as_view()),
    path("pharmacy/imports/<int:pk>/rows", views.ImportRowListView.as_view()),
    path("pharmacy/imports/<int:pk>/rows/<int:row_id>/match", views.ImportRowMatchView.as_view()),
]
