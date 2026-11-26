# Deep Research Mission: Master Technical Specification for a Decoupled Hierarchical Causal Diffusion Worldgen Harness

## Role & Objective
Act as a Principal Systems Architect and Computational Geometry / Procedural Generation Researcher. Your mission is to research state-of-the-art literature, algorithms, and production C++20 libraries, then produce a **complete, implementation-ready Master Technical Specification**. 

This specification will be handed directly to an autonomous coding agent to build the core system from scratch. Do not write high-level essays, marketing prose, or hand-waving placeholders (e.g., never write "implement a suitable solver here"). Every algorithmic choice must be backed by researched mathematical formulations, explicit data structures, complexity bounds, library benchmarks, and deterministic verification criteria.

Use **Metric units** (metres, kilometres) and **explicit performance budgets** throughout.

---

## 1. Core System Concept & Hard Architectural Constraints
We are designing an **engine-agnostic, headless procedural world generation and live-persistence harness** that replaces hollow, adjacency-only procedural generation (e.g., raw Perlin noise or unguided WFC) with **Hierarchical Causal Diffusion**.

The system strictly separates three concerns:
1. **Offline AI Rule Compiler (`RuleForge`)**: An LLM-driven design-time compiler that translates an artistic/genre brief and an engine's exported Asset Metadata Manifest into a statically verified **Causal Intermediate Representation (Causal IR)** rulebook. The AI never runs in the real-time game loop and never generates raw engine C++ code.
2. **Headless Deterministic Runtime Harness (C++20 Library)**: Runs all multi-scale spatial fields, bidirectional causal relaxation, ControlNet-style canvas warping, and homeostatic player-edit persistence. It has zero rendering, physics, or game-engine dependencies.
3. **Engine Adapters (Future Integration Only — Anchor Contract Only)**: Game engines (Unreal Engine 5 PCG, Godot 4 GDExtension, Minecraft Java Fabric Mod) will eventually connect strictly as thin visual/physics clients over a locked **C-ABI + zero-copy binary serialisation contract**. Do **not** spec out Unreal/Godot/Minecraft plugin implementations yet; only lock the exact C-ABI boundary, Asset Metadata Handshake, and Chunk/Delta contracts needed so those three engines can plug in cleanly later.

### The Dual-Diffusion Split (Critical Constraint)
We are **NOT** training a custom neural network for towns, economies, or player interactions. The runtime uses a hybrid split:
- **L0 Raw Geography (Optional Neural Diffusion)**: Reuse pre-trained, constant-memory, consistency-distilled terrain diffusion models (specifically investigate Alexander Goslin's *Terrain Diffusion* / *InfiniteDiffusion*, SIGGRAPH 2026, and tiled ONNX Runtime C++ inference) behind a swappable `ITerrainProvider` interface that also supports fast deterministic CPU procedural fallback.
- **L1–L4 Everything Else (Deterministic Mathematical & Symbolic Diffusion)**: Biomes, hydrology, resource flows, settlements, trade graphs, NPC ledgers, ControlNet causal warping, and player-edit decay run on a **non-neural, deterministic C++20 solver** executing the compiled Causal IR.

### The Five-Tier Multi-Scale LOD Stack
Every micro-detail must trace back to macro causal provenance (e.g., *bow & venison in a cabin -> hunter on town edge -> deer & forest -> river -> mountain iron mine upstream -> trader raft -> blacksmith -> town guards -> lake capital*):
- **L0 (Macro Physical)**: Tectonics, elevation, temperature, moisture, wind, hydrology (pre-baked / tiled lazy cache).
- **L1 (Ecology)**: Biomes, flora density, fauna carrying capacity, predator-prey links (pre-baked low-res tiled tensors).
- **L2 (Geopolitics & Infrastructure)**: Resource veins, navigable rivers, trade graphs, kingdoms, capitals (pre-baked sparse directed graph).
- **L3 (Settlement & Local Economy)**: Towns, household counts, profession ratios, local supply/demand ledgers, threat levels (regional chunk solve).
- **L4 (Micro Realisation)**: Exact building footprints, interiors, props, NPC slots, loot tables—generated **lazily just-in-time** on chunk approach using deterministic hierarchical seed inheritance (`Hash(WorldSeed, ChunkID, ParentLedgerState)`) so micro-items consume zero disk space unless mutated.

### Required Core Mechanics to Specify
1. **ControlNet Canvas & Bidirectional Causal Warping**:
   - Designers can sketch rivers, ridges, biomes, and settlement pins on a 2D canvas and dial an **AI Direction / Guidance Slider** (`0.0` Pure Seed -> `0.5` Collaborative Attractor -> `1.0` Strict Author Lock).
   - At `1.0`, painted constraints act as hard Dirichlet boundaries; the solver must **warp unclamped layers around them** to causally justify "impossible" sketches rather than breaking world logic:
     - *Continuous PDE Warping*: e.g., an uphill river drawn over a ridge is repaired via monotonic profile enforcement + smooth surrounding valley/ridge deformation without erasing high-res terrain detail.
     - *Discrete Latent Cause Injection (Escalation Ladders)*: e.g., a 40,000-person city pinned in an arid desert triggers ranked lowest-energy justification operators from the Causal IR (Tier 1: subsurface artesian aquifer/oasis; Tier 2: high-value mineral export + min-cost caravan trade route; Tier 3: exotic river corridor; Tier 4: explicit genre/tech/magic anomaly tag).
   - Include an asymmetric **Stiffness Hierarchy** (cheap economic/profession layers yield before terrain) and clean **Unresolved Tension Hotspot** reporting if hard locks are irreconcilable.
2. **Unified Override Stack & Homeostatic Persistence (`DeltaLedger`)**:
   - ControlNet brushstrokes and runtime player actions share **one unified sparse override architecture**: creator pins have `persistence = INFINITY`; player edits have a decaying persistence score evaluated **lazily** on chunk return or coarse regional tick.
   - Model `ReversionPressure = f(UtilityTension, NPCExposure, PhysicalEntropy)` with **Player Anchor Resets** (visiting a camp refreshes its stability).
   - On expiry, deltas fire **Resolution Hooks** before self-deleting (e.g., stolen hunter's bow -> hunter buys/crafts replacement, town ledger updates, delta shrinks to 0 bytes; abandoned camp -> valuable loot migrates to nearest trader's stock pool; burned farm -> hundreds of micro-deltas compress upward into one L3 `Regrowing` ledger flag).
   - Solve the **"10,000 Rocks" save-bloat trap** via tiered significance budgets / bounded regional ring buffers for inert low-value clutter.
3. **Configurable Closed-Loop Planetary & Infinite Topologies**:
   - Abstract spatial adjacency behind a strict `ITopology` / `NeighbourQuery` interface supporting **Cube-Sphere** (6 flat square faces with seamless 90° rotated seam crossings for genuine pole-to-pole circumnavigation), **Torus**, **Cylinder**, and **Infinite Sliding Macro-Tiles**.
   - Implement **Canonical Chunk Aliasing** across wrapped seams (so edits near a border persist seamlessly from either direction) and **Floating-Origin compatibility**.
   - Decouple **Normalised Planetary Coordinates (0.0–1.0)** (latitude climate/wind gradients) from **Fixed Metric Constants** (building sizes, river widths, daily raft/caravan ranges) so designers can scale planet circumference from 16 km to 2,000+ km without distorting human scale.

---

## 2. Mandatory Deep Research Tracks
Before writing the specification, thoroughly research and compare existing academic papers, numerical methods, and open-source C++20/Python implementations across these six tracks. Cite specific papers, algorithms, and libraries to justify every architectural decision:

- **Track A — Constant-Memory Neural Terrain Diffusion**: Research Alexander Goslin's *Terrain Diffusion* / *InfiniteDiffusion* (SIGGRAPH 2026), `infinite-tensor` window hashing, consistency-distilled diffusion models, and C++20 ONNX Runtime GPU/CPU inference strategies for streaming seam-free tiles with optional ControlNet-style conditioning.
- **Track B — Continuous Causal Terrain Warping**: Research 1D Isotonic Regression (Pool Adjacent Violators Algorithm / PAVA) for river-profile repair, 2D Screened Poisson / Biharmonic surface blending solvers (Multigrid vs. Conjugate Gradient vs. FFT on coarse grids), coarse-to-fine delta upsampling ($\Delta H$ preservation of erosion detail), and watershed dirty-cone invalidation.
- **Track C — Discrete Bidirectional Causal Solvers & AI Rule Compilers**: Research Damped Loopy Belief Propagation (LBP), Min-Cost Max-Flow (Network Simplex / Successive Shortest Path) on sparse CSR graphs, discrete energy minimisation with oscillation damping, and recent LLM-to-procedural-IR research (e.g., *CityGenAgent*, neuro-symbolic PCG validation) for statically validating AI-authored rulebooks.
- **Track D — Planetary Topologies & Seam Continuity**: Research Cube-Sphere projections (gnomonic vs. equiangular / spherical cube mapping), 6-face adjacency & coordinate-rotation lookup tables, vector/spline transport across 90° face seams, and floating-origin / 64-bit precision strategies.
- **Track E — Homeostatic Sparse Persistence**: Research sparse delta trees/spatial hashes, lazy deterministic time-step integration, bounded LRU/ring-buffer clutter eviction, and hierarchical L4-to-L3 state compression.
- **Track F — Engine-Agnostic C-ABI & Local L4 Packing**: Research zero-copy IPC/ABI contracts (FlatBuffers vs. Cap'n Proto over C-ABI), Asset Metadata bounding-box handshakes, deterministic hash mixing (xxHash64 / SplitMix64), and fast bounded local constraint solvers (WFC / constraint-based lot & interior packing) compatible with UE5 PCG point clouds, Godot `MultiMesh`/GDExtension, and Minecraft chunk/NBT pipelines.

---

## 3. Required Output Structure (Coding-Agent-Ready Master Specification)
Structure your final report strictly into the following 9 sections so a coding agent can ingest and execute it phase-by-phase without ambiguity:

### Section 1: Research Synthesis & Tech Stack Lock
- Summary table comparing shortlisted algorithms and C++20/Python dependencies across Tracks A–F (with citations, licenses, compile/runtime footprint, and final selected choice).
- Explicit list of locked dependencies (e.g., CMake, C++20 standard, solver libraries, FlatBuffers/Cap'n Proto, ONNX Runtime, SQLite/WAL, SDL3 + Dear ImGui for the standalone 2D visualiser, Python/Pydantic or Rust for `RuleForge`).

### Section 2: Repository Layout & Module Boundary Architecture
- Complete directory tree separating `core/` (`FieldKernel`, `CausalEngine`, `DeltaLedger`, `Topology`), `abi/` (C header + IDL schemas), `inspector/` (standalone SDL3 + Dear ImGui 2D canvas & telemetry debugger), `ruleforge/` (offline LLM compiler + static verifier + Monte Carlo runner), and `tests/` (unit, property, and adversarial regression suites).
- Dependency DAG enforcing strict zero-circularity and headless isolation.

### Section 3: Mathematical & Algorithmic Specification
Provide exact equations, numerical constants, convergence thresholds, and step-by-step pseudocode for:
1. The **Coupled Energy Objective** $E_{\text{total}}(X)$, stiffness weights per layer, and AI Direction slider weighting $w_{\text{user}}$.
2. **Continuous Warping Pipeline**: PAVA river-profile repair -> coarse 2D Screened Poisson solver -> $\Delta H$ upsampling -> watershed dirty-cone propagation.
3. **Discrete Bidirectional Solver**: CSR graph representation, damped supply/demand message passing, min-cost trade flow, Escalation Ladder evaluation, and Unresolved Tension Hotspot detection.
4. **Cube-Sphere & Abstract Topology Math**: Exact 6-face seam adjacency table, 90° coordinate/velocity rotation rules, and canonical `ChunkID` aliasing.
5. **Homeostatic Persistence Engine**: Exact `ReversionPressure` equation, lazy decay integration formula, Resolution Hook dispatch table, L4->L3 upward compression rules, and significance ring-buffer eviction policy.
6. **L4 Deterministic Realisation**: Hierarchical seed derivation, Asset Metadata bounding-box packing, and local interior grammar expansion.

### Section 4: Data Schemas & `Causal IR` v1.0 Specification
- Complete, valid **JSON Schema (Draft 2020-12)** for the `Causal IR` rulebook (fields, entities, stock/flow ledgers, biome affinities, escalation ladders, L4 interior grammars, planetary vs. metric constants).
- Complete JSON Schema for the **`AssetManifest`** exported by future game engines (bounding boxes, sockets, slope tolerances, semantic role tags).
- Complete working example of a minimal compiled `Causal IR` ("Riverland Feudal Valley" vertical slice: mountain mine, river, forest, deer, wolves, woodland town, hunter, blacksmith, trader raft, lake city).

### Section 5: `RuleForge` AI Compiler & Verification Pipeline
- Exact 4-stage compilation pipeline (LLM prompt contract -> Schema validation -> Static Mathematical Verifier -> Headless C++ Monte Carlo & Adversarial ControlNet Dry-Run).
- Exact static verification checks (conservation/dead-end reachability, spectral radius / loop-gain damping bounds to prevent belief-propagation oscillation, metric-vs-normalised sanity checks).
- Automated error-telemetry feedback format returned to the LLM when a rulebook fails validation.

### Section 6: C++20 Runtime Memory Layouts & Update Cadences
- Exact struct/class layouts (Data-Oriented / SoA where hot) for `InfiniteTileCache`, `CausalGraph`, `DeltaRingStore`, and `ChunkManifest`.
- Threading model and lock-free/job-queue boundaries across the three update cadences:
  - *Cadence A* (Canvas Authoring & Pre-bake: target < 1 s coarse update).
  - *Cadence B* (Player Movement & Lazy Chunk Pull: target < 15 ms per chunk on worker thread).
  - *Cadence C* (Live Player Mutation Tiering — Micro < 0.5 ms, Meso < 2 ms 1-hop graph relax, Macro async watershed cone < 200 ms).

### Section 7: Locked Engine-Agnostic C-ABI & Binary Contract
- Exact C99/C++20 public header (`worldgen_harness.h`) defining opaque handles, lifecycle functions, `wh_apply_control_pin`, `wh_query_chunk`, `wh_push_delta`, `wh_tick_macro_sim`, and memory-ownership rules.
- Exact FlatBuffers (or Cap'n Proto) `.fbs` schema for `ChunkManifest`, `ControlPinBuffer`, `PlayerDeltaEvent`, and `SolveTelemetry`.
- Short mapping table proving zero friction when later connecting Unreal Engine 5 PCG, Godot 4 GDExtension, and Minecraft Java Fabric.

### Section 8: Standalone 2D Inspector & Canvas Tool Specification
- Exact specification for the SDL3 + Dear ImGui debug tool used to develop and test Phases 1–4 without any 3D game engine:
  - Multi-layer heatmap & spline viewport (Elevation, Moisture, Biomes, Rivers, Trade Flow, Residual Energy Hotspots, Cube-Sphere unfolded net view).
  - ControlNet brush toolbar + live AI Direction slider (`0.0` to `1.0`).
  - Interactive Persistence Sandbox (click to simulate "Steal Bow", "Abandon Camp", "Burn Farm", "Drop 10,000 Rocks") + time-scrub slider (hours -> seasons) + live memory/ledger inspector.

### Section 9: Phase-Gated Implementation Roadmap & Automated Exit Gates
Break execution into 5 strict, sequential build phases tailored for an autonomous coding agent. Every phase must include:
- Exact files to implement.
- Measurable **Automated Verification Tests** (unit tests, deterministic cross-run bit-identical hash tests, performance benchmarks, and adversarial fixtures: *Uphill River*, *Desert Metropolis*, *Cube-Sphere Pole Crossing*, *10,000-Rock Clutter Flood*, *Two-Genre RuleForge Hot-Swap*).
- Hard **Exit Gate criteria** that must pass before advancing to the next phase.

---

## 4. Quality & Completeness Guardrails
- **Zero Vague Hand-Waving**: Every algorithm must specify boundary conditions, edge cases, and failure handling (e.g., what happens if a solver does not converge within `max_iters`, or if ONNX GPU execution is unavailable).
- **Determinism First**: Explicitly guard against floating-point non-determinism across threads and platforms (explicit hash seeds, deterministic reduction order, canonical seam ordering).
- **Cite Ground Truth**: Reference real papers, equations, and open-source library APIs accurately; flag any assumptions or tunable hyperparameters explicitly in a dedicated parameter table.