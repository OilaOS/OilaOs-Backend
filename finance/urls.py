from django.urls import path

from . import views

urlpatterns = [
    path("transactions", views.TransactionListView.as_view()),
    path("transactions/<int:pk>", views.TransactionDetailView.as_view()),
    path("summary", views.SummaryView.as_view()),
]
