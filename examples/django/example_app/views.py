from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from humangate_django import captcha_required


def login_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        return protected_login(request)
    return render(
        request,
        "example_app/login.html",
        {
            "api_base_url": settings.HUMANGATE_API_BASE_URL,
            "site_key": settings.HUMANGATE_SITE_KEY,
            "domain": settings.HUMANGATE_DOMAIN,
        },
    )


@captcha_required(action="login")
def protected_login(request: HttpRequest) -> HttpResponse:
    return redirect("success")


def success_view(request: HttpRequest) -> HttpResponse:
    return HttpResponse("Login accepted.")
