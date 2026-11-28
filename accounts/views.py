
from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET

from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import IsAdmin
from .serializers import (
    AdminPasswordResetSerializer,
    AdminUserCreateSerializer,
    AdminUserSerializer,
    AdminUserUpdateSerializer,
    AuthenticatedUserSerializer,
    LoginSerializer,
)


User = get_user_model()


# -----------------------------------------
# AUTHENTICATION
# -----------------------------------------


@ensure_csrf_cookie
@require_GET
def csrf_token_view(request):

    return JsonResponse({
        "csrfToken": get_token(request),
    })


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):

    authentication_classes = []

    permission_classes = [AllowAny]

    def post(self, request):

        serializer = LoginSerializer(data=request.data)

        serializer.is_valid(raise_exception=True)

        username = serializer.validated_data["username"]
        password = serializer.validated_data["password"]

        user = authenticate(
            request,
            username=username,
            password=password,
        )

        if user is None:

            return Response(
                {
                    "detail": "Invalid username or password.",
                    "code": "INVALID_CREDENTIALS",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        django_login(request, user)

        return Response(
            {
                "message": "Login successful.",
                "user": AuthenticatedUserSerializer(user).data,
                "csrfToken": get_token(request),
            },
            status=status.HTTP_200_OK,
        )


class CurrentUserView(APIView):

    authentication_classes = [SessionAuthentication]

    permission_classes = [IsAuthenticated]

    def get(self, request):

        serializer = AuthenticatedUserSerializer(request.user)

        return Response(serializer.data)


class LogoutView(APIView):

    authentication_classes = [SessionAuthentication]

    permission_classes = [IsAuthenticated]

    def post(self, request):

        django_logout(request)

        return Response(
            {
                "detail": "Logout successful.",
            },
            status=status.HTTP_200_OK,
        )


# -----------------------------------------
# ADMIN USER MANAGEMENT
# -----------------------------------------


class AdminUserListCreateView(APIView):

    permission_classes = [IsAdmin]

    def get(self, request):

        users = User.objects.all().order_by("id")

        serializer = AdminUserSerializer(
            users,
            many=True,
        )

        return Response(serializer.data)

    def post(self, request):

        serializer = AdminUserCreateSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        response_serializer = AdminUserSerializer(user)

        return Response(
            {
                "message": "User created successfully.",
                "user": response_serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )


def ensure_another_active_admin_remains(target_user):
    """
    Prevent removal of the last active application administrator.

    Must be called inside transaction.atomic().
    """

    if (
        not target_user.is_active
        or target_user.role != User.Role.ADMIN
    ):
        return

    active_admin_ids = list(
        User.objects.select_for_update()
        .filter(
            role=User.Role.ADMIN,
            is_active=True,
        )
        .values_list("id", flat=True)
    )

    if (
        target_user.pk in active_admin_ids
        and len(active_admin_ids) <= 1
    ):
        raise ValidationError({
            "code": "LAST_ACTIVE_ADMIN",
            "detail": "The last active administrator cannot be demoted or deactivated.",
        })


class AdminUserDetailView(APIView):

    permission_classes = [IsAdmin]

    def patch(self, request, pk):

        with transaction.atomic():

            target_user = get_object_or_404(
                User.objects.select_for_update(),
                pk=pk,
            )

            if (
                target_user.pk == request.user.pk
                and "role" in request.data
            ):
                raise ValidationError({
                    "code": "SELF_ROLE_CHANGE_NOT_ALLOWED",
                    "detail": "Administrators cannot change their own role.",
                })

            serializer = AdminUserUpdateSerializer(
                target_user,
                data=request.data,
                partial=True,
            )

            serializer.is_valid(raise_exception=True)

            new_role = serializer.validated_data.get("role")

            if (
                new_role is not None
                and new_role != target_user.role
                and target_user.role == User.Role.ADMIN
            ):
                ensure_another_active_admin_remains(
                    target_user
                )

            target_user = serializer.save()

            response_serializer = AdminUserSerializer(
                target_user
            )

        return Response({
            "message": "User updated successfully.",
            "user": response_serializer.data,
        })

    def delete(self, request, pk):

        with transaction.atomic():

            target_user = get_object_or_404(
                User.objects.select_for_update(),
                pk=pk,
            )

            if target_user.pk == request.user.pk:

                raise ValidationError({
                    "code": "SELF_DEACTIVATION_NOT_ALLOWED",
                    "detail": "Administrators cannot deactivate their own accounts.",
                })

            ensure_another_active_admin_remains(
                target_user
            )

            if target_user.is_active:

                target_user.is_active = False

                target_user.save(
                    update_fields=["is_active"]
                )

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )


class AdminPasswordResetView(APIView):

    permission_classes = [IsAdmin]

    def post(self, request, pk):

        target_user = get_object_or_404(
            User,
            pk=pk,
        )

        serializer = AdminPasswordResetSerializer(
            data=request.data,
            context={
                "user": target_user,
            },
        )

        serializer.is_valid(raise_exception=True)

        target_user.set_password(
            serializer.validated_data["password"]
        )

        target_user.save(
            update_fields=["password"]
        )

        # Preserve the administrator's current session
        # if they reset their own password.
        if target_user.pk == request.user.pk:

            update_session_auth_hash(
                request,
                target_user,
            )

        return Response(
            {
                "message": "Password reset successfully.",
            },
            status=status.HTTP_200_OK,
        )
