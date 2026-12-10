"""Predictive maintenance: scikit-learn IsolationForest anomaly detection + simple trend rules over the last
window of readings, turned into plain-language MaintenanceAlert rows (Advice section of the brief).
Nothing here ever writes to the boiler itself: these are recommendations a human approves (models.MaintenanceAlert).
"""
from __future__ import annotations

from datetime import timedelta

import numpy as np
from django.utils import timezone
from sklearn.ensemble import IsolationForest

from ..models import Boiler, BoilerReading, MaintenanceAlert
from .constants import READING_FIELDS

_FEATURES = ["steam_pressure_bar", "flue_temp_c", "o2_pct", "vibration_mms", "conductivity_uscm", "auxiliary_kw"]


def _frame(boiler: Boiler, days: int = 90):
    qs = boiler.readings.filter(timestamp__gte=timezone.now() - timedelta(days=days)).order_by("timestamp")
    rows = list(qs.values("timestamp", *READING_FIELDS))
    return rows


def detect_anomalies(boiler: Boiler, days: int = 90, contamination: float = 0.03):
    """Return the anomalous rows (by IsolationForest) as a list of dicts, newest first."""
    rows = _frame(boiler, days)
    if len(rows) < 40:
        return []
    X = np.array([[r[f] if r[f] is not None else 0.0 for f in _FEATURES] for r in rows])
    mask = ~np.isnan(X).any(axis=1)
    X, rows = X[mask], [r for r, keep in zip(rows, mask) if keep]
    if len(rows) < 40:
        return []
    model = IsolationForest(contamination=contamination, random_state=42, n_estimators=200)
    labels = model.fit_predict(X)
    flagged = [r for r, lab in zip(rows, labels) if lab == -1]
    flagged.sort(key=lambda r: r["timestamp"], reverse=True)
    return flagged


def _trend_alerts(boiler: Boiler, days: int = 30):
    rows = _frame(boiler, days)
    if len(rows) < 10:
        return []
    ts = [r["timestamp"] for r in rows]
    alerts = []

    def slope(field):
        y = np.array([r[field] for r in rows if r[field] is not None], dtype=float)
        if len(y) < 10:
            return 0.0
        x = np.arange(len(y))
        return float(np.polyfit(x, y, 1)[0])  # units per reading

    flue_slope = slope("flue_temp_c")
    if flue_slope > 0.05:
        rise = flue_slope * len(rows)
        alerts.append(dict(
            title="Clean heat surfaces", category="maintenance", severity="warning",
            detail=(f"Stack/flue temperature has risen about {rise:.0f} C over the last {days} days "
                    "(a fouling signature). Suggested: clean heat-transfer surfaces on the next low-load window."),
            suggested_date=timezone.now().date() + timedelta(days=(6 - timezone.now().weekday()) % 7 or 7),
        ))

    vib_slope = slope("vibration_mms")
    last_vib = next((r["vibration_mms"] for r in reversed(rows) if r["vibration_mms"] is not None), None)
    if vib_slope > 0.01 or (last_vib and last_vib > 4.5):
        alerts.append(dict(
            title="Inspect feed pump / fan", category="maintenance", severity="warning",
            detail=f"Vibration is trending up (now ~{last_vib:.1f} mm/s). Inspect the feed pump and fan within 10 days.",
            suggested_date=timezone.now().date() + timedelta(days=10),
        ))

    o2_vals = [r["o2_pct"] for r in rows[-10:] if r["o2_pct"] is not None]
    flue_vals = [r["flue_temp_c"] for r in rows[-10:] if r["flue_temp_c"] is not None]
    if o2_vals and flue_vals and (np.mean(o2_vals) - np.mean([r["o2_pct"] for r in rows[:10] if r["o2_pct"] is not None] or o2_vals)) > 1.5:
        alerts.append(dict(
            title="Check fuel moisture", category="quality", severity="info",
            detail="Flue O2 has crept up and efficiency has dipped, consistent with a wetter fuel delivery. "
                   "Check moisture before the next delivery is accepted.",
            suggested_date=None,
        ))

    cond_vals = [r["conductivity_uscm"] for r in rows[-5:] if r["conductivity_uscm"] is not None]
    if cond_vals and np.mean(cond_vals) > 250:
        alerts.append(dict(
            title="Schedule blowdown / water treatment check", category="maintenance", severity="warning",
            detail=f"Boiler water conductivity is elevated (~{np.mean(cond_vals):.0f} uS/cm). Schedule a blowdown "
                   "and review water treatment dosing.",
            suggested_date=timezone.now().date() + timedelta(days=3),
        ))

    trips = [r for r in rows if False]  # placeholder for future trip-count logic
    return alerts


def refresh_alerts(boiler: Boiler) -> int:
    """Recompute trend-based advice + anomaly flags for `boiler` and create new (non-duplicate) alerts."""
    created = 0
    existing_titles = set(boiler.alerts.filter(is_dismissed=False).values_list("title", flat=True))
    for a in _trend_alerts(boiler):
        if a["title"] in existing_titles:
            continue
        MaintenanceAlert.objects.create(boiler=boiler, **a)
        created += 1

    anomalies = detect_anomalies(boiler)
    if anomalies and "Investigate recent sensor anomaly" not in existing_titles:
        top = anomalies[0]
        MaintenanceAlert.objects.create(
            boiler=boiler, title="Investigate recent sensor anomaly", category="safety", severity="critical",
            detail=(f"An anomaly-detection model flagged the reading at {top['timestamp']:%Y-%m-%d %H:%M} as "
                    f"unusual across pressure, flue temperature, O2, vibration, conductivity and auxiliary power "
                    f"taken together ({len(anomalies)} unusual readings in the recent window). Review the trend "
                    "around that time."),
        )
        created += 1
    return created


def boiler_health_score(boiler: Boiler) -> int:
    """0-100 health score: starts at 100, penalized by open alerts and anomaly rate. Illustrative, not a
    certified health index."""
    score = 100
    for a in boiler.alerts.filter(is_dismissed=False, is_approved=False):
        score -= {"critical": 20, "warning": 8, "info": 3}.get(a.severity, 5)
    anomalies = detect_anomalies(boiler, days=30)
    total = boiler.readings.filter(timestamp__gte=timezone.now() - timedelta(days=30)).count()
    if total:
        score -= min(20, (len(anomalies) / total) * 300)
    return int(max(0, min(100, round(score))))
