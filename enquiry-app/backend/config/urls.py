from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import include, path, re_path


def spa_index(request):
    """Serve the Angular app for any non-API route (deep links like /login)."""
    index = settings.FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(open(index, "rb"), content_type="text/html")
    return HttpResponse("Frontend not built. Run `npm run build` in enquiry-app/frontend.", content_type="text/plain", status=503)


def dev_pointer(request):
    return HttpResponse('<p style="font-family:sans-serif">This is the enquiry API. '
                        'Open the app at <a href="http://localhost:4201">http://localhost:4201</a>.</p>')


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("enquiries.urls")),
    re_path(r"^(?!api/|admin/|static/).*$", spa_index if settings.SERVE_FRONTEND else dev_pointer),
]
