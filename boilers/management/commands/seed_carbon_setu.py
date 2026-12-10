"""Seed Companies, Fuels, Boilers (first four companies only, per the user's instruction) and Schemes
from the reference data in boilers/services/constants.py, then generate demo sensor history + advice.

Usage: python manage.py seed_carbon_setu [--days 90] [--reset]
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from boilers.models import Boiler, BoilerFuelMix, Company, Fuel, Scheme
from boilers.services.constants import BOILER_ROWS, FUEL_ROWS, SCHEME_ROWS
from boilers.services.maintenance import refresh_alerts
from boilers.services.simulator import seed_readings


class Command(BaseCommand):
    help = "Seed Carbon Setu reference data (fuels, schemes) and the first 4 companies' boilers, plus demo sensor history."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=90, help="Days of simulated sensor history per boiler.")
        parser.add_argument("--reset", action="store_true", help="Delete existing Carbon Setu data first.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            Boiler.objects.all().delete()
            Company.objects.all().delete()
            Fuel.objects.all().delete()
            Scheme.objects.all().delete()
            self.stdout.write(self.style.WARNING("Cleared existing Carbon Setu data."))

        for code, name, category, form, unit, gcv, pmin, pmax, eff, co2, cclass, ash, candidate in FUEL_ROWS:
            Fuel.objects.update_or_create(code=code, defaults=dict(
                name=name, category=category, form=form, unit=unit, gcv_kcal=gcv, price_min=pmin, price_max=pmax,
                boiler_efficiency_pct=eff, co2_kg_per_gj=co2, carbon_class=cclass, ash_note=ash,
                is_biofuel_candidate=candidate,
            ))
        self.stdout.write(self.style.SUCCESS(f"Fuels: {len(FUEL_ROWS)} seeded."))

        SO2_MAP = {"Very low": 3, "Low": 8, "Moderate": 20}
        for row in BOILER_ROWS:
            company, _ = Company.objects.update_or_create(short_name=row["short"], defaults=dict(
                name=row["company"], anon_label=row["anon"], plant_reference=row["plant_reference"],
                area=row["area"], industry=row["industry"], is_msme=row["short"] not in ("ASHOKL",),
                verification_note="Boiler technology/fuel/capacity are engineering assumptions for this "
                                   "simulator (SYNTHETIC dataset), not publicly verified plant specifications.",
            ))
            boiler, _ = Boiler.objects.update_or_create(tag=row["tag"], defaults=dict(
                company=company, name="Boiler 1", configuration=row["configuration"], firing=row["firing"],
                capacity_tph=row["capacity_tph"], steam_pressure_barg=row["pressure"], steam_temp_c=row["temp"],
                boiler_efficiency_pct=row["eff"], typical_load_factor_pct=row["load"], operating_hours_yr=row["hours"],
                max_cofiring_pct=row["max_cofire"], notes=row["note"], is_active=True,
            ))
            BoilerFuelMix.objects.filter(boiler=boiler).delete()
            primary = Fuel.objects.get(code=row["primary"])
            BoilerFuelMix.objects.create(boiler=boiler, fuel=primary, share_pct=row["primary_share"])
            if row["primary_share"] < 100 and row["secondary"]:
                secondary = Fuel.objects.get(code=row["secondary"])
                BoilerFuelMix.objects.create(boiler=boiler, fuel=secondary, share_pct=100 - row["primary_share"])
        self.stdout.write(self.style.SUCCESS(f"Companies/boilers: {len(BOILER_ROWS)} seeded (first four only)."))

        for sid, name, body, stype, benef, mech, fin, url, relevant, minpct, msme in SCHEME_ROWS:
            Scheme.objects.update_or_create(scheme_id=sid, defaults=dict(
                name=name, issuing_body=body, scheme_type=stype, beneficiary=benef, mechanism=mech,
                financial_nature=fin, official_url=url, relevant_to_fuel_switch=relevant,
                illustrative_min_reduction_pct=minpct, msme_only=msme,
            ))
        self.stdout.write(self.style.SUCCESS(f"Schemes: {len(SCHEME_ROWS)} seeded."))

        for boiler in Boiler.objects.all():
            n = seed_readings(boiler, days=opts["days"])
            created = refresh_alerts(boiler)
            self.stdout.write(f"  {boiler.tag}: {n} readings, {created} advice items")

        self.stdout.write(self.style.SUCCESS("Carbon Setu seed complete."))
