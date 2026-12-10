"""Reference data pulled from the Carbon Setu PDFs. Single source of truth for seeding and calculations.

Sources
  * Industrial_Boiler_Fuel_and_Biofuel_Comparison_India_2026.pdf  -> FUEL_ROWS
  * Carbon_Setu_Refined_Synthetic_Industrial_Boiler_Dataset.pdf   -> BOILER_ROWS (first four companies only)
  * Lucknow_Industrial_Boilers_Clean_Structured.pdf               -> verification status of each plant
  * Carbon_Setu_Clean_Energy_Schemes.pdf                          -> SCHEME_ROWS
"""

KCAL_TO_GJ = 4.184e-6          # 1 kcal = 4.184 kJ -> GJ
DAYS_PER_MONTH = 30.0

# What fuel forms each burner arrangement can accept without a retrofit.
FIRING_ACCEPTS = {
    "gas": {"gas"},
    "gas_liquid": {"gas", "liquid"},
    "solid_gas": {"solid", "gas"},
    "solid": {"solid"},
    "liquid": {"liquid"},
}
FIRING_LABELS = {
    "gas": "Gas burner",
    "gas_liquid": "Gas / diesel dual-fuel burner",
    "solid_gas": "Solid-fuel grate + gas trim (hybrid)",
    "solid": "Solid-fuel (grate / FBC)",
    "liquid": "Liquid-fuel burner",
}

# code, name, category, form, unit, GCV kcal/unit, price min, price max (Rs/unit), boiler eff %,
# CO2 kg/GJ (IPCC 2006), carbon class, ash, is biofuel candidate
FUEL_ROWS = [
    ("coal", "Coal (non-coking, industrial)", "fossil", "solid", "kg", 4500, 9, 16, 80, 94.6, "fossil", "High", False),
    ("png", "Natural gas (PNG)", "fossil", "gas", "Nm3", 9000, 40, 55, 90, 56.1, "fossil", "Very low", False),
    ("fo", "Furnace oil (FO)", "fossil", "liquid", "kg", 10000, 45, 60, 87, 77.4, "fossil", "Low", False),
    ("hsd", "Diesel / HSD", "fossil", "liquid", "kg", 10200, 85, 100, 88, 74.1, "fossil", "Low", False),
    ("lpg", "LPG", "fossil", "gas", "kg", 12000, 75, 95, 90, 63.1, "fossil", "Very low", False),
    ("rice_husk", "Rice husk", "biomass", "solid", "kg", 3250, 2, 5.5, 82, 112.0, "biogenic", "High silica ash", True),
    ("bagasse", "Bagasse", "biomass", "solid", "kg", 2400, 0.5, 2.5, 80, 112.0, "biogenic", "Moderate", True),
    ("wood_chips", "Wood chips / wood waste", "biomass", "solid", "kg", 3800, 3, 7, 84, 112.0, "biogenic", "Low-moderate", True),
    ("groundnut_shell", "Groundnut shell", "biomass", "solid", "kg", 3750, 2, 5, 82, 112.0, "biogenic", "Moderate", True),
    ("stalk", "Mustard / cotton stalk", "biomass", "solid", "kg", 3300, 2, 4.5, 80, 112.0, "biogenic", "Moderate", True),
    ("corn_cob", "Corn cob", "biomass", "solid", "kg", 4000, 2.5, 5, 83, 112.0, "biogenic", "Moderate", True),
    ("pellets", "Biomass pellets", "biomass", "solid", "kg", 4250, 6, 10, 86, 112.0, "biogenic", "Low-moderate", True),
    ("briquettes", "Biomass briquettes", "biomass", "solid", "kg", 4000, 5, 9, 84, 112.0, "biogenic", "Low-moderate", True),
    ("biogas", "Biogas / biomethane", "biofuel", "gas", "Nm3", 5500, 25, 45, 88, 56.1, "biogenic", "Very low", True),
    ("biodiesel", "Biodiesel (B100)", "biofuel", "liquid", "kg", 9300, 75, 110, 88, 70.8, "biogenic", "Very low", True),
    ("bio_oil", "Bio-oil / pyrolysis oil", "biofuel", "liquid", "kg", 7500, 35, 80, 75, 95.0, "biogenic", "Low-moderate", True),
]

# First four companies of the refined synthetic dataset. All values are SYNTHETIC / ENGINEERING ASSUMPTIONS.
# so2 "Low" -> 8 mg/Nm3 and "Very low" -> 3 mg/Nm3 are our own numeric placeholders for the simulator.
# max_cofiring_pct is an assumed screening limit, not an OEM value.
BOILER_ROWS = [
    dict(
        tag="PTC-B1", anon="Plant A - Boiler 1",
        company="PTC Industries Limited", short="PTC",
        plant_reference="Sarai Sahjadi / NH-25A, Lucknow", area="Sarai Sahjadi (Aishbagh), Lucknow",
        industry="Advanced industrial manufacturing / foundry",
        capacity_tph=20, configuration="Water-tube packaged process-steam boiler", firing="gas_liquid",
        primary="png", primary_share=100, secondary="hsd",
        pressure=18, temp=205, fuel_high=1520, fuel_unit="Nm3/h", eff=86, load=72, hours=5200,
        flue=178, o2=4.8, co=65, nox=110, so2=8, max_cofire=30,
        note="Natural gas with diesel backup (diesel share 0% in normal operation).",
    ),
    dict(
        tag="PRAG-B1", anon="Plant B - Boiler 1",
        company="Prag Group of Industries", short="PRAG",
        plant_reference="B-1 Talkatora Industrial Estate, Lucknow", area="Talkatora Industrial Estate, Lucknow",
        industry="Engineering / industrial manufacturing",
        capacity_tph=15, configuration="Three-pass fire-tube packaged boiler", firing="gas",
        primary="png", primary_share=100, secondary=None,
        pressure=14, temp=195, fuel_high=1180, fuel_unit="Nm3/h", eff=84, load=68, hours=4700,
        flue=185, o2=5.2, co=75, nox=125, so2=8, max_cofire=30,
        note="Fire-tube gas boiler: solid biomass needs a retrofit; biomethane is the drop-in option.",
    ),
    dict(
        tag="GOMTI-B1", anon="Plant C - Boiler 1",
        company="Gomti Healthy Nutrients Pvt. Ltd.", short="GOMTI",
        plant_reference="C-31 Amausi Industrial Area, Nadarganj, Lucknow", area="Amausi Industrial Area, Nadarganj, Lucknow",
        industry="Food / nutrient / bakery-related manufacturing",
        capacity_tph=8, configuration="Hybrid biomass + gas process boiler", firing="solid_gas",
        primary="briquettes", primary_share=70, secondary="png",
        pressure=10.5, temp=185, fuel_high=720, fuel_unit="kg/h", eff=80, load=74, hours=4900,
        flue=165, o2=7.0, co=120, nox=180, so2=90, max_cofire=40,
        note=("Dataset says ~720 kg/h briquette-equivalent and a 25-35% fossil share. 720 kg/h alone cannot raise 8 TPH, "
              "so the model uses a 70/30 briquette/PNG energy split and derives fuel flow from steam output."),
    ),
    dict(
        tag="AL-B1", anon="Plant D - Boiler 1",
        company="Ashok Leyland Lucknow Plant", short="ASHOKL",
        plant_reference="Sarojini Nagar Industrial Area, Lucknow", area="Sarojini Nagar Industrial Area (Pipersand Road), Lucknow",
        industry="Automotive manufacturing",
        capacity_tph=25, configuration="Water-tube utility / process boiler", firing="gas",
        primary="png", primary_share=100, secondary=None,
        pressure=20, temp=212, fuel_high=1950, fuel_unit="Nm3/h", eff=88, load=61, hours=3600,
        flue=160, o2=3.9, co=45, nox=95, so2=3, max_cofire=30,
        note="Large PNG boiler with the lowest baseline emissions in the set.",
    ),
]

# Demo storylines injected by the simulator so the dashboard has something to tell (all synthetic).
DEMO_SCENARIOS = {
    "PTC-B1": dict(drift_start=50, drift_rate=0.40),                 # fouling: stack temp creeping up
    "PRAG-B1": dict(vib_start=60, vib_bump=1.4),                     # feed pump / fan vibration rising
    "GOMTI-B1": dict(wet_start=63, wet_end=69),                      # wet fuel delivery -> efficiency dip
    "AL-B1": dict(trip_day=40),                                      # healthy, one trip event
}

# id, name, issuing body, type, beneficiary, mechanism, financial nature, url, relevant to fuel switch,
# illustrative min CO2 reduction % (from the dashboard reference HTML, NOT from the schemes PDF), MSME only
SCHEME_ROWS = [
    ("IREDA", "IREDA Green Financing", "IREDA", "Concessional / Project Finance", "Eligible clean-energy project borrowers",
     "Debt financing for eligible renewable-energy and related clean-energy projects.", "Loan", "https://www.ireda.in/", True, 10, False),
    ("SIDBI", "SIDBI Green Financing", "SIDBI", "Green Financing", "Eligible MSMEs",
     "Financing for energy efficiency, renewable energy and other eligible green investments.", "Loan / green credit", "https://www.sidbi.in/", True, 15, True),
    ("PAT", "Perform, Achieve and Trade (PAT)", "BEE / Ministry of Power", "Compliance / Tradable Certificate",
     "Designated consumers in energy-intensive industries",
     "Energy-efficiency targets; over-achievement can generate tradeable Energy Saving Certificates.", "Market-based compliance mechanism",
     "https://www.beeindia.gov.in/", True, 20, False),
    ("CCTS", "Carbon Credit Trading Scheme (CCTS)", "BEE / Ministry of Power", "Carbon Market / Compliance",
     "Entities covered by India's carbon-market compliance mechanism",
     "Verified emission reductions can generate carbon credits under applicable carbon-market rules.", "Tradable carbon-credit mechanism",
     "https://www.beeindia.gov.in/", True, 25, False),
    ("MSE-GIFT", "MSE Green Investment and Financing for Transformation", "Ministry of MSME / SIDBI", "Interest Subsidy / Risk Sharing",
     "Eligible Micro and Small Enterprises",
     "Supports adoption of green technologies and renewable-energy sources through concessional financing and interest support.",
     "Interest subvention / credit support", "https://www.sidbi.in/", True, None, True),
    ("AD-RE", "Accelerated Depreciation - Renewable Energy Assets", "Income Tax Department / Ministry of Finance", "Tax Incentive",
     "Eligible taxpayers owning qualifying renewable-energy assets",
     "Depreciation deductions for qualifying renewable-energy assets, subject to applicable tax rules.", "Tax incentive",
     "https://www.incometax.gov.in/", True, None, False),
    ("CLCSS", "Credit Linked Capital Subsidy Scheme", "Ministry of MSME", "Capital Subsidy",
     "Eligible MSMEs / specified sectors and technologies",
     "Supports eligible technology upgrades through capital subsidy, subject to current scheme rules.", "Capital subsidy",
     "https://msme.gov.in/", True, None, True),
    ("CCUS", "Carbon Capture, Utilisation and Storage", "Government of India", "Carbon Abatement Incentive",
     "Eligible hard-to-abate industrial sectors, subject to notified rules",
     "Supports deployment of carbon-capture, utilisation and storage technologies.", "Capital / performance-linked support",
     "https://www.indiabudget.gov.in/", False, None, False),
    ("SIGHT", "SIGHT - National Green Hydrogen Mission", "MNRE", "Production Incentive",
     "Electrolyser manufacturers and green-hydrogen producers",
     "Incentives for electrolyser manufacturing and production of green hydrogen.", "Production incentive",
     "https://nghm.mnre.gov.in/", False, None, False),
    ("PLI-SOLAR", "PLI - High Efficiency Solar PV Modules", "MNRE", "Production Linked Incentive",
     "Selected solar PV manufacturers", "Incentivizes domestic manufacturing and sale of high-efficiency solar PV modules.",
     "Production incentive", "https://mnre.gov.in/", False, None, False),
    ("SAATHEE", "SAATHEE - efficient textile technology adoption", "Ministry of Textiles / EESL", "Technology Adoption / Financing",
     "Eligible textile-sector MSMEs", "Supports adoption of energy-efficient textile technologies through aggregation, procurement and financing.",
     "Technology / financing support", "https://www.beeindia.gov.in/", False, None, True),
]

# Sensor architecture (appendix of the synthetic dataset): tag, description, unit, reading field
SENSOR_TAGS = [
    ("PT-01", "Main steam pressure", "bar(g)", "steam_pressure_bar"),
    ("TT-01", "Main steam temperature", "C", "steam_temp_c"),
    ("FT-01", "Steam flow", "TPH", "steam_flow_tph"),
    ("LT-01", "Drum / water level", "%", "drum_level_pct"),
    ("FT-02", "Feedwater flow", "TPH", "feedwater_flow_tph"),
    ("FT-03", "Fuel flow", "unit/h", "fuel_flow"),
    ("PT-02", "Furnace draft", "Pa", "furnace_draft"),
    ("TT-02", "Flue-gas temperature", "C", "flue_temp_c"),
    ("AT-01", "O2 analyser", "%", "o2_pct"),
    ("CEMS", "CO", "mg/Nm3", "co_mgnm3"),
    ("CEMS", "NOx", "mg/Nm3", "nox_mgnm3"),
    ("CEMS", "SO2", "mg/Nm3", "so2_mgnm3"),
    ("CT-01", "Water conductivity", "uS/cm", "conductivity_uscm"),
    ("VT-01", "Fan/pump vibration", "mm/s", "vibration_mms"),
    ("EM-01", "Auxiliary power", "kW", "auxiliary_kw"),
]

READING_FIELDS = [
    "steam_pressure_bar", "steam_temp_c", "steam_flow_tph", "drum_level_pct", "feedwater_flow_tph", "fuel_flow",
    "furnace_draft", "flue_temp_c", "o2_pct", "co_mgnm3", "nox_mgnm3", "so2_mgnm3", "conductivity_uscm",
    "vibration_mms", "auxiliary_kw",
]
