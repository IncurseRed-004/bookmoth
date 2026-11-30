from django.urls import path

from accounts import views

urlpatterns = [
    path("status/", views.accounts_status, name="accounts-status"),
]
