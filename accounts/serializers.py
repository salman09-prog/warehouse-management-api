
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from rest_framework import serializers

from django.core.exceptions import ValidationError as DjangoValidationError


User = get_user_model()


MANAGED_ROLE_CHOICES = [
    (User.Role.AUDITOR, "Auditor"),
    (User.Role.TECHNICIAN, "Technician"),
]

def validate_django_password(password, user=None):
    try:
        validate_password(
            password,
            user=user,
        )
    except DjangoValidationError as exc:
        raise serializers.ValidationError(
            exc.messages
        ) from exc


    

class LoginSerializer(serializers.Serializer):

    username = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
    )

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )


class AuthenticatedUserSerializer(serializers.ModelSerializer):

    class Meta:
        model = User

        fields = [
            "id",
            "username",
            "role",
        ]

        read_only_fields = fields


class AdminUserSerializer(serializers.ModelSerializer):
    """
    Safe user representation for administrator responses.
    """

    class Meta:
        model = User

        fields = [
            "id",
            "username",
            "email",
            "role",
            "is_active",
            "date_joined",
        ]

        read_only_fields = fields


class AdminUserCreateSerializer(serializers.ModelSerializer):

    username = serializers.CharField(
        max_length=150,
        trim_whitespace=True,
    )

    role = serializers.ChoiceField(
        choices=MANAGED_ROLE_CHOICES,
    )

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        max_length=128,
        trim_whitespace=False,
    )

    class Meta:
        model = User

        fields = [
            "username",
            "email",
            "role",
            "password",
        ]

    def validate_username(self, value):

        username = value.strip().lower()

        if User.objects.filter(
            username__iexact=username
        ).exists():

            raise serializers.ValidationError(
                "A user with this username already exists."
            )

        return username


    def validate_password(self, value):
        target_user = self.context.get("user")

        validate_django_password(
        value,
        user=target_user,
    )
        return value

    def create(self, validated_data):

        password = validated_data.pop("password")

        return User.objects.create_user(
            password=password,
            is_active=True,
            is_demo=False,
            is_staff=False,
            is_superuser=False,
            **validated_data,
        )


class AdminUserUpdateSerializer(serializers.ModelSerializer):

    role = serializers.ChoiceField(
        choices=MANAGED_ROLE_CHOICES,
        required=False,
    )

    email = serializers.EmailField(
        required=False,
        allow_blank=True,
    )

    class Meta:
        model = User

        fields = [
            "email",
            "role",
        ]

    def validate(self, attrs):

        if not attrs:
            raise serializers.ValidationError(
                "At least one field must be provided."
            )

        return attrs


class AdminPasswordResetSerializer(serializers.Serializer):

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        max_length=128,
        trim_whitespace=False,
    )

    def validate_password(self, value):

        target_user = self.context.get("user")

        validate_password(
            value,
            user=target_user,
        )

        return value
