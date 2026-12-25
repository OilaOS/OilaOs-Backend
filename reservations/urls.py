from django.urls import path

from . import views

urlpatterns = [
    path("reservations", views.ReservationListView.as_view()),
    path("reservations/<int:pk>/cancel", views.ReservationCancelView.as_view()),
    path("catalog/offers/<int:pk>/not-found", views.NotFoundReportView.as_view()),
    path("pharmacy/reservations", views.PharmacyReservationListView.as_view()),
    path("pharmacy/reservations/<int:pk>/confirm", views.ConfirmView.as_view()),
    path("pharmacy/reservations/<int:pk>/reject", views.RejectView.as_view()),
    path("pharmacy/reservations/<int:pk>/complete", views.CompleteView.as_view()),
    path("pharmacy/demand", views.DemandView.as_view()),
]
