"""Pure-Python fuel / carbon / cost engine (no Django imports, so it is easy to unit-test).

Method (matches section 12 of the fuel comparison PDF)
  fuel energy (GJ)  = quantity x GCV x 4.184e-6
  useful heat (GJ)  = fuel energy x boiler efficiency
  CO2 (t)           = fuel energy x IPCC factor / 1000
Biomass CO2 is reported as *biogenic* and kept apart from *fossil* CO2. The headline "CO2 reduction" is the
reduction in FOSSIL CO2; total stack CO2 is reported next to it, never hidden.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .constants import DAYS_PER_MONTH, FIRING_ACCEPTS, KCAL_TO_GJ

# Saturated steam: absolute pressure (bar) -> saturation temperature (C), enthalpy of dry saturated steam (kJ/kg)
_P = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30]
_TSAT = [99.6, 120.2, 133.5, 143.6, 151.8, 158.8, 170.4, 179.9, 188.0, 198.3, 212.4, 224.0, 233.9]
_HG = [2675, 2707, 2725, 2739, 2749, 2757, 2769, 2778, 2785, 2792, 2799, 2802, 2804]


def steam_heat_gj_per_t(pressure_barg: float, temp_c: float, feedwater_c: float = 90.0) -> float:
    """Useful heat per tonne of steam (GJ/t) from a compact steam-table interpolation.
    The fuel PDF uses a simplified 2.2 GJ/t; this uses measured pressure/temperature/feedwater instead."""
    p_abs = float(pressure_barg) + 1.013
    hg = float(np.interp(p_abs, _P, _HG))
    tsat = float(np.interp(p_abs, _P, _TSAT))
    superheat = max(0.0, float(temp_c) - tsat) * 2.1
    h_fw = 4.19 * float(feedwater_c)
    return (hg + superheat - h_fw) / 1000.0


@dataclass(frozen=True)
class FuelSpec:
    code: str
    name: str
    category: str
    form: str
    unit: str
    gcv_kcal: float
    price_min: float
    price_max: float
    efficiency_pct: float
    co2_kg_gj: float
    carbon_class: str
    ash: str = ""
    candidate: bool = False

    @property
    def gj_per_unit(self) -> float:
        return self.gcv_kcal * KCAL_TO_GJ

    @property
    def price_mid(self) -> float:
        return (self.price_min + self.price_max) / 2.0

    @property
    def is_fossil(self) -> bool:
        return self.carbon_class == "fossil"

    @property
    def cost_per_gj_fuel(self) -> float:
        return self.price_mid / self.gj_per_unit


@dataclass(frozen=True)
class BoilerSpec:
    capacity_tph: float
    pressure_barg: float
    temp_c: float
    efficiency_pct: float
    load_factor_pct: float
    hours_yr: float
    firing: str
    mix: dict                      # fuel code -> energy share (0..1), sums to 1
    max_cofiring_pct: float = 30.0
    feedwater_c: float = 90.0

    @property
    def heat_per_tonne(self) -> float:
        return steam_heat_gj_per_t(self.pressure_barg, self.temp_c, self.feedwater_c)


@dataclass
class Baseline:
    monthly_steam_t: float
    useful_gj: float               # useful heat per month
    efficiency_pct: float
    source: str = "profile"        # "profile" (dataset assumptions) or "measured" (readings)


def profile_baseline(spec: BoilerSpec) -> Baseline:
    steam_t_h = spec.capacity_tph * spec.load_factor_pct / 100.0
    steam_t = steam_t_h * spec.hours_yr / 12.0
    return Baseline(steam_t, steam_t * spec.heat_per_tonne, spec.efficiency_pct, "profile")


def _qty_label(qty: float, unit: str) -> str:
    return f"{qty / 1000.0:,.1f} t" if unit == "kg" else f"{qty:,.0f} Nm3"


def evaluate(useful_gj: float, base_eff: float, base_mix: dict, mix: dict, fuels: dict) -> dict:
    """Monthly cost / energy / CO2 of one fuel mix delivering `useful_gj` of useful heat."""
    eff = base_eff + sum(s * fuels[c].efficiency_pct for c, s in mix.items()) \
        - sum(s * fuels[c].efficiency_pct for c, s in base_mix.items())
    eff = min(95.0, max(50.0, eff))
    energy_in = useful_gj / (eff / 100.0)
    lines, cost, fossil, bio = [], 0.0, 0.0, 0.0
    for code, share in sorted(mix.items(), key=lambda kv: -kv[1]):
        f = fuels[code]
        gj = energy_in * share
        qty = gj / f.gj_per_unit
        line_cost = qty * f.price_mid
        co2 = gj * f.co2_kg_gj / 1000.0
        cost += line_cost
        if f.is_fossil:
            fossil += co2
        else:
            bio += co2
        lines.append(dict(code=code, name=f.name, unit=f.unit, qty=qty, qty_label=_qty_label(qty, f.unit),
                          gj=gj, share_pct=share * 100, cost=line_cost, co2_t=co2, carbon_class=f.carbon_class))
    return dict(efficiency_pct=eff, energy_in_gj=energy_in, lines=lines, cost=cost,
                fossil_co2_t=fossil, biogenic_co2_t=bio, stack_co2_t=fossil + bio)


def build_mix(base_mix: dict, fuels: dict, bio_code: str | None, pct: float) -> dict:
    """Move `pct`% of total input energy to the chosen biofuel, taking it from fossil fuels first
    (proportionally), and only then from other biomass already in the mix."""
    mix = {c: s for c, s in base_mix.items() if s > 0}
    p = max(0.0, pct) / 100.0
    if p <= 0 or not bio_code:
        return mix
    remaining = p
    fossil = {c: s for c, s in mix.items() if fuels[c].is_fossil}
    f_tot = sum(fossil.values())
    take = min(remaining, f_tot)
    if f_tot > 0:
        for c, s in fossil.items():
            mix[c] = s - take * s / f_tot
    remaining -= take
    if remaining > 1e-9:
        others = {c: s for c, s in mix.items() if not fuels[c].is_fossil and c != bio_code}
        o_tot = sum(others.values())
        take2 = min(remaining, o_tot)
        if o_tot > 0:
            for c, s in others.items():
                mix[c] = s - take2 * s / o_tot
        remaining -= take2
    mix[bio_code] = mix.get(bio_code, 0.0) + p - remaining
    return {c: s for c, s in mix.items() if s > 1e-9}


def compare(base: dict, scn: dict) -> dict:
    fossil_red = (1 - scn["fossil_co2_t"] / base["fossil_co2_t"]) * 100 if base["fossil_co2_t"] > 0 else 0.0
    return dict(
        cost=scn["cost"] - base["cost"],
        cost_pct=(scn["cost"] / base["cost"] - 1) * 100 if base["cost"] else 0.0,
        fossil_reduction_pct=max(0.0, fossil_red),
        fossil_co2_t=scn["fossil_co2_t"] - base["fossil_co2_t"],
        stack_co2_t=scn["stack_co2_t"] - base["stack_co2_t"],
        efficiency_pt=scn["efficiency_pct"] - base["efficiency_pct"],
    )


def needs_retrofit(spec: BoilerSpec, fuel: FuelSpec) -> bool:
    return fuel.form not in FIRING_ACCEPTS.get(spec.firing, set())


def safety_notes(spec: BoilerSpec, fuel: FuelSpec, pct: float, eff_delta_pt: float) -> list:
    notes = []
    if pct > spec.max_cofiring_pct:
        notes.append(dict(level="warn", text=f"Above {spec.max_cofiring_pct:.0f}% co-firing: ask a boiler engineer to confirm "
                                             "the boiler can handle it (assumed screening limit, not an OEM value)."))
    if needs_retrofit(spec, fuel):
        notes.append(dict(level="warn", text=f"{fuel.name} is a {fuel.form} fuel and this boiler is set up as "
                                             f"'{spec.firing.replace('_', ' + ')}'. It needs a burner / fuel-handling retrofit "
                                             "checked with the boiler OEM. Retrofit CAPEX is not included in these numbers."))
    if eff_delta_pt < -3:
        notes.append(dict(level="warn", text=f"Efficiency falls by {abs(eff_delta_pt):.1f} points. Check the fuel trial before committing."))
    if fuel.form == "solid":
        notes.append(dict(level="info", text="Test moisture, ash and GCV on every delivery. Wet fuel lowers heating value and efficiency."))
    if fuel.code == "rice_husk":
        notes.append(dict(level="info", text="Rice husk ash is silica-rich: watch erosion, ash fusion and feeder density."))
    if fuel.code in ("biodiesel", "bio_oil", "biogas"):
        notes.append(dict(level="info", text="Check seals, filters, viscosity/gas quality (H2S, moisture) and storage stability before use."))
    notes.append(dict(level="info", text="Recommendation only. A boiler engineer must approve every change."))
    return notes


def scenario_payload(spec: BoilerSpec, baseline: Baseline, fuels: dict, bio_code: str, pct: float) -> dict:
    base = evaluate(baseline.useful_gj, baseline.efficiency_pct, spec.mix, spec.mix, fuels)
    mix = build_mix(spec.mix, fuels, bio_code, pct)
    scn = evaluate(baseline.useful_gj, baseline.efficiency_pct, spec.mix, mix, fuels)
    delta = compare(base, scn)
    fuel = fuels[bio_code]
    return dict(
        fuel=dict(code=fuel.code, name=fuel.name, form=fuel.form, unit=fuel.unit, carbon_class=fuel.carbon_class),
        pct=pct, base=base, scenario=scn, delta=delta,
        needs_retrofit=needs_retrofit(spec, fuel), within_limit=pct <= spec.max_cofiring_pct,
        max_cofiring_pct=spec.max_cofiring_pct,
        warnings=safety_notes(spec, fuel, pct, delta["efficiency_pt"]),
        baseline_source=baseline.source,
    )


def min_pct_for_reduction(spec, baseline, fuels, bio_code, target_pct, limit=100):
    """Smallest biofuel share (whole %) that reaches a fossil-CO2 reduction target, or None."""
    base = evaluate(baseline.useful_gj, baseline.efficiency_pct, spec.mix, spec.mix, fuels)
    for p in range(1, limit + 1):
        scn = evaluate(baseline.useful_gj, baseline.efficiency_pct, spec.mix, build_mix(spec.mix, fuels, bio_code, p), fuels)
        if compare(base, scn)["fossil_reduction_pct"] >= target_pct:
            return p
    return None


def scheme_status(scheme: dict, reduction_pct: float, needed_pct: int | None, msme_status: str = "unknown") -> dict:
    """Classify a scheme for the current scenario.
    ok     = meets the illustrative threshold used by the dashboard
    near   = reachable with a higher biofuel share (<= 50%)
    verify = relevant, but the schemes PDF defines no universal threshold: check current rules
    no / na = out of reach / not relevant to a fuel switch
    """
    if not scheme["relevant"]:
        return dict(status="na", label="Not aimed at boiler fuel switching")
    if scheme["msme_only"] and msme_status == "large":
        return dict(status="na", label="MSME-only scheme")
    thr = scheme["min_pct"]
    if thr is None:
        if reduction_pct > 0:
            return dict(status="verify", label="Possible fit. No universal threshold, verify current rules")
        return dict(status="no", label="Needs a real fossil CO2 reduction first")
    if reduction_pct >= thr:
        return dict(status="ok", label="Likely eligible (illustrative threshold met)")
    if needed_pct is not None and needed_pct <= 50:
        return dict(status="near", label=f"Raise biofuel to {needed_pct}%")
    return dict(status="no", label="Out of reach for now")


def rank_options(spec: BoilerSpec, baseline: Baseline, fuels: dict, step: int = 5) -> list:
    """Grid-search biofuel x share within the boiler's co-firing limit and score every option.
    Score = 50% cost saving + 50% fossil-CO2 reduction, minus penalties for efficiency loss and retrofits."""
    base = evaluate(baseline.useful_gj, baseline.efficiency_pct, spec.mix, spec.mix, fuels)
    out = []
    for f in fuels.values():
        if not f.candidate:
            continue
        retro = needs_retrofit(spec, f)
        for pct in range(step, int(spec.max_cofiring_pct) + 1, step):
            scn = evaluate(baseline.useful_gj, baseline.efficiency_pct, spec.mix, build_mix(spec.mix, fuels, f.code, pct), fuels)
            d = compare(base, scn)
            if d["fossil_reduction_pct"] <= 0.5:
                continue
            saving = max(-0.5, min(0.5, -d["cost"] / base["cost"])) if base["cost"] else 0.0
            score = 0.5 * saving * 2 * 0.5 + 0.5 * d["fossil_reduction_pct"] / 100.0 \
                - max(0.0, -d["efficiency_pt"] - 1.0) * 0.05 - (0.25 if retro else 0.0)
            out.append(dict(fuel_code=f.code, fuel_name=f.name, pct=pct, needs_retrofit=retro, score=score, delta=d,
                            efficiency_pct=scn["efficiency_pct"], cost=scn["cost"]))
    out.sort(key=lambda o: -o["score"])
    return out


def best_options(options: list) -> dict:
    """Best drop-in option (no retrofit) and best overall option that needs a retrofit."""
    drop_in = next((o for o in options if not o["needs_retrofit"]), None)
    retro = next((o for o in options if o["needs_retrofit"]), None)
    return dict(drop_in=drop_in, retrofit=retro)


def lakh(n: float) -> str:
    return f"Rs {abs(n) / 1e5:,.1f} lakh"


def advice_text(spec: BoilerSpec, fuels: dict, opt: dict) -> str:
    fossil = " + ".join(fuels[c].name for c in spec.mix if fuels[c].is_fossil) or "the current fuel"
    d = opt["delta"]
    money = f"save about {lakh(d['cost'])} a month" if d["cost"] <= 0 else f"cost about {lakh(d['cost'])} more a month"
    text = (f"Replace {opt['pct']}% of the energy from {fossil} with {opt['fuel_name']}: {money} and "
            f"{d['fossil_reduction_pct']:.0f}% less fossil CO2.")
    if opt["needs_retrofit"]:
        text += " This needs a burner / fuel-handling retrofit first."
    return text + " A boiler engineer must approve before any change."
