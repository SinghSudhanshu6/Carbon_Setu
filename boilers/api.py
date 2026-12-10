"""Read-only DRF API (Boiler/Fuel/Scheme reference data + recent readings/alerts). The what-if simulator
uses views.api_simulate instead, since it needs a plain GET-with-query-params endpoint a <script> can hit
without extra plumbing."""
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Boiler, BoilerReading, Fuel, MaintenanceAlert, Scheme
from .serializers import (BoilerReadingSerializer, BoilerSerializer, FuelSerializer, MaintenanceAlertSerializer,
                          SchemeSerializer)


class BoilerViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Boiler.objects.filter(is_active=True).select_related("company")
    serializer_class = BoilerSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "tag"


class FuelViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Fuel.objects.all()
    serializer_class = FuelSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "code"


class SchemeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Scheme.objects.all()
    serializer_class = SchemeSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "scheme_id"


class ReadingViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = BoilerReadingSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = BoilerReading.objects.all().order_by("-timestamp")
        tag = self.request.query_params.get("boiler")
        if tag:
            qs = qs.filter(boiler__tag=tag)
        return qs[:500]


class AlertViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MaintenanceAlertSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = MaintenanceAlert.objects.filter(is_dismissed=False).order_by("-created_at")
        tag = self.request.query_params.get("boiler")
        if tag:
            qs = qs.filter(boiler__tag=tag)
        return qs
