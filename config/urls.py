
from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse


urlpatterns = [

    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "api/auth/",
        include("accounts.urls"),
    ),

    path(
        "api/warehouse/",
        include("warehouse.urls"),
    ),
    path(
    "api/admin/",
    include("accounts.admin_urls"),
    ),

    path(
    "health/",
    lambda request: HttpResponse("OK", status=200),
    name="health-check",
    ),

]
