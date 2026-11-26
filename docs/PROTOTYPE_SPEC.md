# Causal WorldGen — Path A Prototype Specification (v0.1 / v0.2)

> **Status:** Active Prototype Spec (Path A "Proof-of-Feel" Spike)  
> **Ground Truth Reference:** [WorldgenResearch.pdf](WorldgenResearch.pdf)  
> **Long-Term Milestone 4 Target:** Unreal Engine 5 PCG (`UPCGBasePointData`, LWC `FVector`, 1:100 m-to-cm scale)

---

## 1. Purpose & Scope Split

Before standing up the full C++20 / ClangCL / FlatBuffers / SDL3 build, **Path A** validates the core causal math and interactive feel in Python (`numpy` + `scipy` + stdlib `http.server`) with a lightweight **HTML5 Canvas** frontend.

| Version | Scope | What It Proves |
| --- | --- | --- |
| **v0.1 (Current)** | **Continuous Warping + Discrete Causal Solver + AI Direction Slider** | 1. *Uphill River* painted over a ridge repairs monotonically via Tree-PAVA and carves a smooth Screened Poisson valley with zero ringing.<br>2. *Desert Metropolis* (`40,000` pop at $g = 1.0$) resolves via Escalation Ladder (Aquifer Oasis / Mineral + Caravan Route / Exotic River) or emits a clean `UNRESOLVED_HOTSPOT`.<br>3. *Riverland Feudal Valley* 10-entity economy converges under Damped Log-Domain LBP + Min-Cost Flow. |
| **v0.2 (Next)** | **Homeostatic Persistence Sandbox** | Analytical `ReversionPressure` decay, Player Anchor Resets, Resolution Hooks (*Steal Bow*, *Abandon Camp*, *Burn Farm*), and bounded Tier-0 clutter ring (*10,000 Rocks*). |

**Explicitly Deferred to C++20 Phases:** Cube-Sphere 6-face seam rotations, ONNX Runtime `Terrain Diffusion` L0 neural streaming, SQLite WAL persistence, `RuleForge` LLM compilation loop, FlatBuffers C-ABI, and UE5 PCG plugin integration.

---

## 2. Core Mathematical Formulations (Extracted & Tuned)

### 2.1 Coupled Energy Objective & AI Direction Slider
Given seed prior $X_{\text{seed}}$ and designer ControlNet pins $\mathcal{C}$ governed by the **AI Direction Slider** $g \in [0.0, 1.0]$:

$$E_{\text{total}}(X; g) = \sum_{\ell=0}^{3} \kappa_\ell \, E_{\text{prior}}^{(\ell)}(X^{(\ell)}, X_{\text{seed}}^{(\ell)}) + \sum_{\ell=0}^{3} \gamma_\ell \, E_{\text{causal}}^{(\ell \leftrightarrow \ell+1)}(X) + w_{\text{user}}(g) \sum_{c \in \mathcal{C}} \omega_c \, E_{\text{pin}}(X, c)$$

- **Asymmetric Stiffness Hierarchy ($\kappa_\ell$):** `L0 = 100.0` (geology) > `L1 = 20.0` (ecology) > `L2 = 5.0` (trade/resources) > `L3 = 1.0` (settlements/professions). Cheap economic layers yield before terrain.
- **Slider Weighting $w_{\text{user}}(g)$:**
  - $g = 0.0$: $w_{\text{user}} = 0$ (Pure Seed)
  - $0.0 < g < 1.0$: $w_{\text{user}} = \left(\frac{g}{1 - g}\right)^2$ (at $g = 0.5$, $w_{\text{user}} = 1.0$; added as Robin diagonal penalty)
  - $g = 1.0$: $w_{\text{user}} = +\infty$ (Strict Author Lock — exact Dirichlet elimination / clamped L3 belief)

### 2.2 Continuous Warping Pipeline (Coarse Grid: $129 \times 129$, $\Delta x = 100\,\text{m}$)
1. **Stage 1 — Tree-Ordered Weighted PAVA River-Profile Repair:**
   - Minimizes $\sum_{u \in V} w_u (h_u - z_u)^2$ subject to $h_u - h_{p(u)} \ge \varepsilon_{\min} \Delta s_u$ ($\varepsilon_{\min} = 0.002\,\text{m/m}$ upland, $0.0005\,\text{m/m}$ lowland).
   - Solved in $O(|V| \log |V|)$ via BFS drop-offset reduction $y_u = z_u - d_u$ and bottom-up min-heap block merging (Pardalos & Xue 1999).
2. **Stage 2 — 2D Screened Poisson Surface Blending:**
   - Solves $(\lambda_d I - \nabla^2) \Delta H = 0$ where $\lambda_d = 1 / L_{\text{screen}}^2$ ($L_{\text{screen}} = 1200\,\text{m}$, i.e. 12 coarse cells) with zero-flux Neumann boundary on a $4 L_{\text{screen}}$ halo.
   - Discretized as a symmetric positive-definite 5-point M-matrix, guaranteeing the **Discrete Maximum Principle** (0.00 m ringing overshoot).
   - **Path A Backend:** `scipy.sparse.linalg.spsolve` (direct LU) for exact reference parity; C++20 uses matrix-free 2D Geometric Multigrid (GMG V-Cycle).
3. **Stage 3 — Detail Preservation:**
   - $H_{\text{final}}(\mathbf{x}) = (1 - M_{\text{river}}(\mathbf{x}))[H_{\text{orig}}(\mathbf{x}) + \text{Bicubic}(\Delta H_{\text{coarse}}, \mathbf{x})] + M_{\text{river}}(\mathbf{x})[h_{\text{river}}(\mathbf{x}) - D_{\text{bed}}(\mathbf{x})]$.

### 2.3 Discrete Bidirectional Solver & Escalation Ladders
- **Damped Log-Domain LBP:** Damping $\alpha \in [0.4, 0.7]$ (default `0.5`). Convergence bound $|\Delta m| < 10^{-4}$ within 64 sweeps.
- **Mooij–Kappen Spectral Contraction Bound:** Non-backtracking edge Jacobian $A_{i \to j, k \to l} = \tanh(|J_{ji}|)\,\delta_{i,l}\,\mathbf{1}_{k \neq j}$ must satisfy $\rho(A) < 0.95 < 1.0$. For `riverland_feudal_valley.json`, $\rho(A) = 0.5861$.
- **Min-Cost Trade Flow (MCF):** Fixed-point millunit (`* 1000` int64) capacities/costs with artificial unmet-deficit slack $s_v^{(k)} > 0$ at penalty $C_{\text{deficit}}^{(k)} \gg \max c_e$.
- **Escalation Ladder (evaluated when $g = 1.0$ leaves $E_{\text{deficit}}(v) > \tau_{\text{escalate}}$):**
  - Rank 1: `inject_aquifer_oasis` (L0/L1 moisture halo)
  - Rank 2: `inject_mineral_trade_route` (L2 vein + A* caravan route)
  - Rank 3: `carve_exotic_river` (Tree-PAVA + Screened Poisson gorge)
  - Rank 4: `attach_genre_anomaly` (IR-permitted tech/magic tag)
  - If all tiers are blocked by hard locks or genre tags: emit `UNRESOLVED_HOTSPOT` and clamp cleanly.

---

## 3. Extra Research & UE5 PCG Integration Notes

### 3.1 Python Prototyping Parity with C++20
- **SciPy `spsolve` vs C++20 GMG:** On a $129 \times 129$ grid, SciPy sparse LU solves in ~15–90 ms (matching `WorldgenResearch.pdf` Section 3.2 benchmark of 93.53 ms). This lets us tune $L_{\text{screen}}$, $\varepsilon_{\min}$, and $\omega_c$ interactively at 10+ Hz before porting the matrix-free GMG V-Cycle.
- **SciPy MCF (`scipy.sparse.csgraph.min_cost_flow` / `scipy.optimize.linprog`):** Note that `scipy.sparse.csgraph` does not include a standalone `min_cost_flow` in all versions; `scipy.optimize.linprog(..., method="highs")` on a sparse incidence matrix or a clean Python successive-shortest-path / Network Simplex in `causal.py` gives exact integer-millunit parity with the C++20 CSR Network Simplex.

### 3.2 Unreal Engine 5 PCG Target Alignment (Milestone 4)
Keeping **UE5 PCG (5.6–5.8+)** as the primary 3D target imposes three concrete design habits even during Path A:
1. **Strict Metric-to-Centimetre Boundary:** Core solver always operates in **metres** (`100 m` coarse cell, `64 m` L4 chunk, `1200 m` screening length). Only the future UE5 PCG adapter scales coordinates by `× 100.0` into Unreal centimetres.
2. **Large World Coordinates (LWC):** Every chunk carries a `double[3]` global origin anchor plus `float32` chunk-local offsets, mapping 1:1 to UE5 `FVector` (double precision) minus `World->OriginLocation`.
3. **SoA Point-Cloud Readiness:** L4 instance outputs (`asset_id`, `pos_local_m`, `rot_quat`, `scale`, `bounds_half_m`, `steepness_deg`, `seed`, `provenance_id`) map directly to UE5.6+ `UPCGBasePointData` (`SetNumPoints`, `BoundsMin/Max`, `Density`, `Steepness`, `Seed`).

---

## 4. Parameter Calibration Log (Update as Path A Tunes Constants)

| Parameter | Spec Default | Tuned Path A Value | Notes / Observed Feel |
| --- | --- | --- | --- |
| `coarse_grid_n` | `129` | `129` | 12.8 km × 12.8 km at 100 m/cell |
| `sp_screen_length_m` | `1200.0` | `1200.0` | Verified on Uphill River (`87.94 ms` `spsolve`, `1.85e-15` rel residual, `392.12 m` max carve, smooth valley) |
| `pava_eps_min_upland` | `0.002` | `0.002` | Verified monotonic (`pava_monotonic_ok=true`, 89 river cells) |
| `lbp_damping_alpha` | `0.50` | `0.50` | Converges in `14` sweeps (`lbp_max_delta=9.62e-05`, `13.83–14.04 ms` total causal solve) |
| `stiffness_kappa[0..3]` | `[100, 20, 5, 1]` | `[100, 20, 5, 1]` | Desert City (`40,000` pop at `g=1.0`) triggers Rank 1 `artesian_aquifer_oasis` cleanly |
