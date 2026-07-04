from __future__ import annotations

from django.urls import path

from example_app.views import login_view, success_view

urlpatterns = [
    path("", login_view, name="login"),
    path("success/", success_view, name="success"),
]
