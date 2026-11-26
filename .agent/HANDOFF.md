# Active Session Handoff (Max 120 Lines)

## Current Objective
- **Phase:** 0 — Path A Prototype v0.1 + v0.2 Complete (`docs/PROTOTYPE_SPEC.md`)
- **Active Task:** Ready to extract `docs/MASTER_SPEC.md` + `schemas/` and prepare C++20 Phase 1 toolchain (`CMake` + `Ninja` + `ClangCL`).

## Completed Since Last Gate
- Verified live `/api/solve` for **Uphill River** (`87.94 ms`, `392.12 m` max carve, `1.85e-15` residual) and **Desert City** (`13.83 ms`, Rank 1 `artesian_aquifer_oasis`) and recorded calibrated constants in `docs/PROTOTYPE_SPEC.md` Section 4.
- Implemented Path A v0.2 Homeostatic Persistence in `prototype/solvers/persistence.py` (`DeltaLedger`, analytical `ReversionPressure` decay, Player Anchor Resets, Steal Bow / Abandon Camp / Burn Farm L4->L3 compression, and 10,000-Rock 8 KiB ring buffer).
- Wired `/api/persistence` and Persistence Sandbox + time-step buttons into `prototype/server.py`, `prototype/static/index.html`, and `prototype/static/app.js`.

## Active Files Touched
- `docs/PROTOTYPE_SPEC.md`
- `prototype/solvers/persistence.py`
- `prototype/server.py`
- `prototype/static/index.html`, `prototype/static/app.js`
- `prototype/tests/test_smoke.py`

## Last Verification Command & Result
- **Command:** `python -m unittest discover -s prototype/tests -v`
- **Result:** `Ran 8 tests in 0.422s — OK` (all 4 v0.1 + all 4 v0.2 tests passing).

## Exact Next 3 Micro-Steps
1. Extract `docs/MASTER_SPEC.md` and `schemas/*.json` from `docs/WorldgenResearch.pdf` and populate `spec_sha256` in `.agent/STATE.json`.
2. Install `CMake >= 3.25`, `Ninja`, and `LLVM/ClangCL >= 17` (or Visual Studio Build Tools with ClangCL) on Windows for C++20 Phase 1.
3. Scaffold `CMakeLists.txt`, `CMakePresets.json`, and `core/topology/cube_sphere_topology.hpp`.

## Open Questions / Spec Ambiguities
- **Blocker for C++20 Phase 1:** `cmake`, `ninja`, and `clang-cl`/`cl` are not yet installed on this workstation.
