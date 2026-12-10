from django.contrib import admin

from . import models as m


@admin.register(m.Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "short_name", "industry", "area", "is_msme")
    search_fields = ("name", "short_name")


@admin.register(m.Fuel)
class FuelAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "category", "form", "carbon_class", "gcv_kcal", "price_min", "price_max")
    list_filter = ("category", "form", "carbon_class")


class BoilerFuelMixInline(admin.TabularInline):
    model = m.BoilerFuelMix
    extra = 1


@admin.register(m.Boiler)
class BoilerAdmin(admin.ModelAdmin):
    list_display = ("tag", "company", "name", "capacity_tph", "firing", "is_active")
    list_filter = ("firing", "is_active", "company")
    inlines = [BoilerFuelMixInline]


@admin.register(m.BoilerReading)
class BoilerReadingAdmin(admin.ModelAdmin):
    list_display = ("boiler", "timestamp", "steam_flow_tph", "flue_temp_c", "operating_state", "source")
    list_filter = ("boiler", "source", "operating_state")
    date_hierarchy = "timestamp"


@admin.register(m.UploadBatch)
class UploadBatchAdmin(admin.ModelAdmin):
    list_display = ("file_name", "boiler", "row_count", "status", "created_at")


@admin.register(m.FuelSwitchScenario)
class ScenarioAdmin(admin.ModelAdmin):
    list_display = ("boiler", "fuel", "cofiring_pct", "monthly_cost_delta", "fossil_co2_reduction_pct", "created_at")
    list_filter = ("boiler", "fuel")


@admin.register(m.MaintenanceAlert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ("boiler", "title", "severity", "is_approved", "is_dismissed", "created_at")
    list_filter = ("boiler", "severity", "is_approved")


admin.site.register(m.AlertPreference)


@admin.register(m.Scheme)
class SchemeAdmin(admin.ModelAdmin):
    list_display = ("name", "scheme_id", "issuing_body", "scheme_type", "illustrative_min_reduction_pct")


@admin.register(m.CarbonReport)
class CarbonReportAdmin(admin.ModelAdmin):
    list_display = ("boiler", "period_start", "period_end", "created_at")
