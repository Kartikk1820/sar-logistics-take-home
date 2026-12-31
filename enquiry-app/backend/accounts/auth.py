from rest_framework.authentication import SessionAuthentication


class SessionAuthentication401(SessionAuthentication):
    """Session login, but answer 401 (not 403) to anonymous requests so the app can send people to the login page."""

    def authenticate_header(self, request):
        return "Session"
