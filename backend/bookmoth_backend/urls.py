"""URL configuration for bookmoth_backend."""

from django.contrib import admin
from django.urls import include, path
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response


@api_view(["GET"])
@throttle_classes([])
def health_check(request):
    """Lightweight healthcheck endpoint for local verification and Render probes."""
    return Response(
        {
            "status": "ok",
            "service": "bookmoth-api",
            "tagline": "Find any free book. Legally.",
        }
    )


@api_view(["GET"])
@throttle_classes([])
def api_root(request):
    """Friendly root landing response so visiting `/` directly confirms the API is live."""
    return Response(
        {
            "status": "ok",
            "service": "bookmoth-api",
            "tagline": "Find any free book. Legally.",
            "endpoints": {
                "health": "/api/health/",
                "featured": "/api/featured/",
                "search": "/api/search/?q=calculus",
                "suggest": "/api/suggest/?q=pride",
            },
        }
    )


urlpatterns = [
    path("", api_root, name="api-root"),
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/", include("catalog.urls")),
    path("api/", include("downloads.urls")),
    path("api/accounts/", include("accounts.urls")),
    path("api/library/", include("library.urls")),
]
