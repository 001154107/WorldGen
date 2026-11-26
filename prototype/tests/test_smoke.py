"""Smoke and adversarial fixture tests for Path A Prototype v0.1."""

from pathlib import Path
import sys
import unittest
import numpy as np

PROTOTYPE_DIR = Path(__file__).resolve().parents[1]
if str(PROTOTYPE_DIR) not in sys.path:
    sys.path.insert(0, str(PROTOTYPE_DIR))

from server import PrototypeApp  # noqa: E402
from solvers.causal import CausalSolver  # noqa: E402
from solvers.persistence import DeltaLedger  # noqa: E402
from solvers.terrain import TerrainState  # noqa: E402


class PrototypeV01Tests(unittest.TestCase):
    def test_riverland_ir_spectral_radius(self) -> None:
        ir_path = PROTOTYPE_DIR / "data" / "riverland_feudal_valley.json"
        solver = CausalSolver(ir_path)
        rho = solver.compute_mooij_kappen_spectral_radius()
        self.assertEqual(len(solver.entities), 10)
        self.assertEqual(len(solver.links), 17)
        self.assertLess(rho, 0.95)
        self.assertAlmostEqual(rho, 0.5861, places=3)

    def test_uphill_river_pava_and_screened_poisson(self) -> None:
        terrain = TerrainState()
        stats = terrain.apply_river_spline([(20, 64), (64, 64), (108, 64)], ai_direction_g=1.0)
        self.assertTrue(stats["pava_monotonic_ok"])
        self.assertGreater(stats["pava_max_carve_m"], 100.0)
        self.assertLess(stats["pde_rel_residual"], 1e-6)
        # Discrete Maximum Principle: 0.00 m ringing overshoot beyond pinned values
        self.assertGreaterEqual(float(np.min(terrain.delta_h)), -stats["pava_max_carve_m"] - 1e-3)
        self.assertLessEqual(float(np.max(terrain.delta_h)), float(np.max(terrain.delta_h * terrain.river_mask)) + 1e-6)

    def test_desert_metropolis_escalation_and_hotspot(self) -> None:
        app = PrototypeApp()
        # 1. With L0 escalation allowed -> Rank 1 Aquifer Oasis resolves deficit
        payload = app.run_solve({
            "ai_direction_g": 1.0,
            "pins": [{"kind": "settlement_pin", "entity": "lake_city", "pop": 40000, "x": 106, "y": 64}],
            "allow_l0_mutation": True,
            "allow_anomalies": True,
        })
        tel = payload["telemetry"]
        self.assertEqual(tel["status"], "converged")
        self.assertEqual(tel["hotspots"], [])
        self.assertTrue(any(e["kind"] == "inject_aquifer_oasis" for e in tel["escalations"]))
        self.assertGreater(payload["moisture"][64][106], 400.0)

        # 2. With L0 blocked but L2 allowed -> Rank 2 Mineral Trade Route resolves deficit
        app2 = PrototypeApp()
        payload2 = app2.run_solve({
            "ai_direction_g": 1.0,
            "pins": [{"kind": "settlement_pin", "entity": "lake_city", "pop": 40000, "x": 106, "y": 64}],
            "allow_l0_mutation": False,
            "allow_anomalies": False,
        })
        self.assertEqual(payload2["telemetry"]["status"], "converged")
        self.assertTrue(any(e["kind"] == "inject_mineral_trade_route" for e in payload2["telemetry"]["escalations"]))

        # 3. With all escalation tiers blocked -> clean UNRESOLVED_HOTSPOT
        app3 = PrototypeApp()
        c_res = app3.causal.solve(
            1.0,
            pins=[{"kind": "settlement_pin", "entity": "lake_city", "pop": 40000, "x": 106, "y": 64}],
            moisture_grid=app3.terrain.moisture,
            allow_l0_mutation=False,
            allow_l2_escalation=False,
            allow_anomalies=False,
        )
        self.assertEqual(c_res["status"], "unresolved_hotspot")
        self.assertEqual(len(c_res["hotspots"]), 1)
        self.assertEqual(c_res["hotspots"][0]["commodity_id"], "fresh_water")

    def test_determinism_across_independent_runs(self) -> None:
        req = {
            "ai_direction_g": 0.75,
            "river_points": [(20, 64), (64, 64), (108, 64)],
            "pins": [{"kind": "settlement_pin", "entity": "lake_city", "pop": 40000, "x": 106, "y": 64}],
        }
        p1 = PrototypeApp().run_solve(req)
        p2 = PrototypeApp().run_solve(req)
        self.assertEqual(p1["elev"], p2["elev"])
        self.assertEqual(p1["moisture"], p2["moisture"])
        self.assertEqual(p1["telemetry"]["beliefs"], p2["telemetry"]["beliefs"])

    def test_v02_steal_bow_resolution_and_zero_bytes(self) -> None:
        ledger = DeltaLedger()
        ledger.trigger_steal_bow()
        self.assertEqual(len(ledger.deltas), 1)
        ledger.advance_time(27.0)  # > 26.63h expiry
        self.assertEqual(len(ledger.deltas), 0)
        self.assertEqual(ledger.town_ledger["timber"], 23.0)
        self.assertEqual(ledger.town_ledger["forged_tools"], 11.0)
        self.assertEqual(ledger.get_snapshot()["sqlite_wal_bytes"], 0)

    def test_v02_abandon_camp_anchor_reset_and_loot_migration(self) -> None:
        ledger = DeltaLedger()
        ledger.trigger_abandon_camp()
        ledger.advance_time(72.0)
        self.assertEqual(len(ledger.deltas), 1)
        ledger.visit_camp_anchor_reset()
        ledger.advance_time(55.0)  # 127h total — still alive due to anchor reset!
        self.assertEqual(len(ledger.deltas), 1)
        ledger.advance_time(100.0)
        self.assertEqual(len(ledger.deltas), 0)
        self.assertEqual(ledger.town_ledger["trader_stock_value"], 45.0)

    def test_v02_burn_farm_l4_to_l3_compression(self) -> None:
        ledger = DeltaLedger()
        res = ledger.trigger_burn_farm(64)
        self.assertEqual(res["compressed_lots"], 1)
        self.assertEqual(len(ledger.deltas), 0)
        self.assertEqual(len(ledger.l3_lot_flags), 1)
        self.assertEqual(ledger.l3_lot_flags["farm_lot_0"]["state"], "REGROWING")
        self.assertEqual(ledger.get_snapshot()["sqlite_wal_bytes"], 32)

    def test_v02_ten_thousand_rocks_bounded_ring(self) -> None:
        ledger = DeltaLedger()
        ledger.trigger_drop_rocks(10000)
        snap = ledger.get_snapshot()
        self.assertEqual(snap["clutter_total_dropped"], 10000)
        self.assertEqual(snap["clutter_ring_entries"], 256)
        self.assertEqual(snap["clutter_ring_bytes"], 8192)
        self.assertEqual(snap["sqlite_wal_bytes"], 0)


if __name__ == "__main__":
    unittest.main()
