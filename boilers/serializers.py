from rest_framework import serializers

from .models import Boiler, BoilerReading, Fuel, MaintenanceAlert, Scheme


class FuelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fuel
        fields = ["code", "name", "category", "form", "unit", "gcv_kcal", "price_min", "price_max",
                 "boiler_efficiency_pct", "co2_kg_per_gj", "carbon_class", "ash_note", "is_biofuel_candidate"]


class BoilerSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.display_name", read_only=True)

    class Meta:
        model = Boiler
        fields = ["tag", "name", "company_name", "configuration", "firing", "capacity_tph", "steam_pressure_barg",
                 "steam_temp_c", "boiler_efficiency_pct", "typical_load_factor_pct", "operating_hours_yr",
                 "max_cofiring_pct"]


class BoilerReadingSerializer(serializers.ModelSerializer):
    class Meta:
        model = BoilerReading
        exclude = ["id"]


class MaintenanceAlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceAlert
        fields = ["id", "title", "detail", "category", "severity", "suggested_date", "is_approved", "is_dismissed",
                 "created_at"]


class SchemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Scheme
        fields = ["scheme_id", "name", "issuing_body", "scheme_type", "beneficiary", "mechanism",
                 "financial_nature", "official_url", "relevant_to_fuel_switch", "illustrative_min_reduction_pct",
                 "msme_only"]
