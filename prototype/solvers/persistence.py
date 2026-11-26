"""Homeostatic Persistence Engine (Path A Prototype v0.2).

Implements:
  - Analytical lazy ReversionPressure decay: S(t1) = S(t0) * exp(-P_rev * dt)
  - Player Anchor Resets: S(t+) = min(S_max, S(t-) + 0.75 * S0)
  - Deterministic Resolution Hooks (Steal Bow, Abandon Camp)
  - L4 -> L3 Upward Compression (Burn Farm: 64 micro-deltas -> 1 32B flag)
  - Bounded Tier-0 Clutter Ring Buffer (10,000 Rocks -> 256 entries / 8 KiB)
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import math
from typing import Any


@dataclass
class PersistencePolicy:
    k_utility: float = 0.08
    k_exposure: float = 0.05
    k_physical: float = 0.01
    expiry_threshold: float = 0.05
    anchor_boost_ratio: float = 0.75
    clutter_ring_capacity: int = 256
    batch_compress_threshold: int = 32
    s_max: float = 10.0


@dataclass
class DeltaRecord:
    delta_id: str
    op: str
    sig_tier: int
    s0: float
    stability: float
    p_rev: float
    last_eval_hrs: float
    lot_id: str = ""
    economic_value: float = 0.0
    payload_bytes: int = 48


class DeltaLedger:
    def __init__(self, policy: PersistencePolicy | None = None) -> None:
        self.policy = policy or PersistencePolicy()
        self.reset()

    def reset(self) -> None:
        self.sim_time_hrs: float = 0.0
        self.deltas: dict[str, DeltaRecord] = {}
        self.l3_lot_flags: dict[str, dict[str, Any]] = {}
        self.clutter_ring: deque[dict[str, Any]] = deque(
            maxlen=self.policy.clutter_ring_capacity
        )
        self.clutter_total_dropped: int = 0
        self.town_ledger: dict[str, float] = {
            "timber": 24.0,
            "forged_tools": 12.0,
            "trader_stock_value": 0.0,
        }
        self.event_log: list[str] = []
        self._seq: int = 0

    def compute_p_rev(self, utility: float, npc_exposure: float, phys_entropy: float) -> float:
        p = self.policy
        return p.k_utility * utility + p.k_exposure * npc_exposure + p.k_physical * phys_entropy

    def _add_delta(
        self,
        op: str,
        sig_tier: int,
        s0: float,
        p_rev: float,
        lot_id: str = "",
        economic_value: float = 0.0,
    ) -> str:
        self._seq += 1
        did = f"{op.lower()}_{self._seq}"
        self.deltas[did] = DeltaRecord(
            delta_id=did,
            op=op,
            sig_tier=sig_tier,
            s0=s0,
            stability=s0,
            p_rev=p_rev,
            last_eval_hrs=self.sim_time_hrs,
            lot_id=lot_id,
            economic_value=economic_value,
        )
        return did

    def trigger_steal_bow(self) -> str:
        p_rev = self.compute_p_rev(utility=0.90, npc_exposure=0.75, phys_entropy=0.30)
        did = self._add_delta("PROP_STOLEN_UTILITY", sig_tier=2, s0=1.0, p_rev=p_rev, economic_value=15.0)
        self.event_log.append(f"[{self.sim_time_hrs:.1f}h] Stole hunter's bow ({did}, P_rev={p_rev:.4f}/hr)")
        return did

    def trigger_abandon_camp(self) -> str:
        p_rev = self.compute_p_rev(utility=0.10, npc_exposure=0.25, phys_entropy=0.40)
        did = self._add_delta("CAMP_ABANDONED", sig_tier=2, s0=1.0, p_rev=p_rev, economic_value=45.0)
        self.event_log.append(f"[{self.sim_time_hrs:.1f}h] Abandoned camp ({did}, P_rev={p_rev:.4f}/hr)")
        return did

    def visit_camp_anchor_reset(self) -> int:
        refreshed = 0
        for d in self.deltas.values():
            if d.op == "CAMP_ABANDONED":
                d.stability = min(self.policy.s_max, d.stability + self.policy.anchor_boost_ratio * d.s0)
                d.last_eval_hrs = self.sim_time_hrs
                refreshed += 1
        if refreshed:
            self.event_log.append(f"[{self.sim_time_hrs:.1f}h] Player Anchor Reset on {refreshed} camp(s)")
        return refreshed

    def trigger_burn_farm(self, count: int = 64) -> dict[str, Any]:
        p_rev = self.compute_p_rev(utility=0.60, npc_exposure=0.65, phys_entropy=0.40)
        for _ in range(count):
            self._add_delta("STRUCTURE_DESTROYED_BATCH", sig_tier=3, s0=2.0, p_rev=p_rev, lot_id="farm_lot_0")
        compressed = self._compress_lots()
        self.event_log.append(
            f"[{self.sim_time_hrs:.1f}h] Burned farm ({count} micro-deltas -> {compressed} L3 REGROWING flag)"
        )
        return {"spawned": count, "compressed_lots": compressed}

    def _compress_lots(self) -> int:
        by_lot: dict[str, list[str]] = {}
        for did, d in self.deltas.items():
            if d.sig_tier == 3 and d.lot_id:
                by_lot.setdefault(d.lot_id, []).append(did)
        compressed = 0
        for lot_id, dids in by_lot.items():
            if len(dids) >= self.policy.batch_compress_threshold:
                for did in dids:
                    del self.deltas[did]
                self.l3_lot_flags[lot_id] = {
                    "lot_id": lot_id,
                    "state": "REGROWING",
                    "start_time_hrs": self.sim_time_hrs,
                    "duration_hrs": 720.0,
                    "bytes": 32,
                }
                compressed += 1
        return compressed

    def trigger_drop_rocks(self, count: int = 10000) -> dict[str, Any]:
        for i in range(count):
            self.clutter_ring.append({"prop": "rock", "idx": self.clutter_total_dropped + i, "bytes": 32})
        self.clutter_total_dropped += count
        self.event_log.append(
            f"[{self.sim_time_hrs:.1f}h] Dropped {count} rocks -> ring capped at {len(self.clutter_ring)} entries (8 KiB, 0 B WAL)"
        )
        return {"total_dropped": self.clutter_total_dropped, "ring_entries": len(self.clutter_ring)}

    def advance_time(self, delta_hours: float) -> None:
        if delta_hours < 0:
            return
        self.sim_time_hrs += delta_hours
        expired: list[str] = []
        for did, d in self.deltas.items():
            dt = self.sim_time_hrs - d.last_eval_hrs
            if dt > 0:
                d.stability = d.stability * math.exp(-d.p_rev * dt)
                d.last_eval_hrs = self.sim_time_hrs
            if d.stability <= self.policy.expiry_threshold:
                expired.append(did)

        for did in expired:
            d = self.deltas.pop(did)
            if d.op == "PROP_STOLEN_UTILITY":
                self.town_ledger["timber"] = max(0.0, self.town_ledger["timber"] - 1.0)
                self.town_ledger["forged_tools"] = max(0.0, self.town_ledger["forged_tools"] - 1.0)
                self.event_log.append(
                    f"[{self.sim_time_hrs:.1f}h] RESOLVED {did}: hunter replaced bow (-1 timber, -1 tools -> 0 B delta)"
                )
            elif d.op == "CAMP_ABANDONED":
                self.town_ledger["trader_stock_value"] += d.economic_value
                self.event_log.append(
                    f"[{self.sim_time_hrs:.1f}h] RESOLVED {did}: loot (+{d.economic_value:.0f}) migrated to trader stock -> 0 B delta"
                )

        # Expire L3 REGROWING flags once duration completes
        done_lots = [
            lid for lid, f in self.l3_lot_flags.items()
            if self.sim_time_hrs >= f["start_time_hrs"] + f["duration_hrs"]
        ]
        for lid in done_lots:
            del self.l3_lot_flags[lid]
            self.event_log.append(f"[{self.sim_time_hrs:.1f}h] L3 lot {lid} finished REGROWING -> 0 B")

    def get_snapshot(self) -> dict[str, Any]:
        return {
            "sim_time_hrs": round(self.sim_time_hrs, 2),
            "active_deltas": [
                {
                    "id": d.delta_id,
                    "op": d.op,
                    "tier": d.sig_tier,
                    "stability": round(d.stability, 4),
                    "p_rev": round(d.p_rev, 4),
                }
                for d in self.deltas.values()
            ],
            "l3_lot_flags": list(self.l3_lot_flags.values()),
            "clutter_ring_entries": len(self.clutter_ring),
            "clutter_ring_bytes": len(self.clutter_ring) * 32,
            "clutter_total_dropped": self.clutter_total_dropped,
            "sqlite_wal_bytes": len(self.deltas) * 48 + len(self.l3_lot_flags) * 32,
            "town_ledger": dict(self.town_ledger),
            "event_log": self.event_log[-8:],
        }
