
from django.urls import path

from .views import (
    AdminUserListCreateView,
    AdminUserDetailView,
    AdminPasswordResetView,
)


urlpatterns = [
    path(
        "users/",
        AdminUserListCreateView.as_view(),
        name="admin-user-list-create",
    ),

    path(
        "users/<int:pk>/",
        AdminUserDetailView.as_view(),
        name="admin-user-detail",
    ),

    path(
        "users/<int:pk>/password/",
        AdminPasswordResetView.as_view(),
        name="admin-user-password-reset",
    ),
]
