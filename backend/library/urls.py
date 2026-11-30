from django.urls import path

from library import views

urlpatterns = [
    path("status/", views.library_status, name="library-status"),
]
