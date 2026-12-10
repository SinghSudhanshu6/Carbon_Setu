"""Data model.

Company / Boiler / Fuel  -> from the PDFs (companies 1-4 of the synthetic dataset).
BoilerReading            -> one row of sensor data (CSV/Excel upload or the built-in simulator).
FuelSwitchScenario       -> a saved "what-if" run from the simulator.
MaintenanceAlert         -> predictive-maintenance items ("advice") a human approves.
Scheme / SchemeEligibility-> the clean-energy schemes reference + per-boiler eligibility snapshot.
CarbonReport             -> a generated PDF carbon/compliance report.
"""
from django.conf import settings
from django.db import models
from django.urls import reverse


class Company(models.Model):
    name = models.CharField(max_length=200)
    short_name = models.CharField(max_length=20, unique=True)
    anon_label = models.CharField(max_length=40, help_text="Shown instead of the real name when anonymized.")
    plant_reference = models.CharField(max_length=200)
    area = models.CharField(max_length=200)
    industry = models.CharField(max_length=200)
    is_msme = models.BooleanField(default=True, help_text="Used only for MSME-only scheme eligibility.")
    verification_note = models.TextField(
        blank=True, help_text="From the Lucknow reference PDF: what is confirmed vs. not publicly verified.")

    class Meta:
        verbose_name_plural = "companies"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def display_name(self):
        return self.anon_label if settings.ANONYMIZE_PLANTS else self.name


class Fuel(models.Model):
    CATEGORY = [("fossil", "Fossil"), ("biomass", "Biomass"), ("biofuel", "Biofuel / biogas")]
    FORM = [("solid", "Solid"), ("liquid", "Liquid"), ("gas", "Gas")]
    CARBON_CLASS = [("fossil", "Fossil CO2"), ("biogenic", "Biogenic CO2")]

    code = models.SlugField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=10, choices=CATEGORY)
    form = models.CharField(max_length=10, choices=FORM)
    unit = models.CharField(max_length=10)
    gcv_kcal = models.FloatField(help_text="Gross calorific value, kcal per unit.")
    price_min = models.FloatField(help_text="Rs per unit, indicative.")
    price_max = models.FloatField(help_text="Rs per unit, indicative.")
    boiler_efficiency_pct = models.FloatField()
    co2_kg_per_gj = models.FloatField(help_text="IPCC 2006 stationary-combustion factor, kg CO2/GJ fuel energy.")
    carbon_class = models.CharField(max_length=10, choices=CARBON_CLASS)
    ash_note = models.CharField(max_length=60, blank=True)
    is_biofuel_candidate = models.BooleanField(default=False)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name

    def to_spec(self):
        from .services.engine import FuelSpec
        return FuelSpec(self.code, self.name, self.category, self.form, self.unit, self.gcv_kcal,
                        self.price_min, self.price_max, self.boiler_efficiency_pct, self.co2_kg_per_gj,
                        self.carbon_class, self.ash_note, self.is_biofuel_candidate)


class Boiler(models.Model):
    FIRING = [
        ("gas", "Gas burner"),
        ("gas_liquid", "Gas / diesel dual-fuel burner"),
        ("solid_gas", "Solid-fuel grate + gas trim (hybrid)"),
        ("solid", "Solid-fuel (grate / FBC)"),
        ("liquid", "Liquid-fuel burner"),
    ]
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="boilers")
    tag = models.SlugField(max_length=20, unique=True)
    name = models.CharField(max_length=100, default="Boiler 1")
    configuration = models.CharField(max_length=150)
    firing = models.CharField(max_length=12, choices=FIRING)
    capacity_tph = models.FloatField()
    steam_pressure_barg = models.FloatField()
    steam_temp_c = models.FloatField()
    boiler_efficiency_pct = models.FloatField()
    typical_load_factor_pct = models.FloatField()
    operating_hours_yr = models.FloatField()
    max_cofiring_pct = models.FloatField(default=30, help_text="Assumed screening limit, not an OEM value.")
    feedwater_temp_c = models.FloatField(default=90)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    fuels = models.ManyToManyField(Fuel, through="BoilerFuelMix", related_name="boilers")

    class Meta:
        ordering = ["company__name", "tag"]

    def __str__(self):
        return f"{self.company.display_name()} - {self.name}"

    def get_absolute_url(self):
        return reverse("boiler_detail", args=[self.tag])

    def mix_dict(self):
        return {bfm.fuel.code: bfm.share_pct / 100.0 for bfm in self.boilerfuelmix_set.select_related("fuel")}

    def to_spec(self):
        from .services.engine import BoilerSpec
        return BoilerSpec(self.capacity_tph, self.steam_pressure_barg, self.steam_temp_c,
                          self.boiler_efficiency_pct, self.typical_load_factor_pct, self.operating_hours_yr,
                          self.firing, self.mix_dict(), self.max_cofiring_pct, self.feedwater_temp_c)

    def primary_fuel(self):
        bfm = self.boilerfuelmix_set.select_related("fuel").order_by("-share_pct").first()
        return bfm.fuel if bfm else None


class BoilerFuelMix(models.Model):
    """Baseline fuel mix for a boiler: which fuel(s) it currently burns and in what energy share."""
    boiler = models.ForeignKey(Boiler, on_delete=models.CASCADE)
    fuel = models.ForeignKey(Fuel, on_delete=models.CASCADE)
    share_pct = models.FloatField(help_text="Share of energy input, 0-100. Shares for one boiler should sum to 100.")

    class Meta:
        unique_together = ("boiler", "fuel")
        ordering = ["-share_pct"]

    def __str__(self):
        return f"{self.boiler.tag}: {self.fuel.code} {self.share_pct:.0f}%"


class BoilerReading(models.Model):
    """One row of sensor data. `source` distinguishes an uploaded file from the built-in simulator."""
    SOURCE = [("upload", "File upload"), ("simulator", "Built-in simulator"), ("manual", "Manual entry")]
    STATE = [
        ("startup", "Startup"), ("warm_up", "Warm-up"), ("normal", "Normal load"),
        ("load_increase", "Load increase"), ("load_decrease", "Load decrease"),
        ("shutdown", "Shutdown"), ("trip_alarm", "Trip / alarm"),
    ]
    boiler = models.ForeignKey(Boiler, on_delete=models.CASCADE, related_name="readings")
    timestamp = models.DateTimeField(db_index=True)
    steam_pressure_bar = models.FloatField(null=True, blank=True)
    steam_temp_c = models.FloatField(null=True, blank=True)
    steam_flow_tph = models.FloatField(null=True, blank=True)
    drum_level_pct = models.FloatField(null=True, blank=True)
    feedwater_flow_tph = models.FloatField(null=True, blank=True)
    fuel_flow = models.FloatField(null=True, blank=True)
    furnace_draft = models.FloatField(null=True, blank=True)
    flue_temp_c = models.FloatField(null=True, blank=True)
    o2_pct = models.FloatField(null=True, blank=True)
    co_mgnm3 = models.FloatField(null=True, blank=True)
    nox_mgnm3 = models.FloatField(null=True, blank=True)
    so2_mgnm3 = models.FloatField(null=True, blank=True)
    conductivity_uscm = models.FloatField(null=True, blank=True)
    vibration_mms = models.FloatField(null=True, blank=True)
    auxiliary_kw = models.FloatField(null=True, blank=True)
    operating_state = models.CharField(max_length=20, choices=STATE, default="normal")
    source = models.CharField(max_length=10, choices=SOURCE, default="simulator")
    data_status = models.CharField(max_length=10, default="synthetic",
                                    help_text="'synthetic' (simulator/dataset) or 'measured' (real upload).")
    upload_batch = models.ForeignKey("UploadBatch", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="readings")

    class Meta:
        ordering = ["-timestamp"]
        indexes = [models.Index(fields=["boiler", "timestamp"])]

    def __str__(self):
        return f"{self.boiler.tag} @ {self.timestamp:%Y-%m-%d %H:%M}"

    def computed_efficiency_pct(self):
        """Simplified direct-method boiler efficiency from one reading, when enough fields are present."""
        from .services.engine import steam_heat_gj_per_t, KCAL_TO_GJ  # noqa: local import to avoid cycle
        if not (self.steam_flow_tph and self.fuel_flow and self.steam_pressure_bar and self.steam_temp_c):
            return None
        fuel = self.boiler.primary_fuel()
        if not fuel or not fuel.gcv_kcal:
            return None
        heat_per_t = steam_heat_gj_per_t(self.steam_pressure_bar, self.steam_temp_c, self.boiler.feedwater_temp_c)
        useful_gj_h = self.steam_flow_tph * heat_per_t
        fuel_gj_h = self.fuel_flow * fuel.gcv_kcal * KCAL_TO_GJ
        if fuel_gj_h <= 0:
            return None
        return round(min(99.0, max(0.0, useful_gj_h / fuel_gj_h * 100)), 1)


class UploadBatch(models.Model):
    """One CSV/Excel upload from the 'Upload data' screen."""
    boiler = models.ForeignKey(Boiler, on_delete=models.CASCADE, related_name="upload_batches")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    file_name = models.CharField(max_length=255)
    row_count = models.PositiveIntegerField(default=0)
    column_map = models.JSONField(default=dict, blank=True, help_text="Detected column -> model field mapping.")
    warnings = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=15, default="uploaded",
                              choices=[("uploaded", "Uploaded"), ("checked", "Checked"), ("analyzed", "Analyzed"),
                                       ("failed", "Failed")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.file_name} ({self.boiler.tag})"


class FuelSwitchScenario(models.Model):
    """A saved what-if run from the fuel simulator (section 6 of the dashboard reference)."""
    boiler = models.ForeignKey(Boiler, on_delete=models.CASCADE, related_name="scenarios")
    fuel = models.ForeignKey(Fuel, on_delete=models.CASCADE)
    cofiring_pct = models.FloatField()
    baseline_source = models.CharField(max_length=10, default="profile")
    monthly_cost = models.FloatField()
    monthly_cost_delta = models.FloatField()
    fossil_co2_t = models.FloatField()
    fossil_co2_reduction_pct = models.FloatField()
    stack_co2_t = models.FloatField()
    efficiency_pct = models.FloatField()
    needs_retrofit = models.BooleanField(default=False)
    within_cofiring_limit = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.boiler.tag}: {self.cofiring_pct:.0f}% {self.fuel.code}"


class MaintenanceAlert(models.Model):
    SEVERITY = [("info", "Info"), ("warning", "Warning"), ("critical", "Critical")]
    CHANNEL = [("dashboard", "Dashboard"), ("whatsapp", "WhatsApp"), ("sms", "SMS"), ("email", "Email")]
    boiler = models.ForeignKey(Boiler, on_delete=models.CASCADE, related_name="alerts")
    title = models.CharField(max_length=150)
    detail = models.TextField()
    category = models.CharField(max_length=20, default="maintenance",
                                choices=[("maintenance", "Maintenance"), ("efficiency", "Efficiency"),
                                         ("quality", "Fuel quality"), ("safety", "Safety")])
    severity = models.CharField(max_length=10, choices=SEVERITY, default="warning")
    suggested_date = models.DateField(null=True, blank=True)
    source_reading = models.ForeignKey(BoilerReading, null=True, blank=True, on_delete=models.SET_NULL)
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    is_dismissed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_channels = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.boiler.tag}: {self.title}"


class AlertPreference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="alert_pref")
    whatsapp_on = models.BooleanField(default=True)
    email_on = models.BooleanField(default=True)
    sms_on = models.BooleanField(default=False)
    phone_number = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return f"Alert prefs for {self.user}"


class Scheme(models.Model):
    scheme_id = models.SlugField(max_length=20, unique=True)
    name = models.CharField(max_length=150)
    issuing_body = models.CharField(max_length=150)
    scheme_type = models.CharField(max_length=100)
    beneficiary = models.CharField(max_length=200)
    mechanism = models.TextField()
    financial_nature = models.CharField(max_length=100)
    official_url = models.URLField()
    relevant_to_fuel_switch = models.BooleanField(default=True)
    illustrative_min_reduction_pct = models.FloatField(null=True, blank=True,
        help_text="Illustrative threshold used only for the simulator's what-if tier. Not from the official scheme rules.")
    msme_only = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SchemeEligibility(models.Model):
    """Snapshot of scheme eligibility for one scenario, so the report/dashboard can show 'as of' status."""
    scenario = models.ForeignKey(FuelSwitchScenario, on_delete=models.CASCADE, related_name="eligibilities")
    scheme = models.ForeignKey(Scheme, on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=[("ok", "Likely eligible"), ("near", "Close"),
                                                       ("verify", "Verify current rules"), ("no", "Not likely"),
                                                       ("na", "Not applicable")])
    label = models.CharField(max_length=150)

    class Meta:
        unique_together = ("scenario", "scheme")

    def __str__(self):
        return f"{self.scenario_id}: {self.scheme.scheme_id} = {self.status}"


class CarbonReport(models.Model):
    boiler = models.ForeignKey(Boiler, on_delete=models.CASCADE, related_name="reports")
    scenario = models.ForeignKey(FuelSwitchScenario, on_delete=models.SET_NULL, null=True, blank=True)
    period_start = models.DateField()
    period_end = models.DateField()
    generated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    pdf_file = models.FileField(upload_to="carbon_reports/", blank=True)
    summary = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.boiler.tag} report {self.period_start}..{self.period_end}"
