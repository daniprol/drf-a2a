"""Test URL configuration."""

from django.urls import path, include

urlpatterns = [path("a2a/", include("a2a_drf.urls"))]
