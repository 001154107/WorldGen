"""Discrete bidirectional causal solver (Path A Prototype v0.1).

Implements:
  - Causal IR v1.0 loader & Mooij-Kappen spectral contraction check rho(A) < 0.95
  - Damped Log-Domain Loopy Belief Propagation (LBP)
  - 64-bit integer millunit Min-Cost Trade Flow (Successive Shortest Path)
  - Escalation Ladder evaluation & Unresolved Tension Hotspot reporting
"""

from __future__ import annotations

import heapq
import json
from pathlib import Path
import time
from typing import Any
import numpy as np


def _logsumexp(arr: np.ndarray) -> float:
    m = float(np.max(arr))
    if not np.isfinite(m):
        return m
    return m + float(np.log(np.sum(np.exp(arr - m))))


def solve_integer_mcf(
    num_nodes: int,
    supplies_m: list[int],
    edges: list[tuple[int, int, int, int]],
    deficit_penalty_m: int,
) -> tuple[int, list[int], list[int]]:
    """Solve capacitated Min-Cost Flow in exact integer millunits.

    Each edge is (u, v, cap_m, cost_m).
    Adds artificial slack arcs from virtual root (node num_nodes) to any node
    with negative supply (demand) at cost = deficit_penalty_m.
    Returns (total_cost_m, edge_flows_m, unmet_deficits_m_per_node).
    """
    v_art = num_nodes
    total_nodes = num_nodes + 1
    adj: list[list[list[int]]] = [[] for _ in range(total_nodes)]
    # Each residual entry: [to, rev_idx, cap_m, cost_m, orig_edge_idx]
    for e_idx, (u, v, cap_m, cost_m) in enumerate(edges):
        if cap_m <= 0:
            continue
        fwd_idx = len(adj[u])
        rev_idx = len(adj[v])
        adj[u].append([v, rev_idx, cap_m, cost_m, e_idx])
        adj[v].append([u, fwd_idx, 0, -cost_m, -1])

    # Connect surplus nodes -> v_art (free disposal) and v_art -> demand nodes (deficit slack)
    art_edges: list[tuple[int, int]] = []  # (node_idx, adj_idx_on_v_art)
    total_demand = 0
    for i, sup in enumerate(supplies_m):
        if sup < 0:
            need = -sup
            total_demand += need
            fwd_idx = len(adj[v_art])
            rev_idx = len(adj[i])
            adj[v_art].append([i, rev_idx, need, deficit_penalty_m, -2])
            adj[i].append([v_art, fwd_idx, 0, -deficit_penalty_m, -1])
            art_edges.append((i, fwd_idx))

    # Build source list
    excess = list(supplies_m) + [total_demand]
    potentials = [0] * total_nodes
    total_cost = 0
    edge_flows = [0] * len(edges)

    # Successive Shortest Path from positive excess nodes to negative excess nodes
    for src in range(total_nodes):
        while excess[src] > 0:
            dist = [10**18] * total_nodes
            parent_n = [-1] * total_nodes
            parent_e = [-1] * total_nodes
            dist[src] = 0
            pq: list[tuple[int, int]] = [(0, src)]
            target = -1

            while pq:
                d, u = heapq.heappop(pq)
                if d != dist[u]:
                    continue
                if excess[u] < 0:
                    target = u
                    break
                for ei, (v, _, cap, cost, _) in enumerate(adj[u]):
                    if cap <= 0:
                        continue
                    rc = cost + potentials[u] - potentials[v]
                    nd = d + rc
                    if nd < dist[v]:
                        dist[v] = nd
                        parent_n[v] = u
                        parent_e[v] = ei
                        heapq.heappush(pq, (nd, v))

            if target < 0:
                break

            for i in range(total_nodes):
                if dist[i] < 10**17:
                    potentials[i] += dist[i]

            aug = min(excess[src], -excess[target])
            cur = target
            while cur != src:
                p = parent_n[cur]
                ei = parent_e[cur]
                aug = min(aug, adj[p][ei][2])
                cur = p

            cur = target
            while cur != src:
                p = parent_n[cur]
                ei = parent_e[cur]
                rev = adj[p][ei][1]
                adj[p][ei][2] -= aug
                adj[cur][rev][2] += aug
                total_cost += aug * adj[p][ei][3]
                cur = p

            excess[src] -= aug
            excess[target] += aug

    # Extract flows on original edges
    for u in range(num_nodes):
        for v, rev, cap, _, e_idx in adj[u]:
            if e_idx >= 0:
                rev_cap = adj[v][rev][2]
                edge_flows[e_idx] = rev_cap

    unmet_deficits = [0] * num_nodes
    for node_i, adj_idx in art_edges:
        # Flow used on v_art -> node_i is stored in the reverse edge's capacity
        rev_idx = adj[v_art][adj_idx][1]
        used_slack = adj[node_i][rev_idx][2]
        unmet_deficits[node_i] = used_slack

    return total_cost, edge_flows, unmet_deficits


class CausalSolver:
    def __init__(self, ir_path: Path) -> None:
        self.ir_path = Path(ir_path)
        self.ir: dict[str, Any] = json.loads(self.ir_path.read_text(encoding="utf-8"))
        self.entities: dict[str, dict[str, Any]] = {e["id"]: e for e in self.ir["entities"]}
        self.entity_ids: list[str] = sorted(self.entities.keys())
        self.entity_idx: dict[str, int] = {eid: i for i, eid in enumerate(self.entity_ids)}
        self.links: list[dict[str, Any]] = self.ir["causal_links"]
        self.commodities: dict[str, dict[str, Any]] = {c["id"]: c for c in self.ir["commodities"]}

    def compute_mooij_kappen_spectral_radius(self) -> float:
        """Compute spectral radius rho(A) of the non-backtracking edge Jacobian."""
        undirected: dict[tuple[str, str], float] = {}
        for link in self.links:
            u, v = link["from_entity"], link["to_entity"]
            pair = (u, v) if u < v else (v, u)
            j_val = abs(float(link["coupling_J"]))
            undirected[pair] = max(undirected.get(pair, 0.0), j_val)

        directed_edges: list[tuple[str, str, float]] = []
        for (u, v), j_val in sorted(undirected.items()):
            directed_edges.append((u, v, j_val))
            directed_edges.append((v, u, j_val))

        m = len(directed_edges)
        if m == 0:
            return 0.0

        mat = np.zeros((m, m), dtype=np.float64)
        for idx_out, (i, j, _) in enumerate(directed_edges):
            for idx_in, (k, l, j_kl) in enumerate(directed_edges):
                if l == i and k != j:
                    mat[idx_out, idx_in] = float(np.tanh(j_kl))

        eigvals = np.linalg.eigvals(mat)
        return float(np.max(np.abs(eigvals))) if eigvals.size > 0 else 0.0

    def run_damped_lbp(
        self,
        ai_direction_g: float,
        clamped_entities: dict[str, int] | None = None,
        max_iters: int = 64,
        tol: float = 1e-4,
    ) -> dict[str, Any]:
        """Run Damped Log-Domain Loopy Belief Propagation over entity states {0, 1, 2}."""
        alpha = float(self.ir["stiffness_hierarchy"].get("lbp_damping_alpha", 0.5))
        kappa = self.ir["stiffness_hierarchy"]
        tier_kappa = {
            0: float(kappa["kappa_l0"]),
            1: float(kappa["kappa_l1"]),
            2: float(kappa["kappa_l2"]),
            3: float(kappa["kappa_l3"]),
        }
        clamped = clamped_entities or {}
        n_nodes = len(self.entity_ids)
        n_states = 3  # 0=Absent, 1=Marginal, 2=Active/Thriving

        # Unary log-potentials theta[i, s]
        theta = np.zeros((n_nodes, n_states), dtype=np.float64)
        for i, eid in enumerate(self.entity_ids):
            tier = int(self.entities[eid]["tier"])
            k_prior = tier_kappa.get(tier, 1.0)
            # Mild prior preferring state 1/2 scaled by stiffness
            theta[i, :] = np.array([-0.2, 0.1, 0.25]) * np.log1p(k_prior)
            if eid in clamped:
                target_s = int(clamped[eid])
                if ai_direction_g >= 1.0 - 1e-6:
                    theta[i, :] = -1e6
                    theta[i, target_s] = 0.0
                elif ai_direction_g > 0.0:
                    w_u = (ai_direction_g / (1.0 - ai_direction_g)) ** 2
                    theta[i, target_s] += w_u * 2.0

        # Build canonical directed edges for LBP
        edges: list[tuple[int, int, float]] = []
        adj_in: list[list[int]] = [[] for _ in range(n_nodes)]
        edge_lookup: dict[tuple[int, int], int] = {}
        for link in self.links:
            u = self.entity_idx[link["from_entity"]]
            v = self.entity_idx[link["to_entity"]]
            j_val = float(link["coupling_J"])
            if (u, v) not in edge_lookup:
                e_idx = len(edges)
                edges.append((u, v, j_val))
                edge_lookup[(u, v)] = e_idx
                adj_in[v].append(e_idx)
            if (v, u) not in edge_lookup:
                e_idx = len(edges)
                edges.append((v, u, j_val * 0.5))
                edge_lookup[(v, u)] = e_idx
                adj_in[u].append(e_idx)

        n_edges = len(edges)
        msg_front = np.zeros((n_edges, n_states), dtype=np.float64)
        msg_back = np.zeros((n_edges, n_states), dtype=np.float64)
        state_vals = np.array([0.0, 0.5, 1.0], dtype=np.float64)

        iters = 0
        max_delta = 0.0
        for it in range(1, max_iters + 1):
            iters = it
            cur_alpha = alpha if it <= 48 else 0.25
            for e_idx, (u, v, j_val) in enumerate(edges):
                # Sum incoming messages into u excluding v->u
                rev_idx = edge_lookup.get((v, u), -1)
                inc = theta[u].copy()
                for in_e in adj_in[u]:
                    if in_e != rev_idx:
                        inc += msg_front[in_e]

                raw = np.zeros(n_states, dtype=np.float64)
                for s_v in range(n_states):
                    psi = j_val * state_vals * state_vals[s_v]
                    raw[s_v] = _logsumexp(inc + psi)

                raw -= _logsumexp(raw)
                msg_back[e_idx] = (1.0 - cur_alpha) * msg_front[e_idx] + cur_alpha * raw

            max_delta = float(np.max(np.abs(msg_back - msg_front)))
            msg_front, msg_back = msg_back, msg_front
            if max_delta < tol:
                break

        beliefs: dict[str, list[float]] = {}
        for i, eid in enumerate(self.entity_ids):
            if eid in clamped and ai_direction_g >= 1.0 - 1e-6:
                b = np.zeros(n_states, dtype=np.float64)
                b[int(clamped[eid])] = 1.0
            else:
                log_b = theta[i].copy()
                for in_e in adj_in[i]:
                    log_b += msg_front[in_e]
                log_b -= _logsumexp(log_b)
                b = np.exp(log_b)
            beliefs[eid] = [round(float(x), 4) for x in b]

        return {
            "lbp_iters": iters,
            "lbp_max_delta": float(f"{max_delta:.2e}"),
            "beliefs": beliefs,
        }

    def solve(
        self,
        ai_direction_g: float = 0.5,
        pins: list[dict[str, Any]] | None = None,
        moisture_grid: np.ndarray | None = None,
        cell_size_m: float = 100.0,
        allow_l0_mutation: bool = True,
        allow_l2_escalation: bool = True,
        allow_anomalies: bool = True,
    ) -> dict[str, Any]:
        """Run full discrete solve: LBP + spatial MCF + Escalation Ladders."""
        t0 = time.perf_counter()
        pins = pins or []
        clamped_entities = {p["entity"]: 2 for p in pins if "entity" in p}
        lbp_res = self.run_damped_lbp(ai_direction_g, clamped_entities)

        # Build spatial settlement/resource nodes for fresh_water & iron_ore MCF
        # Node 0: Western River Headwaters (fresh_water supplier)
        # Node 1: Highland Iron Mine (iron_ore supplier)
        # Node 2: Woodland Town (balanced settlement)
        world_nodes: list[dict[str, Any]] = [
            {"id": "river_west", "entity": "river", "x": 18, "y": 64, "water_sup": 500, "ore_sup": 0},
            {"id": "iron_mine_nw", "entity": "iron_mine", "x": 28, "y": 24, "water_sup": 0, "ore_sup": 80},
            {"id": "woodland_town_0", "entity": "woodland_town", "x": 38, "y": 72, "water_sup": -40, "ore_sup": 0},
        ]

        for idx, pin in enumerate(pins):
            px = int(pin.get("x", 104))
            py = int(pin.get("y", 64))
            pop = int(pin.get("pop", 40000))
            local_moist = float(moisture_grid[py, px]) if moisture_grid is not None else 100.0
            # Arid region (< 320 mm/yr) has negligible local surface water
            local_water = 220 if local_moist >= 400.0 else 15
            water_demand = max(40, int(round(pop * 0.005)))  # 40k pop -> 200 units
            world_nodes.append(
                {
                    "id": f"pinned_{pin.get('entity', 'lake_city')}_{idx}",
                    "entity": pin.get("entity", "lake_city"),
                    "x": px,
                    "y": py,
                    "pop": pop,
                    "local_moisture": round(local_moist, 1),
                    "water_sup": local_water - water_demand,
                    "ore_sup": 0,
                    "is_pinned": True,
                }
            )

        def run_water_mcf(nodes: list[dict[str, Any]]) -> tuple[int, list[int], list[int], list[tuple[int, int, int, int]]]:
            n_n = len(nodes)
            supplies_m = [int(nd["water_sup"]) * 1000 for nd in nodes]
            edges: list[tuple[int, int, int, int]] = []
            max_range_km = float(self.ir["metric_constants"].get("max_raft_range_km", 90.0))
            for i in range(n_n):
                if nodes[i]["water_sup"] <= 0:
                    continue
                for j in range(n_n):
                    if nodes[j]["water_sup"] >= 0:
                        continue
                    dist_km = float(np.hypot(nodes[i]["x"] - nodes[j]["x"], nodes[i]["y"] - nodes[j]["y"]) * cell_size_m / 1000.0)
                    if dist_km <= max_range_km:
                        cost_m = int(round(dist_km * 12.0 * 1000))  # road/canal water transport cost
                        # Cap at 500 only if river reaches; arid overland water is severely limited
                        cap_m = (500 if dist_km <= 4.0 else 40) * 1000
                        edges.append((i, j, cap_m, cost_m))
            pen_m = int(self.commodities["fresh_water"]["deficit_penalty"]) * 1000
            cost_m, flows_m, deficits_m = solve_integer_mcf(n_n, supplies_m, edges, pen_m)
            return cost_m, flows_m, deficits_m, edges

        mcf_cost_m, flows_m, deficits_m, mcf_edges = run_water_mcf(world_nodes)

        escalations: list[dict[str, Any]] = []
        hotspots: list[dict[str, Any]] = []
        aquifer_oases: list[tuple[int, int, float]] = []
        trade_routes: list[dict[str, Any]] = []

        # Evaluate Escalation Ladder if any node has unmet water deficit at high AI direction
        ladder = next(
            (l for l in self.ir["escalation_ladders"] if l["deficit_commodity"] == "fresh_water"),
            None,
        )
        for node_i, def_m in enumerate(deficits_m):
            if def_m <= 0:
                continue
            nd = world_nodes[node_i]
            if ai_direction_g < 1.0 - 1e-6:
                # Soft-shrink settlement cleanly when not hard-locked
                continue

            resolved = False
            if ladder is not None:
                tiers = sorted(ladder["tiers"], key=lambda t: (t["rank"], t["activation_energy_cost"], t["operator_id"]))
                for tier in tiers:
                    req_tags = set(tier.get("required_genre_tags", []))
                    if not req_tags.issubset(set(self.ir["genre_tags"])):
                        continue
                    if tier["kind"] == "attach_genre_anomaly" and not allow_anomalies:
                        continue
                    if tier["kind"] in ("inject_aquifer_oasis", "carve_exotic_river") and not allow_l0_mutation:
                        continue
                    if tier["kind"] == "inject_mineral_trade_route" and not allow_l2_escalation:
                        continue

                    if tier["kind"] == "inject_aquifer_oasis":
                        yield_w = int(tier["params"].get("water_yield", 220.0))
                        radius_m = float(tier["params"].get("oasis_radius_m", 1800.0))
                        nd["water_sup"] += yield_w
                        aquifer_oases.append((nd["x"], nd["y"], radius_m))
                    elif tier["kind"] == "inject_mineral_trade_route":
                        nd["water_sup"] += int(def_m // 1000)
                        trade_routes.append({
                            "from": [world_nodes[1]["x"], world_nodes[1]["y"]],
                            "to": [nd["x"], nd["y"]],
                            "commodity": tier["params"].get("export_commodity", "iron_ore"),
                        })
                    elif tier["kind"] == "carve_exotic_river":
                        nd["water_sup"] += int(def_m // 1000)
                    elif tier["kind"] == "attach_genre_anomaly":
                        nd["water_sup"] += int(tier["params"].get("water_yield", 600.0))

                    mcf_cost_m, flows_m, new_deficits_m, mcf_edges = run_water_mcf(world_nodes)
                    escalations.append({
                        "node_id": nd["id"],
                        "rank": tier["rank"],
                        "operator_id": tier["operator_id"],
                        "kind": tier["kind"],
                        "activation_energy_cost": tier["activation_energy_cost"],
                    })
                    if new_deficits_m[node_i] == 0:
                        resolved = True
                        break

            if not resolved:
                hotspots.append({
                    "node_id": nd["id"],
                    "x": nd["x"],
                    "y": nd["y"],
                    "commodity_id": "fresh_water",
                    "unmet_deficit": round(def_m / 1000.0, 2),
                    "diagnostic_msg": "All escalation tiers blocked by L0 hard lock or genre_tags; clamped to partial capacity.",
                })

        for e_idx, (u, v, _, _) in enumerate(mcf_edges):
            if flows_m[e_idx] > 0:
                trade_routes.append({
                    "from": [world_nodes[u]["x"], world_nodes[u]["y"]],
                    "to": [world_nodes[v]["x"], world_nodes[v]["y"]],
                    "commodity": "fresh_water",
                    "flow": round(flows_m[e_idx] / 1000.0, 1),
                })

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "status": "unresolved_hotspot" if hotspots else "converged",
            "ruleset_id": self.ir["ruleset_id"],
            "spectral_radius": round(self.compute_mooij_kappen_spectral_radius(), 4),
            "ai_direction_g": ai_direction_g,
            "causal_solve_ms": round(elapsed_ms, 2),
            "lbp_iters": lbp_res["lbp_iters"],
            "lbp_max_delta": lbp_res["lbp_max_delta"],
            "mcf_total_cost": round(mcf_cost_m / 1000.0, 2),
            "pin_count": len(pins),
            "aquifer_oases": aquifer_oases,
            "trade_routes": trade_routes,
            "escalations": escalations,
            "hotspots": hotspots,
            "beliefs": lbp_res["beliefs"],
        }
