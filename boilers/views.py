from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Case, IntegerField, When
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

_SEVERITY_ORDER = Case(
    When(severity="critical", then=0), When(severity="warning", then=1), When(severity="info", then=2),
    default=3, output_field=IntegerField(),
)

from . import selectors as sel
from .forms import AlertPreferenceForm, ReportForm, SimulatorForm, UploadForm
from .models import (AlertPreference, Boiler, CarbonReport, Fuel, FuelSwitchScenario, MaintenanceAlert,
                     Scheme, SchemeEligibility)
from .services import engine as E
from .services import ingest as ing
from .services.maintenance import boiler_health_score, refresh_alerts
from .services.reports import render_carbon_report_pdf


# ---------------------------------------------------------------- overview
@login_required
def dashboard(request):
    boiler = sel.get_active_boiler(request)
    if not boiler:
        return render(request, "boilers/empty_state.html")

    fuels = sel.all_fuel_specs()
    spec = boiler.to_spec()
    baseline = sel.boiler_baseline(boiler)
    base = E.evaluate(baseline.useful_gj, baseline.efficiency_pct, spec.mix, spec.mix, fuels)
    options = E.rank_options(spec, baseline, fuels)
    best = E.best_options(options)
    top = best["drop_in"] or best["retrofit"]

    weeks = sel.weekly_efficiency_series(boiler, 12)
    known = [v for v in weeks if v is not None]
    chart_points = ""
    if known:
        lo, hi = min(known) - 1, max(known) + 1
        span = (hi - lo) or 1
        pts = []
        for i, v in enumerate(weeks):
            if v is None:
                continue
            x = 20 + i * (560 / max(1, len(weeks) - 1))
            y = 180 - (v - lo) / span * 140
            pts.append(f"{x:.0f},{y:.0f}")
        chart_points = " ".join(pts)

    ctx = dict(
        boiler=boiler, baseline=baseline, base=base, top=top,
        chart_weeks=weeks, chart_points=chart_points,
        latest_reading=boiler.readings.order_by("-timestamp").first(),
        open_alerts=boiler.alerts.filter(is_dismissed=False, is_approved=False)
            .annotate(sev_order=_SEVERITY_ORDER).order_by("sev_order", "-created_at")[:5],
        primary_fuel=boiler.primary_fuel(),
    )
    if top:
        ctx["advice_text"] = E.advice_text(spec, fuels, top)
        ctx["top_cost_abs"] = abs(top["delta"]["cost"])
    return render(request, "boilers/dashboard.html", ctx)


@login_required
def select_boiler(request, tag):
    boiler = sel.get_boiler_or_404(tag)
    request.session["active_boiler_tag"] = boiler.tag
    nxt = request.GET.get("next") or reverse("dashboard")
    return redirect(nxt)


# ---------------------------------------------------------------- upload
@login_required
def upload_view(request):
    boiler = sel.get_active_boiler(request)
    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            f = form.cleaned_data["file"]
            try:
                df = ing.read_table(f)
            except Exception as exc:
                messages.error(request, f"Could not read that file: {exc}")
                return redirect("upload")
            if df.empty:
                messages.error(request, "That file has no data rows.")
                return redirect("upload")
            mapping, warnings = ing.map_columns(df)
            f.seek(0)
            batch = ing.ingest_dataframe(boiler, df, mapping, f.name, user=request.user)
            refresh_alerts(boiler)
            for w in warnings:
                messages.warning(request, w)
            messages.success(request, f"Uploaded and analyzed {batch.row_count} rows for {boiler.tag}.")
            return redirect("upload")
    else:
        form = UploadForm()

    recent = boiler.upload_batches.all()[:8] if boiler else []
    return render(request, "boilers/upload.html", dict(form=form, boiler=boiler, recent=recent))


# ---------------------------------------------------------------- simulator
@login_required
def simulator_view(request):
    boiler = sel.get_active_boiler(request)
    if not boiler:
        return render(request, "boilers/empty_state.html")
    fuels_qs = Fuel.objects.filter(is_biofuel_candidate=True)
    default_fuel = fuels_qs.first()
    return render(request, "boilers/simulator.html", dict(
        boiler=boiler, fuels=fuels_qs, default_fuel=default_fuel,
        max_cofiring=boiler.max_cofiring_pct,
    ))


@login_required
@require_GET
def api_simulate(request, tag):
    boiler = sel.get_boiler_or_404(tag)
    fuel_code = request.GET.get("fuel")
    try:
        pct = float(request.GET.get("pct", 20))
    except ValueError:
        pct = 20.0
    fuels = sel.all_fuel_specs()
    if fuel_code not in fuels:
        return JsonResponse({"error": "unknown fuel"}, status=400)

    spec = boiler.to_spec()
    baseline = sel.boiler_baseline(boiler)
    payload = E.scenario_payload(spec, baseline, fuels, fuel_code, pct)
    schemes = sel.scheme_status_list(boiler, payload["delta"]["fossil_reduction_pct"], fuels, spec, baseline, fuel_code)

    return JsonResponse(dict(
        fuel=payload["fuel"], pct=payload["pct"],
        base=dict(cost=payload["base"]["cost"], fossil_co2_t=payload["base"]["fossil_co2_t"],
                  stack_co2_t=payload["base"]["stack_co2_t"], efficiency_pct=round(payload["base"]["efficiency_pct"], 1)),
        scenario=dict(cost=payload["scenario"]["cost"], fossil_co2_t=payload["scenario"]["fossil_co2_t"],
                     stack_co2_t=payload["scenario"]["stack_co2_t"], efficiency_pct=round(payload["scenario"]["efficiency_pct"], 1),
                     lines=payload["scenario"]["lines"]),
        delta=payload["delta"], needs_retrofit=payload["needs_retrofit"], within_limit=payload["within_limit"],
        max_cofiring_pct=payload["max_cofiring_pct"], warnings=payload["warnings"],
        baseline_source=payload["baseline_source"],
        schemes=[dict(id=s["scheme"].scheme_id, name=s["scheme"].name, status=s["status"], label=s["label"],
                     min_pct=s["scheme"].illustrative_min_reduction_pct, url=s["scheme"].official_url)
                for s in schemes],
    ))


@login_required
@require_POST
def save_scenario(request, tag):
    boiler = sel.get_boiler_or_404(tag)
    fuel = get_object_or_404(Fuel, code=request.POST.get("fuel"))
    pct = float(request.POST.get("pct", 20))
    fuels = sel.all_fuel_specs()
    spec = boiler.to_spec()
    baseline = sel.boiler_baseline(boiler)
    payload = E.scenario_payload(spec, baseline, fuels, fuel.code, pct)
    scenario = FuelSwitchScenario.objects.create(
        boiler=boiler, fuel=fuel, cofiring_pct=pct, baseline_source=payload["baseline_source"],
        monthly_cost=payload["scenario"]["cost"], monthly_cost_delta=payload["delta"]["cost"],
        fossil_co2_t=payload["scenario"]["fossil_co2_t"], fossil_co2_reduction_pct=payload["delta"]["fossil_reduction_pct"],
        stack_co2_t=payload["scenario"]["stack_co2_t"], efficiency_pct=payload["scenario"]["efficiency_pct"],
        needs_retrofit=payload["needs_retrofit"], within_cofiring_limit=payload["within_limit"], created_by=request.user,
    )
    for s in sel.scheme_status_list(boiler, payload["delta"]["fossil_reduction_pct"], fuels, spec, baseline, fuel.code):
        SchemeEligibility.objects.create(scenario=scenario, scheme=s["scheme"], status=s["status"], label=s["label"])
    messages.success(request, f"Saved scenario: {fuel.name} at {pct:.0f}%.")
    return redirect("schemes")


# ---------------------------------------------------------------- maintenance
@login_required
def maintenance_view(request):
    boiler = sel.get_active_boiler(request)
    if not boiler:
        return render(request, "boilers/empty_state.html")
    if request.method == "POST":
        alert = get_object_or_404(MaintenanceAlert, pk=request.POST.get("alert_id"), boiler=boiler)
        action = request.POST.get("action")
        if action == "approve":
            alert.is_approved, alert.approved_by, alert.approved_at = True, request.user, timezone.now()
            alert.save()
            messages.success(request, f"Approved: {alert.title}")
        elif action == "dismiss":
            alert.is_dismissed = True
            alert.save()
            messages.info(request, f"Dismissed: {alert.title}")
        elif action == "refresh":
            n = refresh_alerts(boiler)
            messages.info(request, f"Re-checked sensor data: {n} new advice item(s).")
        return redirect("maintenance")

    prefs, _ = AlertPreference.objects.get_or_create(user=request.user)
    return render(request, "boilers/maintenance.html", dict(
        boiler=boiler,
        alerts=boiler.alerts.filter(is_dismissed=False).annotate(sev_order=_SEVERITY_ORDER)
            .order_by("is_approved", "sev_order", "-created_at"),
        health=boiler_health_score(boiler), prefs_form=AlertPreferenceForm(instance=prefs),
    ))


@login_required
@require_POST
def alert_preferences_save(request):
    prefs, _ = AlertPreference.objects.get_or_create(user=request.user)
    form = AlertPreferenceForm(request.POST, instance=prefs)
    if form.is_valid():
        form.save()
        messages.success(request, "Alert preferences saved.")
    return redirect("maintenance")


# ---------------------------------------------------------------- schemes
@login_required
def schemes_view(request):
    boiler = sel.get_active_boiler(request)
    if not boiler:
        return render(request, "boilers/empty_state.html")
    latest = boiler.scenarios.first()
    fuel_code = latest.fuel.code if latest else (Fuel.objects.filter(is_biofuel_candidate=True).first().code)
    pct = latest.cofiring_pct if latest else 20.0
    return render(request, "boilers/schemes.html", dict(
        boiler=boiler, fuels=Fuel.objects.filter(is_biofuel_candidate=True), initial_fuel=fuel_code, initial_pct=pct,
    ))


# ---------------------------------------------------------------- reports
@login_required
def report_list(request):
    boiler = sel.get_active_boiler(request)
    if not boiler:
        return render(request, "boilers/empty_state.html")
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            fuel = form.cleaned_data["fuel"] or Fuel.objects.filter(is_biofuel_candidate=True).first()
            pct = form.cleaned_data["pct"] or 20.0
            fuels = sel.all_fuel_specs()
            spec = boiler.to_spec()
            baseline = sel.boiler_baseline(boiler)
            payload = E.scenario_payload(spec, baseline, fuels, fuel.code, pct)
            schemes = sel.scheme_status_list(boiler, payload["delta"]["fossil_reduction_pct"], fuels, spec, baseline, fuel.code)
            open_alerts = boiler.alerts.filter(is_dismissed=False)
            summary = dict(
                fuel_name=fuel.name, pct=pct, needs_retrofit=payload["needs_retrofit"],
                base=dict(cost=payload["base"]["cost"], fossil_co2_t=payload["base"]["fossil_co2_t"],
                         stack_co2_t=payload["base"]["stack_co2_t"], efficiency_pct=payload["base"]["efficiency_pct"]),
                scenario=dict(cost=payload["scenario"]["cost"], fossil_co2_t=payload["scenario"]["fossil_co2_t"],
                             stack_co2_t=payload["scenario"]["stack_co2_t"], efficiency_pct=payload["scenario"]["efficiency_pct"]),
                delta=payload["delta"],
                schemes=[dict(name=s["scheme"].name, issuing_body=s["scheme"].issuing_body, label=s["label"]) for s in schemes],
                alerts=[dict(title=a.title, severity=a.severity, approved=a.is_approved) for a in open_alerts],
            )
            report = CarbonReport.objects.create(
                boiler=boiler, period_start=form.cleaned_data["period_start"], period_end=form.cleaned_data["period_end"],
                generated_by=request.user, summary=summary,
            )
            render_carbon_report_pdf(report)
            messages.success(request, "Report generated.")
            return redirect("report_list")
    else:
        today = date.today()
        form = ReportForm(initial=dict(period_start=today.replace(day=1), period_end=today))

    return render(request, "boilers/reports.html", dict(
        boiler=boiler, form=form, reports=boiler.reports.all()[:15],
    ))


@login_required
def report_download(request, pk):
    report = get_object_or_404(CarbonReport, pk=pk)
    if not report.pdf_file:
        raise Http404
    return redirect(report.pdf_file.url)
