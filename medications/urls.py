from django.urls import path

from . import views

urlpatterns = [
    path("medications", views.MedicationListView.as_view()),
    path("medications/schedule", views.ScheduleView.as_view()),
    path("medications/refills", views.RefillView.as_view()),
    path("medications/<int:pk>", views.MedicationDetailView.as_view()),
    path("medications/<int:pk>/doses", views.DoseCreateView.as_view()),
    path("medications/<int:pk>/doses/<int:log_id>", views.DoseUndoView.as_view()),
]
