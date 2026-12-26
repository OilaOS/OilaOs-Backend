from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

api_v1 = [
    path("", include("accounts.urls")),
    path("", include("families.urls")),
    path("", include("medications.urls")),
    path("finance/", include("finance.urls")),
    path("", include("notifications.urls")),
    path("", include("catalog.urls")),
    path("", include("pharmacies.urls")),
    path("", include("reservations.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1)),
]

if settings.API_DOCS:
    urlpatterns += [
        # authentication_classes=[]: a stale token in the browser must not hide the page.
        path("api/schema/", SpectacularAPIView.as_view(authentication_classes=[]), name="schema"),
        path(
            "api/docs/",
            SpectacularSwaggerView.as_view(url_name="schema", authentication_classes=[]),
        ),
    ]
