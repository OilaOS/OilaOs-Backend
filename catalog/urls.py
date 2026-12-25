from django.urls import path

from . import views

urlpatterns = [
    path("catalog/products", views.ProductSearchView.as_view()),
    path("catalog/scan", views.ScanView.as_view()),
    path("catalog/products/<int:pk>/offers", views.ProductOfferListView.as_view()),
]
