from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import api, views

router = DefaultRouter()
router.register("boilers", api.BoilerViewSet, basename="api-boiler")
router.register("fuels", api.FuelViewSet, basename="api-fuel")
router.register("schemes", api.SchemeViewSet, basename="api-scheme")
router.register("readings", api.ReadingViewSet, basename="api-reading")
router.register("alerts", api.AlertViewSet, basename="api-alert")

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("boiler/<slug:tag>/select/", views.select_boiler, name="select_boiler"),

    path("upload/", views.upload_view, name="upload"),

    path("simulator/", views.simulator_view, name="simulator"),
    path("simulator/<slug:tag>/save/", views.save_scenario, name="save_scenario"),

    path("maintenance/", views.maintenance_view, name="maintenance"),
    path("maintenance/preferences/", views.alert_preferences_save, name="alert_preferences_save"),

    path("schemes/", views.schemes_view, name="schemes"),

    path("reports/", views.report_list, name="report_list"),
    path("reports/<int:pk>/download/", views.report_download, name="report_download"),

    path("api/simulate/<slug:tag>/", views.api_simulate, name="api_simulate"),
    path("api/", include(router.urls)),
]
