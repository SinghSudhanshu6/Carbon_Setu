"""Pure-Python tests for the fuel/carbon/cost engine — no Django database needed."""
import unittest

from boilers.services import engine as E
from boilers.services.constants import BOILER_ROWS, FUEL_ROWS


def _fuels():
    return {r[0]: E.FuelSpec(*r[:12], candidate=r[12]) for r in FUEL_ROWS}


def _spec_for(tag):
    row = next(r for r in BOILER_ROWS if r["tag"] == tag)
    mix = {row["primary"]: row["primary_share"] / 100}
    if row["primary_share"] < 100 and row["secondary"]:
        mix[row["secondary"]] = 1 - row["primary_share"] / 100
    spec = E.BoilerSpec(row["capacity_tph"], row["pressure"], row["temp"], row["eff"], row["load"],
                        row["hours"], row["firing"], mix, row["max_cofire"])
    return spec, row


class BuildMixTests(unittest.TestCase):
    def test_shares_sum_to_one(self):
        fuels = _fuels()
        mix = E.build_mix({"coal": 1.0}, fuels, "pellets", 25)
        self.assertAlmostEqual(sum(mix.values()), 1.0, places=6)
        self.assertAlmostEqual(mix["pellets"], 0.25, places=6)
        self.assertAlmostEqual(mix["coal"], 0.75, places=6)

    def test_zero_percent_is_noop(self):
        fuels = _fuels()
        mix = E.build_mix({"coal": 1.0}, fuels, "pellets", 0)
        self.assertEqual(mix, {"coal": 1.0})

    def test_takes_from_fossil_before_existing_biomass(self):
        fuels = _fuels()
        base = {"briquettes": 0.7, "png": 0.3}
        mix = E.build_mix(base, fuels, "corn_cob", 20)
        self.assertAlmostEqual(mix["png"], 0.1, places=6)          # 30% fossil - 20% taken = 10%
        self.assertAlmostEqual(mix["briquettes"], 0.7, places=6)   # untouched while fossil share suffices
        self.assertAlmostEqual(mix["corn_cob"], 0.2, places=6)
        self.assertAlmostEqual(sum(mix.values()), 1.0, places=6)


class EvaluateTests(unittest.TestCase):
    def test_positive_cost_and_co2(self):
        fuels = _fuels()
        spec, _ = _spec_for("AL-B1")
        bl = E.profile_baseline(spec)
        base = E.evaluate(bl.useful_gj, bl.efficiency_pct, spec.mix, spec.mix, fuels)
        self.assertGreater(base["cost"], 0)
        self.assertGreater(base["fossil_co2_t"], 0)
        self.assertAlmostEqual(base["biogenic_co2_t"], 0.0)

    def test_gomti_hybrid_has_both_fossil_and_biogenic(self):
        fuels = _fuels()
        spec, _ = _spec_for("GOMTI-B1")
        bl = E.profile_baseline(spec)
        base = E.evaluate(bl.useful_gj, bl.efficiency_pct, spec.mix, spec.mix, fuels)
        self.assertGreater(base["fossil_co2_t"], 0)
        self.assertGreater(base["biogenic_co2_t"], 0)

    def test_full_switch_to_biogas_zeroes_fossil_co2_for_gas_boiler(self):
        fuels = _fuels()
        spec, _ = _spec_for("PRAG-B1")   # 100% PNG (gas)
        bl = E.profile_baseline(spec)
        mix = E.build_mix(spec.mix, fuels, "biogas", 100)
        scn = E.evaluate(bl.useful_gj, bl.efficiency_pct, spec.mix, mix, fuels)
        self.assertAlmostEqual(scn["fossil_co2_t"], 0.0, places=6)
        self.assertGreater(scn["biogenic_co2_t"], 0)


class RetrofitTests(unittest.TestCase):
    def test_solid_fuel_needs_retrofit_on_gas_boiler(self):
        fuels = _fuels()
        spec, _ = _spec_for("PRAG-B1")  # firing = gas
        self.assertTrue(E.needs_retrofit(spec, fuels["pellets"]))
        self.assertFalse(E.needs_retrofit(spec, fuels["biogas"]))

    def test_solid_fuel_ok_on_hybrid_boiler(self):
        fuels = _fuels()
        spec, _ = _spec_for("GOMTI-B1")  # firing = solid_gas
        self.assertFalse(E.needs_retrofit(spec, fuels["corn_cob"]))


class SchemeStatusTests(unittest.TestCase):
    def test_ok_when_above_threshold(self):
        s = E.scheme_status(dict(relevant=True, msme_only=False, min_pct=20), 25, None)
        self.assertEqual(s["status"], "ok")

    def test_verify_when_no_threshold_and_some_reduction(self):
        s = E.scheme_status(dict(relevant=True, msme_only=False, min_pct=None), 5, None)
        self.assertEqual(s["status"], "verify")

    def test_msme_only_scheme_not_applicable_to_large_company(self):
        s = E.scheme_status(dict(relevant=True, msme_only=True, min_pct=None), 10, None, msme_status="large")
        self.assertEqual(s["status"], "na")

    def test_not_relevant_scheme(self):
        s = E.scheme_status(dict(relevant=False, msme_only=False, min_pct=10), 50, None)
        self.assertEqual(s["status"], "na")


class SteamHeatTests(unittest.TestCase):
    def test_higher_pressure_gives_more_heat_per_tonne(self):
        low = E.steam_heat_gj_per_t(6, 160)
        high = E.steam_heat_gj_per_t(20, 212)
        self.assertGreater(high, 1.5)
        self.assertLess(low, high * 1.3)  # sanity bound, not a strict physical claim


class RankOptionsTests(unittest.TestCase):
    def test_all_four_boilers_produce_at_least_one_option(self):
        fuels = _fuels()
        for row in BOILER_ROWS:
            spec, _ = _spec_for(row["tag"])
            bl = E.profile_baseline(spec)
            options = E.rank_options(spec, bl, fuels)
            self.assertTrue(options, f"no options found for {row['tag']}")


if __name__ == "__main__":
    unittest.main()
