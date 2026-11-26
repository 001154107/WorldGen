# Expanded Path A Prototype Plan — Schema-Driven Design-Time Generation & Homeostatic Game-Time Simulation

## Goal Description
Per [AGENTS.md](file:///d:/WorldGen/.agent/AGENTS.md) and [Context.md](file:///d:/WorldGen/docs/Context.md), we are **deferring C++20 implementation** until the mathematical and systemic mechanics of the **Dual-Tier (Design-Time vs. Game-Time) Causal Worldgen Harness** are proven stable, rich, and strictly schema-driven in our Python (`numpy` + `scipy`) + HTML5 Canvas Path A sandbox.

Right now, `prototype/` handles baseline terrain warping (*Uphill River*), 10-entity LBP/MCF + *Desert City* escalation, and 4 abstract persistence unit triggers. This plan expands `prototype/` into a **complete end-to-end world simulation testbed** where an AI Agent (or designer) only needs to author/swap a **declarative JSON Causal IR schema** to generate any genre's world from macro climate down to individual NPC families, and then step into **Game-Time** to test ecological/economic stability and homeostatic player-edit compensation & pruning.

---

## User Review Required

> [!IMPORTANT]
> **Key Architectural Boundary — Zero Genre Hardcoding:**
> Every biome color, weather band, flora/fauna species, POI rule, road/bridge/tunnel threshold, commodity recipe, NPC profession, naming table, and persistence hook will be read strictly from the JSON IR schema (`prototype/data/*.json`). To prove this, we will test with **two contrasting genre schemas** (*Riverland Feudal Valley* vs. *Arid Caravan Canyon*) using the exact same Python solvers.

> [!NOTE]
> **Prototype Schema Isolation:**
> Until we enter C++20 Phase 1, the expanded schema contract will live in `prototype/schemas/world_ir.schema.json` (preserving `docs/WorldgenResearch.pdf` untouched and keeping root `schemas/` clean for the eventual C++20/FlatBuffers Phase 1 lock).

---

## System Architecture: Design-Time vs. Game-Time Split

```mermaid
flowchart TD
    IR["AI-Authored JSON Schema<br/>(world_ir.schema.json)"] --> DT

    subgraph DT["DESIGN-TIME PIPELINE (Pre-Game Bake & ControlNet Authoring)"]
        S0["Stage 0: World Frame, Winds & Orographic Weather"] --> S1
        S1["Stage 1: Terrain, D8 Hydrology & ControlNet PAVA/Poisson"] --> S2
        S2["Stage 2: IR-Driven Biomes"] --> S3
        S3["Stage 3: Ecology (Flora & Fauna Densities + Animal Routes)"] --> S4
        S4["Stage 4: POIs, Towns & L4 Building Lots"] --> S5
        S5["Stage 5: Least-Cost Roads, Trails, Bridges & Tunnels"] --> S6
        S6["Stage 6: Multi-Commodity MCF Economy & Named NPCs/Families"]
    end

    DT -->|"Bake & Lock World Snapshot"| GT

    subgraph GT["GAME-TIME SIMULATION (Lightweight Ledger + Homeostatic Persistence)"]
        TICK["Coarse Ledger Tick (dt hours)<br/>Ecology growth, NPC route transit, market stock/price"]
        ACT["Player Action (Steal Bow, Burn Farm, Blow Bridge, Overhunt, 10k Rocks)"]
        DL["DeltaLedger: ReversionPressure decay + Compensation + Resolution Hooks -> 0 B"]
        TICK <--> DL
        ACT --> DL
    end
```

---

## Proposed Changes

### 1. Schema Contract & Multi-Genre IR Fixtures
Extend our IR schema so an AI agent can define an entire world setting declaratively without editing solver code.

#### [NEW] [world_ir.schema.json](file:///d:/WorldGen/prototype/schemas/world_ir.schema.json)
Draft 2020-12 JSON Schema covering:
- **`planetary_config` & `weather_config`:** Topology (`flat`, `torus`), circumference (km), cell resolution (m), equator/pole temperatures, lapse rate (°C/km), prevailing wind vector `(deg, speed)`, orographic rain-shadow strength, seasonal temperature/rain amplitude.
- **`biomes[]`:** Temperature/precipitation/elevation/slope envelopes, display RGB color (for genre-accurate maps without hardcoded JS colors), flora/fauna carrying capacity multipliers.
- **`ecology_species[]`:** Flora variants (e.g. `temperate_oak`, `alpine_pine`, `oasis_palm`) and fauna species (e.g. `deer`, `wolves`, `mountain_goat`, `desert_oryx`), with `biome_affinities`, `water_affinity`, `slope_max_deg`, `intrinsic_growth_r`, `carrying_cap_per_km2`, `prey_species[]` / `predator_coupling`, and `migratory` flag (controls animal-trodden path generation).
- **`poi_rules[]` & `settlement_archetypes[]`:** Automated placement rules (`min_spacing_km`, `biome_weights`, `water_proximity_weight`, `resource_proximity_weight`, `slope_max_deg`), target population ranges, and **`building_templates[]`** (e.g., `smithy`, `hunter_cabin`, `farmstead`, `market_hall`, `mine_adit`, `river_dock`, `guardhouse`, `residence`) with metric footprint `[w, h]`, worker profession slots, and household capacity.
- **`routing_rules`:** Cost weights for `road` (stone/dirt trade highway), `trail` (desire path to mines/cabins), `animal_path`, `river_raft`, plus **`bridge_cost_vs_detour`** and **`tunnel_slope_threshold`** controlling when a bridge spans a river or a tunnel/pass cuts a steep ridge.
- **`commodities[]`, `entities[]`, `causal_links[]`, `escalation_ladders[]`:** Multi-commodity production/consumption rates, transport costs per route class, and ranked fallback escalation operators.
- **`npc_templates`:** Profession roles (`trader`, `farmer`, `miner`, `hunter`, `blacksmith`, `guard`, `ruler`), family size range, starting coin/inventory templates, customer/supplier relationship rules, and syllable tables for deterministic naming.

#### [MODIFY] [riverland_feudal_valley.json](file:///d:/WorldGen/prototype/data/riverland_feudal_valley.json)
Expand the existing 10-entity IR to include weather bands, biome colors, 4 flora/fauna species variants, building lot templates, routing/bridge/tunnel parameters, and NPC/household generation templates.

#### [NEW] [arid_caravan_canyon.json](file:///d:/WorldGen/prototype/data/arid_caravan_canyon.json)
A contrasting second genre IR (*canyon mesas, monsoon wadis, date-palm oases, desert oryx, dune scorpions, salt/spice mines, caravanserai hubs, camel/sand-skiff routes, water-baron rulers*) to verify zero medieval hardcoding.

---

### 2. Design-Time Multi-Stage Solver (`prototype/solvers/`)

#### [MODIFY] [terrain.py](file:///d:/WorldGen/prototype/solvers/terrain.py)
Expand Stage 0 & Stage 1:
- **Orographic Weather & Climate (`compute_climate_and_weather`):**
  - Compute temperature field $T(x,y) = T_{\text{lat}}(y) - \text{lapse} \cdot H(x,y)/1000$.
  - Sweep moisture along the IR `prevailing_wind` direction (semi-Lagrangian upwind advection): wind gains moisture over water/lowlands, precipitates on windward slopes ($\nabla H \cdot \mathbf{w} > 0$), and casts realistic **rain shadows** on leeward slopes.
- **Natural Hydrology (`extract_natural_rivers`):**
  - Run deterministic Priority-Flood depression filling + D8 flow accumulation on `elev_warped` so natural rivers and lakes emerge automatically from rainfall & terrain, merging seamlessly with any user-painted ControlNet river splines (repaired via existing `tree_pava_river_repair` + `solve_screened_poisson`).
- **Biome Classifier (`classify_biomes`):**
  - Score every cell against IR `biomes[]` envelopes to produce `biome_grid` + suitability weights.

#### [NEW] [ecology.py](file:///d:/WorldGen/prototype/solvers/ecology.py)
Implement Stage 3 (Ecology):
- Compute baseline carrying capacity $K_s(x,y)$ per IR flora & fauna species from biome affinities, moisture/river proximity, and terrain slope.
- Run damped spatial diffusion + discrete Lotka–Volterra trophic equilibrium passes (e.g., `flora -> herbivores (deer) -> predators (wolves)`) using IR `prey_species` and `carrying_cap_per_km2` until steady-state densities `species_grids[species_id]` converge.
- Generate **animal-trodden routes** between high-density grazing patches and nearest river/water cells.

#### [NEW] [routing.py](file:///d:/WorldGen/prototype/solvers/routing.py)
Implement Stage 4 (POI & Lot Placement) + Stage 5 (Infrastructure & Paths):
- **Automated POI & Settlement Placement (`place_pois_and_settlements`):**
  - Combine deterministic suitability heatmaps (mineral peaks for mines, forest-edge + deer proximity for hunter shacks, river confluences for ports/towns) with minimum-spacing inhibition + user ControlNet pins (modulated by `ai_direction_g`).
- **L4 Town Building & Lot Packer (`pack_settlement_lots`):**
  - For each settlement/POI, deterministically place its road/plaza spine and pack IR `building_templates[]` (`smithy`, `hunter_cabin`, `farmstead`, `dock`, `residence`, `keep`) with non-overlapping metric footprints `[x, y, w, h]` and terrain slope checks.
- **Multi-Modal A\* Pathfinding (`build_transport_network`):**
  - Compute least-cost paths over the `129×129` terrain + river grid:
    - **Roads** between towns/cities/ports (auto-placing **Bridges** when crossing river cells if bridge cost < detour; auto-placing **Tunnels/Mountain Passes** when crossing steep ridge pins if justified by trade volume).
    - **Trails / Desire Paths** linking towns to nearby mines, logging camps, and hunter shacks.
    - **Navigable River Segments** where discharge exceeds IR `navigable_discharge_m3s`.

#### [MODIFY] [causal.py](file:///d:/WorldGen/prototype/solvers/causal.py)
& **[NEW] [population.py](file:///d:/WorldGen/prototype/solvers/population.py)**
Implement Stage 6 (Pre-Game Economy & Individual NPCs):
- Upgrade `CausalSolver` to run **per-commodity integer-millunit Min-Cost Flow** across *all* IR commodities (`fresh_water`, `iron_ore`, `forged_tools`, `venison`, `timber`, etc.) over the **actual routed `routing.py` edge lengths and mode costs** (`river`, `road`, `trail`, `offroad`), plus Damped LBP & Escalation Ladders.
- **`population.py` (`generate_npcs_and_households`):**
  - Pre-bake named individual NPCs from `Hash(seed, settlement_id, idx)` assigned to specific **workplaces** and **residences** inside the town lots.
  - Link NPCs with explicit **Household/Family IDs** (spouses/dependents), **Ruler/Leader hierarchy** (mayor/lord/water-baron), **Customer/Supplier links** (blacksmith buys ore from trader, sells tools to hunter/farmer), **Starting Inventories**, and **Assigned Route IDs** for traders/hunters/miners.

---

### 3. Game-Time Lightweight Simulation & Homeostatic Persistence

#### [NEW] [simulation.py](file:///d:/WorldGen/prototype/solvers/simulation.py)
& **[MODIFY] [persistence.py](file:///d:/WorldGen/prototype/solvers/persistence.py)**
Implements the **Game-Time Ledger Engine** (active once the designer clicks *"Lock & Enter Game Time"*):
- **Lightweight Out-of-Render State:** No grid PDEs or A\* per tick—only compact numeric ledgers:
  - Per-settlement `stock[commodity]`, `price[commodity]`, `morale/prosperity`
  - Per-ecology-zone `(flora_biomass, herbivore_pop, predator_pop)` governed by discrete logistic growth + predation + hunting harvest
  - Per-NPC agent state: `pos_u` (`0.0–1.0` along assigned road/trail/river), `carrying_commodity`, `inventory`, `coin`, `status`
- **Homeostatic Player Interventions & Compensation Loops:**
  - Trigger targeted world actions at specific nodes/edges/patches:
    1. **Steal Hunter's Bow:** Hunter production drops; high `ReversionPressure` ticks down until hunter buys/crafts a replacement from town `timber`/`forged_tools` ledger and delta shrinks to `0 B`.
    2. **Burn Farm / Destroy Mill:** Compresses 64 charred micro-deltas into 1 L3 `REGROWING` flag; local food price spikes; nearby towns export food surplus via MCF until the farm regrows (`0 B`).
    3. **Raid/Kill Trader or Blow Bridge:** Sets bridge/edge `blocked = true` with `ReversionPressure`; active traders immediately reroute along alternate trails (raising transport cost/prices) until town rebuilds bridge & delta expires (`0 B`).
    4. **Overhunt Deer Patch:** Drops local deer density below equilibrium; wolf population dips and hunters shift radius or town imports meat until logistic ecology recovers homeostatically (`0 B`).
    5. **Abandon Camp / Drop 10,000 Rocks:** Validates Player Anchor Resets, trader loot migration, and `256`-entry (`8 KiB`) bounded Tier-0 clutter ring eviction (`0 B` WAL growth).

---

### 4. Interactive 2D Inspector & Server API (`prototype/server.py` & `prototype/static/`)

#### [MODIFY] [server.py](file:///d:/WorldGen/prototype/server.py)
- Support **IR Schema Hot-Swap** (`GET /api/schemas`, `POST /api/load_schema`).
- Separate Design-Time and Game-Time endpoints:
  - `POST /api/design/bake` (runs Stages 0–6 with ControlNet pins & `ai_direction_g`)
  - `POST /api/gametime/enter` (freezes Design-Time world into Game-Time ledgers)
  - `POST /api/gametime/tick` (`dt_hours` simulation step)
  - `POST /api/gametime/action` (targeted player intervention on selected settlement/route/patch)
  - `GET /api/settlement/<id>` (returns L4 building lots, named NPCs, families, relationships, inventories, and local stock/price ledger)

#### [MODIFY] [index.html](file:///d:/WorldGen/prototype/static/index.html), [style.css](file:///d:/WorldGen/prototype/static/style.css), [app.js](file:///d:/WorldGen/prototype/static/app.js)
- **Schema Switcher:** Dropdown to hot-swap `Riverland Feudal Valley` $\leftrightarrow$ `Arid Caravan Canyon`.
- **Mode Switch:** **Design-Time Mode** (ControlNet brushes, `g` slider, stage timing breakdown) vs. **Game-Time Mode** (`Play/Pause`, `+1h/+6h/+24h/+7d` steppers, live moving NPC dots on roads/rivers, ecology & price sparklines/counters).
- **Rich Map Layers & Overlays:** Toggle `Elevation`, `ΔH Warp`, `Precipitation & Wind Arrows`, `Temperature`, `Biomes`, `Flora Density`, `Fauna Density`, plus vector overlays for **Rivers**, **Roads**, **Trails**, **Bridges (square markers)**, **Tunnels (triangle markers)**, **Animal Paths**, **Trade Flows**, and **Tension Hotspots**.
- **Town / POI Drill-Down Drawer:** Clicking any town/POI on the canvas renders its **L4 Building Lot Layout** + **Named NPCs, Families, Rulers, Inventories & Customer Links** + **Targeted Action Buttons** (*Steal Bow*, *Burn Farm*, *Blow Bridge*, *Overhunt Patch*, *Raid Trader*, *Drop 10k Rocks*).

---

## Verification Plan

### Automated Tests (`prototype/tests/`)
1. **Schema Validation & Multi-Genre Hot-Swap (`test_schema_hotswap.py`):**
   - Validate both `riverland_feudal_valley.json` and `arid_caravan_canyon.json` against `world_ir.schema.json` (plus Mooij–Kappen $\rho(A) < 0.95$).
   - Verify full Stages 0–6 bake succeeds cleanly on both schemas using identical solver code, producing distinct biomes, species, buildings, routes, and NPC professions.
2. **Design-Time Causal & Routing Tests (`test_design_pipeline.py`):**
   - Verify rain-shadow precipitation drop on leeward side of central ridge.
   - Verify *Uphill River* PAVA + Screened Poisson convergence and *Desert City* Escalation Ladder.
   - Verify A\* routing creates connected roads/trails with bridge markers at river crossings and valid non-overlapping L4 building lots + named NPC families/relationships.
   - Assert **bit-identical determinism** across two independent full bakes with the same seed.
3. **Game-Time Homeostatic Equilibrium & Compensation (`test_gametime_homeostasis.py`):**
   - Run 30-day (`720 h`) unperturbed Game-Time tick loop and verify bounded stability (no `NaN`, no negative stock, no population explosion/extinction oscillation).
   - Run targeted interventions (**Steal Bow**, **Burn Farm**, **Blow Bridge**, **Overhunt Deer**, **10,000 Rocks**) and assert: (a) measurable economic/ecological compensation occurs during active delta lifetime, and (b) after expiry, deltas prune back to `0 B` (or 32 B L3 flag) while world equilibrium recovers.

### Manual & Live Verification
- Run `python -m unittest discover -s prototype/tests -v` after each phase.
- Start `python prototype/server.py --port 8765`, inspect API payloads & UI state transitions across both schemas, Design-Time baking, Town Lot/NPC inspection, and Game-Time simulation ticks.
