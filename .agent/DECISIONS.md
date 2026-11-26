# Architectural Decisions & Spec Deviation Log (Append-Only)

> Rule: Never edit or delete prior entries. If a decision is reversed, append a new ADR superseding the old ID.

## ADR-000: Initial Spec Lock
- **Date:** YYYY-MM-DD
- **Phase:** 0 (Bootstrap)
- **Status:** LOCKED
- **Decision:** `docs/MASTER_SPEC.md` and `schemas/` are binding ground truth. Core C++20 runtime (`core/`) must compile with zero graphics, audio, or game-engine dependencies.
- **Rationale:** Guarantees Unreal PCG, Godot GDExtension, and Minecraft Fabric adapters remain thin replaceable clients.

## ADR-001: Path A Prototype Pivot & UE5 PCG Primary Target
- **Date:** 2026-11-26
- **Phase:** 0 (Prototype Spike)
- **Status:** ACTIVE
- **Decision:** Defer C++20/ClangCL/FlatBuffers repo scaffolding and `docs/MASTER_SPEC.md` extraction until a **Path A Python (NumPy/SciPy) + HTML5 Canvas** prototype proves the core causal math and interactive feel. Split Path A into **v0.1** (Continuous Warping + Discrete Solver/Escalation + AI Direction slider) and **v0.2** (Homeostatic Persistence Time-Scrub Sandbox). Designate **Unreal Engine 5 PCG** as the primary Milestone 4 3D target.
- **Rationale:** CMake/ClangCL are not yet installed on the dev workstation, whereas Python 3.11 + NumPy 2.4.3 + SciPy 1.17.1 are ready. Proving and tuning $L_{\text{screen}}$, $\varepsilon_{\min}$, $\alpha$, and $\kappa_\ell$ interactively in 2D first prevents costly C++ rework.