# Architectural Decisions & Spec Deviation Log (Append-Only)

> Rule: Never edit or delete prior entries. If a decision is reversed, append a new ADR superseding the old ID.

## ADR-000: Initial Spec Lock
- **Date:** YYYY-MM-DD
- **Phase:** 0 (Bootstrap)
- **Status:** LOCKED
- **Decision:** `docs/MASTER_SPEC.md` and `schemas/` are binding ground truth. Core C++20 runtime (`core/`) must compile with zero graphics, audio, or game-engine dependencies.
- **Rationale:** Guarantees Unreal PCG, Godot GDExtension, and Minecraft Fabric adapters remain thin replaceable clients.