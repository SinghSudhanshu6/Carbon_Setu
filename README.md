# Carbon Setu

**AI-based boiler optimization: helping industrial plants move from coal to biofuel.**

Industrial boilers burn coal, one of the largest sources of industrial CO2 and air pollution. Carbon Setu reads the data a boiler already records, learns how that individual boiler behaves, and recommends the best biofuel, the right co-firing percentage and the best maintenance timing. It also generates a carbon footprint report automatically.

The app is a server-rendered Django site with a small amount of fetch-based JavaScript for the live what-if simulator. It currently covers four plants: PTC Industries, Prag Group, Gomti Healthy Nutrients and Ashok Leyland Lucknow.

## Features

| Feature | Where |
|---|---|
| One dashboard: fuel cost, efficiency, CO2, money saved | `boilers/views.py::dashboard`, `templates/boilers/dashboard.html` |
| What-if slider (biofuel + co-firing %) | `templates/boilers/simulator.html` (fetch) → `views.api_simulate` → `services/engine.py` |
| Plain-language advice | `services/engine.py::advice_text`, `services/maintenance.py` |
| Easy CSV/Excel upload | `services/ingest.py`, `views.upload_view`, `templates/boilers/upload.html` |
| Compliance / carbon report (PDF) | `services/reports.py` (ReportLab), `views.report_list` |
| Safe rollout: recommendation only, human approves | Every scenario/alert has an explicit Approve action; nothing writes back to a boiler |
| Alerts by WhatsApp / SMS / email | `services/alerts.py` (Twilio if configured, else logged dry-run), `AlertPreference` |

## Tech stack

- **Backend:** Django + Django REST Framework (read-only API under `/api/`)
- **Database:** PostgreSQL (SQLite for quick local setup)
- **Background tasks:** Celery + Redis (tasks in `boilers/tasks.py`, eager by default so no worker is required for the demo)
- **Data and AI:** pandas and scikit-learn (`IsolationForest` anomaly detection for predictive maintenance)
- **Reports:** ReportLab for PDF carbon reports
- **Frontend:** Django templates + a small amount of vanilla JS/SVG for charts

## Data: what is real vs. synthetic

- **Fuel and emissions data:** fuel GCVs, price ranges, boiler efficiencies and IPCC 2006 CO2 emission factors (`boilers/services/constants.py::FUEL_ROWS`).
- **Clean-energy schemes:** scheme names, issuing bodies, mechanisms and official URLs (`SCHEME_ROWS`). The percentage thresholds shown in the simulator are illustrative, since most schemes have no universal minimum CO2-reduction threshold. The UI says "verify current rules" where that applies.
- **Boiler profiles:** boiler capacity, configuration, fuel, pressure, efficiency, operating hours and combustion readings for the four plants (`BOILER_ROWS`). These are engineering assumptions, not measured plant data, and the app repeats that caveat on the dashboard, in the PDF report and in this README.
- **Simulated sensor history:** `boilers/services/simulator.py` generates roughly hourly readings per boiler with a scripted storyline per plant (fouling, rising vibration, a wet-fuel efficiency dip, a trip event), so the maintenance and anomaly-detection screens have something to find. It is tagged `source=simulator, data_status=synthetic` in the database and is replaced automatically once you upload real CSV/Excel data for a boiler.

## Quick start (SQLite, no Docker)

```bash
cd carbon_setu
python -m venv .venv && source .venv/bin/activate      # optional but recommended
pip install -r requirements.txt
cp .env.example .env                                    # POSTGRES_DB is left blank → uses SQLite
export $(grep -v '^#' .env | xargs)                      # or use django-environ / python-dotenv
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_carbon_setu                        # loads fuels, schemes, the 4 boilers, demo sensor data
python manage.py runserver
```

Visit http://127.0.0.1:8000/, log in with the superuser you created, and you'll land on the Overview page for the first seeded boiler. Use the top-right selector to switch between the four companies.

## Full stack (PostgreSQL + Redis)

```bash
docker compose up -d          # starts Postgres on 5432 and Redis on 6379
cp .env.example .env
# edit .env: set POSTGRES_DB=carbon_setu (already default) and CELERY_TASK_ALWAYS_EAGER=False
# if you also want to run a real worker: celery -A config worker -l info
export $(grep -v '^#' .env | xargs)
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_carbon_setu
python manage.py runserver
```

## Re-seeding

```bash
python manage.py seed_carbon_setu --reset --days 120
```

This clears existing Carbon Setu data and regenerates 120 days of simulated sensor history per boiler. It is safe to re-run any time; fuels, schemes and boilers are upserted by their stable codes/tags.

## Uploading real data

Go to **Upload data** and drop in a CSV or Excel file. The importer recognizes a set of flexible column-name aliases (see the "Check the columns" table on that page) and maps them onto `BoilerReading` fields. Anything it can't map is listed as a warning instead of being guessed.

Once a boiler has at least 24 hours of uploaded readings in the last 30 days, the dashboard and simulator switch automatically from the dataset-profile baseline to a measured baseline (`boilers/selectors.py::boiler_baseline`).

## Tests

```bash
python -m unittest boilers.tests.test_engine -v      # pure-Python engine tests, no DB needed
python manage.py test boilers                        # full Django test suite (seed + views + API)
```

## Safety and privacy

- **Recommendation only:** a human approves every change. Nothing is written back to a boiler.
- **Anonymized mode:** set `ANONYMIZE_PLANTS=True` in `.env` to swap in "Plant A/B/C/D — Boiler 1" labels everywhere.

## Known simplifications

- Gomti Healthy Nutrients' dataset entry gives a single "~720 kg/h briquette-equivalent" figure for an 8 TPH boiler, which is too little energy for that capacity on its own. The model instead assumes a 70/30 briquette/PNG **energy split** and derives fuel mass/volume from steam output. This is noted in the seed data and visible in the boiler's `notes` field in the admin.
- `max_cofiring_pct` per boiler and the scheme percentage thresholds in the simulator are illustrative screening values, labelled as such in the UI. They are not OEM or statutory figures.

## Future scope

Direct integration with boiler management systems.
