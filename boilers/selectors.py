"""Small read helpers shared by views and the API, kept out of views.py to keep it skimmable."""
from __future__ import annotations

from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Boiler, Fuel, Scheme
from .services import engine as E
from .services.constants import DAYS_PER_MONTH


def get_active_boiler(request) -> Boiler:
    tag = request.session.get("active_boiler_tag")
    qs = Boiler.objects.select_related("company").filter(is_active=True)
    if tag:
        boiler = qs.filter(tag=tag).first()
        if boiler:
            return boiler
    boiler = qs.first()
    if boiler:
        request.session["active_boiler_tag"] = boiler.tag
    return boiler


def get_boiler_or_404(tag: str) -> Boiler:
    return get_object_or_404(Boiler.objects.select_related("company"), tag=tag)


def all_fuel_specs() -> dict:
    return {f.code: f.to_spec() for f in Fuel.objects.all()}


def boiler_baseline(boiler: Boiler):
    """Prefer a measured monthly baseline (from uploaded readings) over the dataset profile assumption."""
    spec = boiler.to_spec()
    since = timezone.now() - timedelta(days=30)
    measured = boiler.readings.filter(source="upload", timestamp__gte=since, steam_flow_tph__isnull=False)
    n = measured.count()
    if n >= 24:
        avg_flow = sum(r.steam_flow_tph for r in measured) / n
        hours_covered = (measured.last().timestamp - measured.first().timestamp).total_seconds() / 3600 or 1
        monthly_steam_t = avg_flow * 24 * 30
        return E.Baseline(monthly_steam_t, monthly_steam_t * spec.heat_per_tonne, boiler.boiler_efficiency_pct, "measured")
    return E.profile_baseline(spec)


def weekly_efficiency_series(boiler: Boiler, weeks: int = 12):
    """Average computed efficiency per week for the last `weeks` weeks, for the overview chart."""
    since = timezone.now() - timedelta(weeks=weeks)
    rows = list(boiler.readings.filter(timestamp__gte=since).order_by("timestamp")
               .values("timestamp", "steam_flow_tph", "fuel_flow", "steam_pressure_bar", "steam_temp_c"))
    fuel = boiler.primary_fuel()
    buckets = [[] for _ in range(weeks)]
    if rows:
        start = rows[0]["timestamp"]
        for r in rows:
            idx = min(weeks - 1, int((r["timestamp"] - start).days // 7))
            if fuel and r["steam_flow_tph"] and r["fuel_flow"] and r["steam_pressure_bar"] and r["steam_temp_c"]:
                heat = E.steam_heat_gj_per_t(r["steam_pressure_bar"], r["steam_temp_c"], boiler.feedwater_temp_c)
                useful = r["steam_flow_tph"] * heat
                fuel_in = r["fuel_flow"] * fuel.gcv_kcal * E.KCAL_TO_GJ
                if fuel_in > 0:
                    buckets[idx].append(min(99, useful / fuel_in * 100))
    return [round(sum(b) / len(b), 1) if b else None for b in buckets]


def scheme_status_list(boiler: Boiler, reduction_pct: float, fuels: dict, spec=None, baseline=None, bio_code=None) -> list:
    out = []
    for sch in Scheme.objects.all():
        needed = None
        if sch.illustrative_min_reduction_pct is not None and reduction_pct < sch.illustrative_min_reduction_pct \
                and spec and baseline and bio_code:
            needed = E.min_pct_for_reduction(spec, baseline, fuels, bio_code, sch.illustrative_min_reduction_pct, limit=100)
        status = E.scheme_status(
            dict(relevant=sch.relevant_to_fuel_switch, msme_only=sch.msme_only, min_pct=sch.illustrative_min_reduction_pct),
            reduction_pct, needed, "small" if boiler.company.is_msme else "large",
        )
        out.append(dict(scheme=sch, needed_pct=needed, **status))
    return out
