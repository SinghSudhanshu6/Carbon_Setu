"""Alert delivery: WhatsApp / SMS via Twilio if configured, else a console/log dry-run so the demo always
works without credentials (brief: 'Alerts: maintenance and efficiency warnings by phone')."""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger("carbon_setu.alerts")


def _twilio_client():
    if not (settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN):
        return None
    try:
        from twilio.rest import Client
    except ImportError:
        logger.warning("twilio package not installed; falling back to dry-run alerts.")
        return None
    return Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)


def send_alert(alert, prefs) -> list[str]:
    """Send `alert` (MaintenanceAlert) to a user according to `prefs` (AlertPreference). Returns channels used."""
    sent = []
    message = f"[Carbon Setu] {alert.boiler.tag}: {alert.title} - {alert.detail}"
    client = _twilio_client()

    if prefs.whatsapp_on and prefs.phone_number:
        if client and settings.TWILIO_WHATSAPP_FROM:
            client.messages.create(from_=settings.TWILIO_WHATSAPP_FROM, to=f"whatsapp:{prefs.phone_number}", body=message)
        else:
            logger.info("[DRY RUN WhatsApp -> %s] %s", prefs.phone_number, message)
        sent.append("whatsapp")

    if prefs.sms_on and prefs.phone_number:
        if client and settings.TWILIO_SMS_FROM:
            client.messages.create(from_=settings.TWILIO_SMS_FROM, to=prefs.phone_number, body=message)
        else:
            logger.info("[DRY RUN SMS -> %s] %s", prefs.phone_number, message)
        sent.append("sms")

    if prefs.email_on:
        try:
            send_mail(f"Carbon Setu alert: {alert.boiler.tag}", message, settings.DEFAULT_FROM_EMAIL,
                      [prefs.user.email] if prefs.user.email else [], fail_silently=True)
        except Exception:  # pragma: no cover
            logger.exception("Email alert failed")
        sent.append("email")

    return sent
