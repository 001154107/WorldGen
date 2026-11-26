"""Lightweight stdlib HTTP server for Path A Prototype v0.1."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from typing import Any

from solvers.causal import CausalSolver
from solvers.persistence import DeltaLedger
from solvers.terrain import TerrainState

ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "static"
DEFAULT_IR = ROOT_DIR / "data" / "riverland_feudal_valley.json"


class PrototypeApp:
    def __init__(self, ir_path: Path = DEFAULT_IR) -> None:
        self.terrain = TerrainState()
        self.causal = CausalSolver(ir_path)
        self.ledger = DeltaLedger()
        self.ai_direction_g: float = 0.5
        self.last_telemetry: dict[str, Any] = self.causal.solve(
            self.ai_direction_g, moisture_grid=self.terrain.moisture
        )

    def run_solve(self, data: dict[str, Any]) -> dict[str, Any]:
        g = float(data.get("ai_direction_g", self.ai_direction_g))
        self.ai_direction_g = max(0.0, min(1.0, g))
        river_pts = [tuple(p) for p in data.get("river_points", [])]
        elev_pins = list(data.get("elev_pins", []))
        city_pins = list(data.get("pins", []))
        allow_l0 = bool(data.get("allow_l0_mutation", True))
        allow_anom = bool(data.get("allow_anomalies", True))

        # 1. Run terrain warp for river/elevation pins
        t_stats = self.terrain.apply_river_and_pins(
            river_pts, elev_pins, self.ai_direction_g
        )
        # 2. Run discrete causal solver + escalation ladder
        c_stats = self.causal.solve(
            self.ai_direction_g,
            pins=city_pins,
            moisture_grid=self.terrain.moisture,
            cell_size_m=self.terrain.cfg.cell_size_m,
            allow_l0_mutation=allow_l0,
            allow_anomalies=allow_anom,
        )
        # 3. If escalation injected aquifer oases, re-apply moisture halo
        if c_stats.get("aquifer_oases"):
            t_stats = self.terrain.apply_river_and_pins(
                river_pts,
                elev_pins,
                self.ai_direction_g,
                aquifer_oases=c_stats["aquifer_oases"],
            )

        self.last_telemetry = {**c_stats, **t_stats}
        return self.get_state_payload()

    def get_state_payload(self) -> dict[str, Any]:
        return {
            "grid_n": self.terrain.cfg.grid_n,
            "cell_size_m": self.terrain.cfg.cell_size_m,
            "ai_direction_g": self.ai_direction_g,
            "elev": np.round(self.terrain.elev_warped, 2).tolist(),
            "delta_h": np.round(self.terrain.delta_h, 2).tolist(),
            "moisture": np.round(self.terrain.moisture, 1).tolist(),
            "river_mask": self.terrain.river_mask.tolist(),
            "aquifer_mask": np.round(self.terrain.aquifer_mask, 3).tolist(),
            "telemetry": self.last_telemetry,
            "persistence": self.ledger.get_snapshot(),
        }


import numpy as np  # noqa: E402


class PrototypeHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, app: PrototypeApp, **kwargs: Any) -> None:
        self.app = app
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/state":
            self._send_json(200, self.app.get_state_payload())
            return
        if self.path == "/":
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        data = json.loads(raw.decode("utf-8"))

        if self.path == "/api/reset":
            seed = int(data.get("seed", 42))
            self.app.terrain.reset(seed)
            self.app.ledger.reset()
            self.app.last_telemetry = self.app.causal.solve(
                self.app.ai_direction_g, moisture_grid=self.app.terrain.moisture
            )
            self._send_json(200, self.app.get_state_payload())
            return

        if self.path == "/api/solve":
            payload = self.app.run_solve(data)
            self._send_json(200, payload)
            return

        if self.path == "/api/persistence":
            action = data.get("action", "")
            if action == "steal_bow":
                self.app.ledger.trigger_steal_bow()
            elif action == "abandon_camp":
                self.app.ledger.trigger_abandon_camp()
            elif action == "visit_camp":
                self.app.ledger.visit_camp_anchor_reset()
            elif action == "burn_farm":
                self.app.ledger.trigger_burn_farm(64)
            elif action == "drop_rocks":
                self.app.ledger.trigger_drop_rocks(10000)
            elif action == "advance_time":
                self.app.ledger.advance_time(float(data.get("delta_hours", 0.0)))
            self._send_json(200, self.app.get_state_payload())
            return

        self._send_json(404, {"error": f"Unknown endpoint: {self.path}"})


def main() -> None:
    parser = argparse.ArgumentParser(description="WorldGen Path A Prototype Server")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    app = PrototypeApp()
    handler = partial(PrototypeHandler, app=app)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"WorldGen Path A Inspector running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
