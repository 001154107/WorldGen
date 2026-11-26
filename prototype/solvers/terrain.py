"""Continuous terrain & hydrology solver (Path A Prototype v0.1).

Implements:
  - Coarse 129x129 (100 m/cell) deterministic terrain & moisture baseline
  - Tree-ordered Weighted Pool Adjacent Violators Algorithm (PAVA) for
    monotonic river-profile repair in O(|V| log |V|)
  - 2D Screened Poisson surface blending via scipy.sparse.linalg.spsolve
  - Moisture halo diffusion for rivers and escalation-injected aquifers
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import heapq
import time
from typing import Sequence
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve


@dataclass
class TerrainConfig:
    grid_n: int = 129
    cell_size_m: float = 100.0
    screen_length_m: float = 1200.0
    pava_min_slope: float = 0.002


def tree_pava_river_repair(
    parent: Sequence[int],
    z: Sequence[float],
    w: Sequence[float],
    ds: Sequence[float],
    eps_min: float = 0.002,
) -> np.ndarray:
    """Solve tree-ordered weighted isotonic regression (Pardalos & Xue 1999).

    Minimizes sum_u w[u] * (h[u] - z[u])^2
    subject to h[u] - h[parent[u]] >= eps_min * ds[u] for all u != root.
    """
    n = len(parent)
    if n == 0:
        return np.array([], dtype=np.float64)
    if n == 1:
        return np.array([float(z[0])], dtype=np.float64)

    children: list[list[int]] = [[] for _ in range(n)]
    root = -1
    for u, p in enumerate(parent):
        if p < 0:
            root = u
        else:
            children[p].append(u)
    if root < 0:
        raise ValueError("Tree must have a root node with parent == -1")

    # BFS from root to compute cumulative minimum required drop d[u]
    order: list[int] = []
    d = np.zeros(n, dtype=np.float64)
    q = deque([root])
    while q:
        u = q.popleft()
        order.append(u)
        for c in children[u]:
            d[c] = d[u] + eps_min * float(ds[c])
            q.append(c)

    y = np.asarray(z, dtype=np.float64) - d
    weights = np.asarray(w, dtype=np.float64)

    # Min-heap per node storing [mean_y, min_node_id, W, WY, nodes_list]
    heaps: list[list[list]] = [[] for _ in range(n)]
    for u in reversed(order):
        if children[u]:
            # Small-to-large merge: start from largest child heap
            c_star = max(children[u], key=lambda c: len(heaps[c]))
            h_cur = heaps[c_star]
            heaps[c_star] = []
            for c in children[u]:
                if c != c_star:
                    for blk in heaps[c]:
                        heapq.heappush(h_cur, blk)
                    heaps[c] = []
        else:
            h_cur = []

        blk_w = float(weights[u])
        blk_wy = blk_w * float(y[u])
        blk_nodes = [u]
        min_id = u

        while h_cur and (h_cur[0][0] < (blk_wy / blk_w)):
            top = heapq.heappop(h_cur)
            blk_w += top[2]
            blk_wy += top[3]
            blk_nodes.extend(top[4])
            if top[1] < min_id:
                min_id = top[1]

        heapq.heappush(h_cur, [blk_wy / blk_w, min_id, blk_w, blk_wy, blk_nodes])
        heaps[u] = h_cur

    h_out = np.zeros(n, dtype=np.float64)
    for blk in heaps[root]:
        mean_x = blk[3] / blk[2]
        for u in blk[4]:
            h_out[u] = mean_x + d[u]
    return h_out


def solve_screened_poisson(
    grid_n: int,
    cell_size_m: float,
    screen_length_m: float,
    pin_targets: dict[tuple[int, int], tuple[float, float]],
    ai_direction_g: float,
) -> tuple[np.ndarray, float]:
    """Solve 2D Screened Poisson (lambda_d I - nabla^2) delta_H = 0.

    pin_targets maps (gx, gy) -> (target_delta_h, opacity_omega).
    At ai_direction_g >= 1.0, pins are exact Dirichlet locks.
    For 0 < g < 1.0, pins add Robin diagonal penalty w_user(g) * omega.
    """
    n_cells = grid_n * grid_n
    if not pin_targets or ai_direction_g <= 0.0:
        return np.zeros((grid_n, grid_n), dtype=np.float64), 0.0

    dx = cell_size_m
    lambda_d_dx2 = (dx * dx) / (screen_length_m * screen_length_m)
    is_dirichlet = ai_direction_g >= 1.0 - 1e-6
    w_user = float("inf") if is_dirichlet else (ai_direction_g / (1.0 - ai_direction_g)) ** 2

    rows: list[int] = []
    cols: list[int] = []
    vals: list[float] = []
    rhs = np.zeros(n_cells, dtype=np.float64)

    for gy in range(grid_n):
        for gx in range(grid_n):
            idx = gy * grid_n + gx
            pin = pin_targets.get((gx, gy))

            if pin is not None and is_dirichlet:
                rows.append(idx)
                cols.append(idx)
                vals.append(1.0)
                rhs[idx] = pin[0]
                continue

            deg = 0
            for nx, ny in ((gx - 1, gy), (gx + 1, gy), (gx, gy - 1), (gx, gy + 1)):
                if 0 <= nx < grid_n and 0 <= ny < grid_n:
                    deg += 1
                    n_idx = ny * grid_n + nx
                    rows.append(idx)
                    cols.append(n_idx)
                    vals.append(-1.0)

            diag = lambda_d_dx2 + float(deg)
            if pin is not None:
                target_dh, omega = pin
                w_robin = w_user * omega
                diag += w_robin
                rhs[idx] = w_robin * target_dh

            rows.append(idx)
            cols.append(idx)
            vals.append(diag)

    mat = sparse.csc_matrix((vals, (rows, cols)), shape=(n_cells, n_cells))
    sol = spsolve(mat, rhs)
    b_norm = float(np.linalg.norm(rhs))
    rel_res = float(np.linalg.norm(mat @ sol - rhs) / max(b_norm, 1e-12))
    return sol.reshape((grid_n, grid_n)), rel_res


@dataclass
class TerrainState:
    cfg: TerrainConfig = field(default_factory=TerrainConfig)
    seed: int = 42
    elev_orig: np.ndarray = field(init=False)
    elev_warped: np.ndarray = field(init=False)
    delta_h: np.ndarray = field(init=False)
    moisture_orig: np.ndarray = field(init=False)
    moisture: np.ndarray = field(init=False)
    river_mask: np.ndarray = field(init=False)
    aquifer_mask: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        self.reset(self.seed)

    def reset(self, seed: int = 42) -> None:
        self.seed = seed
        n = self.cfg.grid_n
        y, x = np.mgrid[0:n, 0:n].astype(np.float64) / float(n - 1)
        # Deterministic synthetic 440 m ridge + gentle valley + arid east basin
        ridge = 440.0 * np.exp(-((x - 0.5) ** 2) / 0.018) * (0.65 + 0.35 * np.sin(y * np.pi))
        slope = 120.0 * (1.0 - x) + 35.0 * np.sin(3.0 * np.pi * x) * np.cos(2.0 * np.pi * y)
        self.elev_orig = np.maximum(0.0, ridge + slope)
        self.elev_warped = self.elev_orig.copy()
        self.delta_h = np.zeros_like(self.elev_orig)
        # West-to-east rain shadow: humid west (~950 mm/yr), arid east (~40-150 mm/yr)
        self.moisture_orig = np.clip(
            950.0 * np.exp(-2.8 * x) + 80.0 * np.sin(y * np.pi), 35.0, 1600.0
        )
        self.moisture = self.moisture_orig.copy()
        self.river_mask = np.zeros((n, n), dtype=np.float64)
        self.aquifer_mask = np.zeros((n, n), dtype=np.float64)

    def _rasterize_polyline(self, points: list[tuple[int, int]]) -> list[tuple[int, int]]:
        """Bresenham-style 8-connected rasterization preserving ordered flow."""
        if len(points) <= 1:
            return list(points)
        dense: list[tuple[int, int]] = []
        for i in range(len(points) - 1):
            x0, y0 = points[i]
            x1, y1 = points[i + 1]
            steps = max(abs(x1 - x0), abs(y1 - y0), 1)
            for s in range(steps):
                gx = int(round(x0 + (x1 - x0) * (s / steps)))
                gy = int(round(y0 + (y1 - y0) * (s / steps)))
                if not dense or dense[-1] != (gx, gy):
                    dense.append((gx, gy))
        if not dense or dense[-1] != points[-1]:
            dense.append(points[-1])
        return dense

    def apply_river_and_pins(
        self,
        river_points: list[tuple[int, int]],
        elev_pins: list[dict],
        ai_direction_g: float,
        aquifer_oases: list[tuple[int, int, float]] | None = None,
    ) -> dict:
        """Run Tree-PAVA river repair + 2D Screened Poisson warp + moisture halos."""
        t0 = time.perf_counter()
        n = self.cfg.grid_n
        self.river_mask.fill(0.0)
        self.aquifer_mask.fill(0.0)
        pin_targets: dict[tuple[int, int], tuple[float, float]] = {}

        pava_max_carve_m = 0.0
        pava_monotonic_ok = True
        dense_river: list[tuple[int, int]] = []

        if len(river_points) >= 2:
            dense_river = [
                (max(0, min(n - 1, gx)), max(0, min(n - 1, gy)))
                for gx, gy in self._rasterize_polyline(river_points)
            ]
            m = len(dense_river)
            parent = [i + 1 if i < m - 1 else -1 for i in range(m)]
            z = [float(self.elev_orig[gy, gx]) for gx, gy in dense_river]
            w = [1.0] * m
            w[0] = 100.0
            w[-1] = 100.0
            ds = [0.0] * m
            for i in range(m - 1):
                dx_c = dense_river[i][0] - dense_river[i + 1][0]
                dy_c = dense_river[i][1] - dense_river[i + 1][1]
                ds[i] = float(np.hypot(dx_c, dy_c) * self.cfg.cell_size_m)

            h_repaired = tree_pava_river_repair(
                parent=parent, z=z, w=w, ds=ds, eps_min=self.cfg.pava_min_slope
            )
            for i in range(m - 1):
                if h_repaired[i] - h_repaired[i + 1] < self.cfg.pava_min_slope * ds[i] - 1e-6:
                    pava_monotonic_ok = False

            for i, (gx, gy) in enumerate(dense_river):
                self.river_mask[gy, gx] = 1.0
                dh = float(h_repaired[i] - z[i])
                pava_max_carve_m = max(pava_max_carve_m, max(0.0, -dh))
                pin_targets[(gx, gy)] = (dh, 1.0)

        for ep in elev_pins:
            gx = max(0, min(n - 1, int(ep["x"])))
            gy = max(0, min(n - 1, int(ep["y"])))
            target_elev = float(ep.get("target_elev_m", self.elev_orig[gy, gx] + 150.0))
            dh = target_elev - float(self.elev_orig[gy, gx])
            pin_targets[(gx, gy)] = (dh, float(ep.get("opacity", 1.0)))

        delta_h, rel_res = solve_screened_poisson(
            grid_n=n,
            cell_size_m=self.cfg.cell_size_m,
            screen_length_m=self.cfg.screen_length_m,
            pin_targets=pin_targets,
            ai_direction_g=ai_direction_g,
        )

        self.delta_h = delta_h
        self.elev_warped = np.maximum(0.0, self.elev_orig + delta_h)

        # Update moisture with river & aquifer oasis halos
        self.moisture = self.moisture_orig.copy()
        if dense_river:
            yy, xx = np.mgrid[0:n, 0:n]
            for gx, gy in dense_river[::2]:
                dist2 = (xx - gx) ** 2 + (yy - gy) ** 2
                self.moisture += 420.0 * np.exp(-dist2 / 18.0) * min(1.0, ai_direction_g + 0.25)

        if aquifer_oases:
            yy, xx = np.mgrid[0:n, 0:n]
            for ox, oy, radius_m in aquifer_oases:
                r_cells = max(2.0, radius_m / self.cfg.cell_size_m)
                dist2 = (xx - ox) ** 2 + (yy - oy) ** 2
                halo = np.exp(-dist2 / (0.35 * r_cells * r_cells))
                self.moisture += 650.0 * halo
                self.aquifer_mask = np.maximum(self.aquifer_mask, halo)

        self.moisture = np.clip(self.moisture, 0.0, 2200.0)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        return {
            "terrain_solve_ms": round(elapsed_ms, 2),
            "pin_count": len(pin_targets),
            "river_cells": len(dense_river),
            "pava_max_carve_m": round(pava_max_carve_m, 2),
            "pava_monotonic_ok": pava_monotonic_ok,
            "pde_rel_residual": float(f"{rel_res:.2e}"),
        }

    def apply_river_spline(self, points: list[tuple[int, int]], ai_direction_g: float) -> dict:
        """Convenience wrapper for river-only solves."""
        return self.apply_river_and_pins(points, [], ai_direction_g)
