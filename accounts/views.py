from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from core.errors import APIError

from . import otp
from .serializers import (
    OTPRequestSerializer,
    OTPVerifySerializer,
    RefreshSerializer,
    TokenPairSerializer,
    UserSerializer,
)


class PublicAPIView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"


class OTPRequestView(PublicAPIView):
    @extend_schema(request=OTPRequestSerializer, responses={204: None})
    def post(self, request):
        data = OTPRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        otp.request_code(data.validated_data["phone"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class OTPVerifyView(PublicAPIView):
    @extend_schema(request=OTPVerifySerializer, responses=TokenPairSerializer)
    def post(self, request):
        data = OTPVerifySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user, is_new = otp.verify_code(**data.validated_data)
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "is_new_user": is_new,
                "user": UserSerializer(user).data,
            }
        )


class LogoutView(APIView):
    @extend_schema(request=RefreshSerializer, responses={204: None})
    def post(self, request):
        data = RefreshSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            token = RefreshToken(data.validated_data["refresh"])
            if str(token["user_id"]) != str(request.user.pk):
                raise TokenError("foreign token")
            token.blacklist()
        except TokenError as exc:
            raise APIError("token_not_valid", "Token yaroqsiz.") from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user
