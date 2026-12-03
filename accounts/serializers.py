from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


User = get_user_model()
INVALID_CREDENTIALS_MESSAGE = "Email or password is incorrect."


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    email = serializers.EmailField()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields.pop(self.username_field)

    def validate(self, attrs):
        matches = list(
            User._default_manager.filter(email__iexact=attrs["email"])[:2]
        )
        if len(matches) != 1:
            raise AuthenticationFailed(
                INVALID_CREDENTIALS_MESSAGE,
                code="no_active_account",
            )

        try:
            return super().validate({
                self.username_field: matches[0].get_username(),
                "password": attrs["password"],
            })
        except AuthenticationFailed as exc:
            raise AuthenticationFailed(
                INVALID_CREDENTIALS_MESSAGE,
                code="no_active_account",
            ) from exc


class MeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    email = serializers.EmailField()
    role = serializers.CharField(read_only=True)  # Include role in response but read-only

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        min_length=8,
        max_length=128,
        trim_whitespace=False,
    )
    email = serializers.EmailField(
        required=True,
        allow_blank=False,
        max_length=254,
    )

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "password",
        ]
        extra_kwargs = {
            "username": {
                "required": True,
                "allow_blank": False,
                "max_length": 150,
            },
        }

    def validate_password(self, value):
        username = self.initial_data.get("username", "")
        email = self.initial_data.get("email", "")
        user = User(
            username=username if isinstance(username, str) else "",
            email=email if isinstance(email, str) else "",
        )
        try:
            validate_password(value, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                exc.messages
            ) from exc
        return value

    def validate_email(self, value):
        if User._default_manager.filter(email__iexact=value).exists():
            raise serializers.ValidationError(
                "An account with this email already exists. Please sign in instead."
            )
        return value

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
            # role is NOT set here - defaults to CUSTOMER via User model
        )
