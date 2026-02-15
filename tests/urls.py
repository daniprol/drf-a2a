"""Test URL configuration."""

from django.urls import include, path

urlpatterns = [
    path("a2a/", include("a2a_drf.urls")),
    path("registry/", include("a2a_drf.registry.urls")),
]
