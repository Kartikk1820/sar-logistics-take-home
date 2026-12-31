from django.conf import settings
from django.contrib import admin
from django.http import FileResponse, HttpResponse
from django.urls import include, path, re_path


def spa_index(request):
    """Serve the Angular app for any non-API route (deep links like /data-quality)."""
    index = settings.FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(open(index, "rb"), content_type="text/html")
    return HttpResponse("Frontend not built. Run `npm run build` in frontend/, or use the Angular dev server on :4200.",
                        content_type="text/plain", status=503)


def dev_pointer(request):
    """In development the app is served by the Angular dev server, not here."""
    return HttpResponse(
        '<p style="font-family:sans-serif">This is the API server. '
        'Open the app at <a href="http://localhost:4200">http://localhost:4200</a>.</p>',
        content_type="text/html")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("shipments.urls")),
    re_path(r"^(?!api/|admin/|static/).*$", spa_index if settings.SERVE_FRONTEND else dev_pointer),
]
