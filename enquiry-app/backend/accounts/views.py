from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView


def user_payload(user) -> dict:
    profile = getattr(user, "profile", None)
    return {
        "authenticated": True, "username": user.username,
        "name": user.get_full_name() or user.username,
        "branch": profile.branch if profile else "",
        "is_staff": user.is_staff,  # staff (the sales head) can see every salesperson's enquiries
    }


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class MeView(APIView):
    """Who am I? Also plants the CSRF cookie the app needs before it can log in."""

    permission_classes = [AllowAny]  # default session authentication stays on, so a logged-in user is recognised

    def get(self, request):
        if request.user.is_authenticated:
            return Response(user_payload(request.user))
        return Response({"authenticated": False})


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = authenticate(request, username=s.validated_data["username"], password=s.validated_data["password"])
        # One message for "no such user" and "wrong password": don't reveal which usernames exist.
        if user is None or not user.is_active:
            return Response({"detail": "Wrong username or password."}, status=400)
        login(request, user)
        get_token(request)
        return Response(user_payload(user))


@method_decorator(csrf_protect, name="dispatch")
class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        logout(request)
        return Response({"authenticated": False})
