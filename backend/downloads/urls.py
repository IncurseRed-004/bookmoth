from django.urls import path

from downloads import views

urlpatterns = [
    path("download/<path:item_id>/", views.download_item, name="download-item"),
]
