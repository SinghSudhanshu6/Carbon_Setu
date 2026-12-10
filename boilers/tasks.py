"""Celery tasks. With CELERY_TASK_ALWAYS_EAGER=True (the default in .env.example) these run inline, so the
whole demo works without a running worker or Redis."""
from celery import shared_task


@shared_task
def refresh_maintenance_alerts_task(boiler_id: int) -> int:
    from .models import Boiler
    from .services.maintenance import refresh_alerts
    boiler = Boiler.objects.get(pk=boiler_id)
    return refresh_alerts(boiler)


@shared_task
def send_pending_alerts_task():
    from django.contrib.auth import get_user_model
    from .models import AlertPreference, MaintenanceAlert
    from .services.alerts import send_alert
    User = get_user_model()
    sent_total = 0
    pending = MaintenanceAlert.objects.filter(is_dismissed=False, sent_channels=[])
    for alert in pending:
        for prefs in AlertPreference.objects.select_related("user"):
            channels = send_alert(alert, prefs)
            if channels:
                alert.sent_channels = list(set(alert.sent_channels) | set(channels))
                alert.save(update_fields=["sent_channels"])
                sent_total += 1
    return sent_total


@shared_task
def generate_carbon_report_task(report_id: int):
    from .models import CarbonReport
    from .services.reports import render_carbon_report_pdf
    report = CarbonReport.objects.get(pk=report_id)
    render_carbon_report_pdf(report)
    return report.pk
