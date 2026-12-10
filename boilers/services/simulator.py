"""Generates synthetic 1-second-style sensor readings, following the synthetic dataset's appendix:
operating states (startup -> warm-up -> normal -> load change -> shutdown -> trip/alarm), each sensor
responding at its own rate, plus one scripted "storyline" per boiler (fouling, vibration rise, wet fuel,
a trip) so the demo has something to notice. All output is tagged data_status='synthetic'.
"""
from __future__ import annotations

import math
import random
from datetime import timedelta

from django.utils import timezone

from ..models import Boiler, BoilerReading
from .constants import DEMO_SCENARIOS


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def generate_series(boiler: Boiler, days: int = 90, points_per_day: int = 24, seed: int | None = None):
    """Hourly readings for `days` days ending now. Returns a list of BoilerReading (unsaved)."""
    rng = random.Random(seed if seed is not None else hash(boiler.tag) & 0xFFFFFFFF)
    fuel = boiler.primary_fuel()
    scn = DEMO_SCENARIOS.get(boiler.tag, {})
    now = timezone.now()
    start = now - timedelta(days=days)
    total = days * points_per_day
    out = []
    for i in range(total):
        ts = start + timedelta(hours=i * 24 / points_per_day)
        day = i / points_per_day
        hour = ts.hour
        # diurnal-ish load wobble around the profile's typical load factor
        load = boiler.typical_load_factor_pct / 100 * (1 + 0.10 * math.sin(hour / 24 * 2 * math.pi) + rng.uniform(-0.03, 0.03))
        load = _clamp(load, 0.15, 1.0)
        state = "normal"

        steam_flow = boiler.capacity_tph * load
        p = boiler.steam_pressure_barg * (1 + rng.uniform(-0.015, 0.015))
        t = boiler.steam_temp_c + rng.uniform(-2, 2)
        drum = _clamp(52 + rng.uniform(-6, 6), 20, 85)
        feedwater = steam_flow * (1 + rng.uniform(-0.02, 0.02))
        o2 = _clamp(4.5 + (1 - load) * 3 + rng.uniform(-0.4, 0.4), 2.0, 12.0)
        flue = 150 + load * 60 + rng.uniform(-4, 4)
        vib = 2.5 + rng.uniform(-0.4, 0.4)
        aux = 15 + load * 40 + rng.uniform(-2, 2)
        cond = 120 + rng.uniform(-15, 15)
        co = max(5, 60 + rng.uniform(-15, 20))
        nox = max(20, 100 * (1 + (o2 - 5) * 0.05) + rng.uniform(-10, 10))
        so2 = max(0, 6 + rng.uniform(-3, 3))
        fuel_flow = None
        if fuel:
            gcv = fuel.gcv_kcal
            eff = boiler.boiler_efficiency_pct / 100
            from .engine import KCAL_TO_GJ, steam_heat_gj_per_t
            heat_per_t = steam_heat_gj_per_t(p, t, boiler.feedwater_temp_c)
            fuel_flow = steam_flow * heat_per_t / (gcv * KCAL_TO_GJ * eff)

        # --- scripted storylines (still clearly synthetic) ---
        if "drift_start" in scn and day >= scn["drift_start"]:
            flue += (day - scn["drift_start"]) * scn["drift_rate"]
        if "vib_start" in scn and day >= scn["vib_start"]:
            vib += (day - scn["vib_start"]) * 0.02 * scn["vib_bump"]
        if "wet_start" in scn and scn["wet_start"] <= day <= scn["wet_end"]:
            o2 += 2.5
            flue -= 8
            if fuel_flow:
                fuel_flow *= 1.18
            state = "load_decrease"
        if "trip_day" in scn and abs(day - scn["trip_day"]) < (1 / points_per_day):
            state, drum, steam_flow, p = "trip_alarm", 15, steam_flow * 0.1, p * 0.7

        if i < points_per_day * 0.02:
            state = "startup" if i < points_per_day * 0.01 else "warm_up"

        out.append(BoilerReading(
            boiler=boiler, timestamp=ts, steam_pressure_bar=round(p, 2), steam_temp_c=round(t, 1),
            steam_flow_tph=round(steam_flow, 2), drum_level_pct=round(drum, 1),
            feedwater_flow_tph=round(feedwater, 2), fuel_flow=round(fuel_flow, 1) if fuel_flow else None,
            furnace_draft=round(rng.uniform(-15, -5), 1), flue_temp_c=round(flue, 1), o2_pct=round(o2, 2),
            co_mgnm3=round(co, 1), nox_mgnm3=round(nox, 1), so2_mgnm3=round(so2, 1),
            conductivity_uscm=round(cond, 1), vibration_mms=round(vib, 2), auxiliary_kw=round(aux, 1),
            operating_state=state, source="simulator", data_status="synthetic",
        ))
    return out


def seed_readings(boiler: Boiler, days: int = 90, points_per_day: int = 24, seed: int | None = None) -> int:
    BoilerReading.objects.filter(boiler=boiler, source="simulator").delete()
    rows = generate_series(boiler, days, points_per_day, seed)
    BoilerReading.objects.bulk_create(rows, batch_size=500)
    return len(rows)
