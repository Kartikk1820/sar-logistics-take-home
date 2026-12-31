from django.urls import path

from . import views

urlpatterns = [
    path("meta/", views.meta),
    path("dashboard/", views.dashboard),
    path("exceptions/", views.exceptions),
    path("exceptions/<slug:key>.csv", views.exceptions_csv),
    path("data-quality/", views.data_quality),
    path("data-quality/send-back.csv", views.send_back_csv),
    path("jobs/<str:job_no>/", views.job_detail),
]
