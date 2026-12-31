from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter(trailing_slash=True)
router.register("enquiries", views.EnquiryViewSet, basename="enquiry")

urlpatterns = [
    path("enquiries/meta/", views.enquiry_meta),
    path("", include(router.urls)),
]
