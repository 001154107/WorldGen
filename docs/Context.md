# procedural worlds

## The Breif

Most procedural worlds feel hollow because they lack **causal provenance**. Standard algorithms like Perlin noise or basic Wave Function Collapse (WFC) only care about *spatial adjacency*—whether a tree looks right next to a rock—not *why* a hunter’s cabin sits on the edge of a forest or how a blacksmith gets his iron.

Your diffusion framing solves this. In terrain diffusion, a system iteratively resolves local detail while staying locked to a global structure. Applying that to an entire world means shifting from **pixel/heightmap diffusion** to **Hierarchical Constraint Diffusion**—where an AI designs the causal rulebook, and a deterministic solver diffuses those rules across scales.

---

### 1. The AI’s Role: Rule Compiler, Not World Painter

If you ask an AI to generate a world directly, it hallucinates, runs too slowly, and breaks spatial consistency. Instead, the AI acts as the **Artistic Director and Rule Compiler** offline (at design time).

You feed the AI a high-level creative brief (e.g., *"Low-fantasy riverland kingdom, scarce iron, harsh winters"*). The AI outputs a **Causal Dependency Graph**—a structured schema of:

* **Entities & Resources:** Deer, iron ore, timber, guards, blacksmiths, rafts.
* **Production/Consumption Rules:** A blacksmith requires `X` iron/month; 12 households require `Y` food/month.
* **Spatial & Biome Affinities:** Bears require caves + fish; hunters require forest edge + town proximity.
* **Asset Bindings:** Tags that map semantic roles (`Hunter`, `Low Wealth`, `Temperate`) to 3D asset pools (bows, drying racks, venison).

Once the AI compiles this rulebook, you lock it in. The actual world generation runs deterministically at engine speed.

---

### 2. The Multi-Scale Diffusion Stack

To avoid simulating every arrow in every cabin across a massive map, you split the world into Levels of Detail (LODs). Each layer acts as the **conditioning signal** for the layer below it.

| LOD Layer | Domain | Global Constraint (Top-Down) | Local Rule (Adjacency) | Computation Timing |
| --- | --- | --- | --- | --- |
| **L0: Macro** | Tectonics, Climate, Hydrology | Elevation gradients, rainfall, ocean basins | Rivers flow downhill; tributaries merge | **Pre-baked** (Whole world) |
| **L1: Ecology** | Biomes, Flora, Fauna | Temperature/moisture bands, carrying capacity | Bears spawn near rivers + rocky caves; wolves follow deer | **Pre-baked** (Low-res grid) |
| **L2: Geopolitics** | Kingdoms, Cities, Trade | Resource distribution, navigable river networks | Capitals form at river deltas/lakes; mines form in mountains | **Pre-baked** (Sparse graph) |
| **L3: Settlement** | Towns, Economies, Factions | Trade volume, local food surplus, threat level | 12 households = 1 blacksmith, 2 guards, 1 hunter, 1 dock | **Region Load** (Chunked) |
| **L4: Micro** | Buildings, NPCs, Items | Household wealth, profession, family size | Hunter’s hut gets bow, arrows, leather, firewood | **Just-In-Time** (On approach) |

---

### 3. True Diffusion: Bidirectional Relaxation

A basic top-down pipeline breaks easily. If L0 places a forest with no mountains nearby, and L3 tries to spawn a blacksmith, the chain snaps.

To make it behave like real diffusion, the solver needs **iterative relaxation passes** (message passing) between adjacent layers before locking the state:

1. **Forward Pass (Supply):** L0/L1 generates the river, mountain, forest, and deer. L2 sees the mountain has iron and the river is navigable, so it places a mining town upstream and a woodland town downstream.
2. **Backward Pass (Demand):** The woodland town’s local rules say it needs guards because of the nearby wolves/bears. Guards need armour, so the town emits an `Iron Demand` signal.
3. **Denoising / Resolution:** The solver checks if the `Iron Demand` can be satisfied via the river graph. Because the mining town exists upstream, a **Trader Raft** route is solidified between them. If *no* iron existed within range, the solver would "denoise" the conflict by downgrading the town's guards to wooden spears and leather armour—preserving world logic automatically.

---

### 4. The Shortcuts That Make It Scale

Generating a living world at this depth is computationally cheap if you use three specific shortcuts:

* **Store the *Why*, Generate the *What* Later (Lazy Micro-Generation):** You never store the coordinates of baskets and arrows on disk. You only store the resolved L3 ledger: `Building_04 = {Role: Hunter, Wealth: 0.3, Prey: Deer, Fuel: Wood}`. When the player walks within 100 metres, a fast local grammar/WFC solver reads that ledger and deterministically populates the interior.
* **Hybrid Field + Graph Substrate:** Represent physical layers (L0–L1) as lightweight 2D tensors (grids of elevation, moisture, deer density). Represent human layers (L2–L3) as a **sparse directed graph** (nodes = towns/mines, edges = rivers/roads with flow capacity). Solving a 10,000-node economic graph takes milliseconds.
* **Deterministic Seed Inheritance:** Every child entity hashes its random seed from its parent's resolved state (`Hash(WorldSeed + TownID + BuildingID)`). If you walk away and come back later, the exact same bow is sitting on the exact same table—zero memory overhead.

---

### 1. Dynamic Persistence as Homeostatic Garbage Collection

Most open-world engines face a bad trade-off: either store every moved cup forever (causing save bloat and lag) or hard-reset entire zones every 72 hours (breaking immersion). Your persistence score reframes this as **homeostasis**—the world actively pushes back toward equilibrium and cleans up its own memory.

Instead of ticking every delta every frame, you compute a **Reversion Pressure** score when an edit is made, then evaluate it lazily (`ElapsedTime * Pressure`) only when the player returns or during a coarse regional economic tick:

$$\text{Reversion Pressure} = \text{Utility Tension} + \text{NPC Exposure} + \text{Physical Entropy}$$

* **Utility Tension:** Does this edit break an active L3 rule? Stealing a hunter's bow breaks `Hunter -> Needs Bow`, creating massive tension. Dropping a pebble in an empty field breaks zero rules.
* **NPC Exposure:** Foot traffic and local population density. An item left on a market road has high discovery probability; an item buried in a cave has almost zero.
* **Physical Entropy:** Environmental decay—fires burn out, unmaintained timber rots, footprints wash away in rain.
* **Player Anchor (Reset):** Whenever the player enters a chunk, nearby player-owned deltas refresh their stability timer. Your active base stays intact; an abandoned camp slowly gets reclaimed.

When a delta's persistence hits zero, it doesn't just vanish—it triggers a **Resolution Hook** before deleting itself from disk:

| Player Action | Driving Pressure | Lifespan | Resolution Hook on Expiry | Final Storage Cost |
| --- | --- | --- | --- | --- |
| **Steal hunter's bow** | High Utility Tension | Hours / Days | Hunter buys or crafts replacement; town ledger decrements wood/coin; delta deleted | **0 bytes** (reverts to seed) |
| **Abandon camp near town** | Moderate NPC Exposure + Entropy | Weeks | High-value loot migrates to local trader's stock pool; tent/fire deleted | **~16 bytes** (1 trader item ID) |
| **Burn a farm's crops** | Extreme Utility Tension | Seasons | Micro-deltas (charred stalks) compress upward into 1 L3 ledger state (`Farm_02: Regrowing`); food prices spike | **~32 bytes** (macro flag only) |
| **Drop a rock in a remote field** | Near-zero across all factors | Very Long | Stays until region clutter cap triggers silent pruning | **Capped** (see below) |

#### One Trap to Catch Early: The "10,000 Rocks" Problem

If low-pressure edits in empty areas get near-infinite persistence, a player dropping junk across the wilderness will silently balloon the save file.

The fix is separating **Systemic Persistence** (how fast the world reacts) from **Significance Budget** (whether it deserves disk space). Give every region a fixed ring buffer for inert, low-value deltas (say, 256 slots per km²). Once a player leaves the region and exceeds that budget, the oldest, lowest-significance clutter (loose stones, dropped twigs) silently evicts first—while high-significance edits (a hidden chest, a carved landmark, a burned farm) live in a protected tier.

---

### 2. ControlNet-Style World Direction

Applying ControlNet logic to world generation means treating the user's sketch as a **multi-channel spatial conditioning tensor** rather than a rigid heightmap. The creator paints intent across separate semantic layers:

* **Geometry Splines:** Rivers, coastlines, mountain ridges, canyons.
* **Biome & Resource Brushes:** Dense forest, iron veins, fertile floodplains, volcanic rock.
* **Graph Pins:** Locked settlements, ruins, capitals, or faction borders.

#### What the "AI Direction" Slider Actually Controls

In image diffusion, a guidance slider balances prompt adherence against visual coherence. In your pipeline, it controls **Causal Warping vs. Soft Guidance**—specifically, how the solver handles contradictions in the user's sketch:

| Slider Setting | Solver Behaviour | Example: User paints a large city in an arid desert |
| --- | --- | --- |
| **0.0 (Pure Seed)** | Ignores canvas; runs AI rulebook from scratch | Cities only emerge naturally along rivers and coastlines |
| **0.5 (Collaborative)** | Brushstrokes act as soft attractors; physics and economics can bend or shift them | The solver nudges the city closer to the desert edge or shrinks it into a modest caravan outpost |
| **1.0 (Strict Author)** | Painted pixels are frozen hard constraints; the bidirectional solver must **warp the rest of the world to justify them** | The city stays locked in place; the solver forces an underground aquifer, an oasis, or high-value trade routes to make the city causally valid |

That **1.0 Causal Justification** mode is the killer feature. If a designer draws a river across flat terrain, the solver doesn't throw an error or make water flow uphill—it carves a subtle valley and raises highlands at the source so hydrology stays physically honest.

Because your L0–L3 layers are decoupled, editing the canvas doesn't require regenerating the whole world. Painting a new mountain range only triggers **local inpainting** across its affected causal cone (its watershed and connected trade edges), letting you iterate quickly and then drop straight into L4 gameplay.

---

### The Unifying Insight: One Override Layer for Everything

The cleanest part of combining these two ideas is that **ControlNet brushstrokes and player edits are mathematically identical**.

Both are sparse conditioning overrides sitting on top of the deterministic base seed:

* A **Creator Brushstroke** is simply a conditioning override with `Persistence = Infinite`.
* A **Player Action** (building a camp, damming a stream, burning a mill) is a runtime conditioning override with a **decaying Persistence score**.

If you build both on the exact same override stack, the editor and the live game share one unified architecture. When a player builds a permanent homestead and maintains it, the surrounding L3–L4 rules naturally adapt around it—just like a ControlNet pin—and if they abandon it, the conditioning weight decays back to zero until the base seed reclaims the land.

You do **not** need to build a custom game engine. Building a renderer, physics solver, and asset streamer from scratch will eat years before your world generator ever runs.

The practical architecture is a **three-tier decoupled stack**—the same philosophy behind modular procedural engines that separate topological graph solving from mesh synthesis and rendering. You keep the causal brain completely headless and engine-agnostic, and treat Unreal, Godot, or Minecraft as interchangeable visual terminals.

---

### 1. The Practical Split: Three Isolated Layers

The cleanest boundary separates **what the world means** (headless harness) from **what the world looks like** (game engine) and **who writes the rules** (AI agent).

| Layer | Where It Lives | Core Responsibility | Hard Boundary (What It Never Does) |
| --- | --- | --- | --- |
| **1. AI Agent (Rule Compiler)** | Offline / Authoring Tool (LLM + Schema Validator) | Compiles artistic briefs into causal JSON rulebooks, maps semantic roles to engine asset tags, and debugs solver deadlocks | Never runs in the game loop, never places raw 3D coordinates, and never generates unvalidated engine code |
| **2. Worldgen Harness (The Brain)** | Standalone Native Library (Rust or C++ DLL / Local Daemon) | Runs L0–L3 bidirectional diffusion, ControlNet warping, economic ledgers, and dynamic persistence decay; serves deterministic L4 chunk manifests | Knows nothing about shaders, meshes, collision physics, or frame rates |
| **3. Engine Adapter (The Shell)** | Lightweight Plugin inside Unreal, Godot, or Minecraft | Requests chunk manifests, spawns native assets/terrain, runs real-time physics/NPCs, and streams player `DeltaEvents` back to the harness | Never alters causal rules or runs macro-economic logic |

---

### 2. What the AI Agent Actually Needs to Do

To keep this fast, cheap, and deterministic, you don't want a giant agent improvising the world live. You only need the AI to excel at **four narrow, verifiable jobs**:

1. **Structured Rule Compilation:** Taking a creative prompt plus a strict JSON Schema and emitting a balanced causal graph—resource recipes, biome affinities, population ratios, and escalation operators (like our aquifer or trade-caravan fallbacks). A deterministic validator checks the output for infinite loops or dead-end resources before the harness ever loads it.
2. **Asset Registry Mapping:** Reading a lightweight inventory exported from your target engine (every mesh, prefab, or block palette with its physical dimensions and tags) and binding abstract roles like `Hunter_Clutter_Poor` or `Temperate_Hardwood` to real engine IDs.
3. **Solver Telemetry Debugging:** When your ControlNet canvas creates an "Unresolved Tension Hotspot," the AI reads the solver's error log and suggests rule tweaks or bridging entities instead of forcing you to hand-edit weight matrices.
4. **Seeded Micro-Flavour (Optional):** Writing parameterised templates for town names, tavern signs, or NPC dialogue hooks that read directly off the solved L3 ledger (`"Iron's dear this winter since the upstream mine flooded"`).

---

### 3. How the Harness Plugs Into Real Engines

The harness communicates over a single **Chunk & Delta Contract** (e.g., FlatBuffers or Protobuf). When the player walks into a zone, the adapter asks `GetChunk(x, z, lod)` and gets back height tiles, river/road splines, and a flat list of semantic points (`Position, Rotation, RoleTag, DeterministicSeed, ActiveDeltas`).

Here is how that thin adapter maps to each target engine:

* **Unreal Engine 5 (Best AAA Fit):** Unreal's **Procedural Content Generation (PCG) Framework** already operates on the exact primitives your harness outputs—partitioned hierarchical grids, splines, tagged point clouds with custom attributes, and runtime generation radii. Your C++ adapter feeds harness point clouds and splines directly into a UE PCG Graph, letting Unreal handle GPU execution, Nanite vegetation, and World Partition streaming.
* **Godot 4 (Cleanest Indie Fit):** Compile your Rust/C++ harness as a **GDExtension** so it runs inside Godot's process with zero network overhead. On background threads, the adapter reads chunk payloads and translates them into `Terrain3D` tiles, `MultiMeshInstance3D` foliage batches, and instanced `.tscn` building scenes.
* **Minecraft Java Edition (Needs a Mod, Not Just Datapacks):** Vanilla Minecraft datapacks drive worldgen via JSON density functions and Jigsaw template pools, which are strictly one-way and stateless. To support bidirectional warping and dynamic persistence, your adapter needs to be a lightweight **Fabric or NeoForge mod** talking to your harness over JNI or local IPC—writing heightmaps and NBT structures on chunk load, and hooking block-break or chest-loot events to send `DeltaEvents` back to the harness.

---

### 4. The Two Places Decoupling Hurts (And How to Solve Them)

Complete separation between game logic and engine runtime always hits two real-world snags once you leave the drawing board:

* **The Footprint Blindspot:** Your headless harness cannot arrange a compact village around a river bend if it doesn't know whether a blacksmith's forge is a 6 m × 8 m Unreal mesh or an 11 × 15 block Minecraft schematic.
* *Fix:* **Asset Metadata Handshake.** The engine adapter exports a tiny JSON manifest listing each asset's bounding box, entrance socket, and slope tolerance. The harness solves spatial packing using those real boxes without ever loading a single texture or polygon.

* **The Live NPC Handoff:** Real-time collision, pathfinding, and combat must live inside the game engine's physics tick—you cannot run them cleanly inside a decoupled harness.
* *Fix:* **Bubble Hydration.** Outside a ~150 m radius around the player, NPCs exist only as statistical ledger rows in the harness. When the player enters a chunk, the adapter hydrates those rows into live engine actors (spawning the hunter on his routine); when the player leaves, surviving states serialise back into sparse deltas.

---

### 5. A Sane Build Order (MVP Without the Engine Rabbit Hole)

If you try to hook up Unreal, an LLM, and a 3D physics world on day one, debugging becomes impossible because you won't know if a bug is in your causal maths, your AI prompt, or your engine plugin. Build it in four testable milestones:

1. **Headless 2D Core + Canvas (Weeks 1–3):** Write the L0–L3 solver and persistence engine in Rust or C++ with a barebones 2D debug visualiser. Paint rivers, mountains, and desert cities as coloured lines and dots, and verify that bidirectional warping and persistence decay behave properly before touching 3D.
2. **AI Rule Compiler CLI (Week 4):** Hook up an LLM behind a strict JSON Schema validator to generate and hot-reload rulebooks into your 2D viewer. Test switching genres (e.g., feudal riverland vs. arid canyon frontier) without changing a single line of solver code.
3. **Lock the Chunk & Delta Protocol (Week 5):** Define the binary/JSON contract for `ExportAssetManifest`, `RequestChunk`, and `PushDeltaEvent`.
4. **First Vertical-Slice Adapter (Weeks 6–8):** Pick *one* engine—Godot for fastest iteration or Unreal PCG for visual scale—and build a greybox adapter using simple coloured boxes for hunters, cabins, and bows. Prove the full closed loop: sketch on canvas → walk into 3D village → steal the bow → leave and advance time → return to see the replacement and updated town ledger.

If you decide to target Unreal for that first adapter, [this overview of Procedural Content Generation in Unreal Engine 5.7](https://www.youtube.com/watch?v=bgxVHKSdL4M) shows how UE's native splines, hierarchical grids, and custom PCG data types line up directly with the point-cloud outputs of a headless worldgen harness.

A finite, closed-loop planet isn't just viable for this architecture—it is **strictly better** than a near-infinite flat world for bidirectional causal diffusion.

On an infinite plane, global rules eventually break down. You can't run a closed hydrological cycle, simulate real resource scarcity, or pre-bake an L2 trade graph across infinite space. You'd be forced to chop the world into artificial regional boxes (say, 50 km × 50 km) and cap how far rivers or trade routes can influence each other.

On a closed planet, global conservation laws actually work. Prevailing winds, rain shadows, ocean currents, and maritime trade loops wrap naturally with zero edge artefacts, and your L0–L2 pre-bake memory stays fixed and predictable no matter how far the player walks.

---

### 1. The Topology Catch: Torus vs. Sphere

Your instinct to stitch borders and share chunk data is spot on, but there is one geometric catch worth designing around early.

If you take a flat square map and simply wrap left-to-right and top-to-bottom, you don't get a sphere—you get a **torus (a donut)**. Walking north past the top edge won't carry you over the North Pole and down the opposite side of the planet; it will spit you straight out at the South Pole.

To make circumnavigation feel physically honest, you have three main topologies to choose from:

| Topology | How Edges Wrap | What Happens Walking North Forever | Engine Complexity |
| --- | --- | --- | --- |
| **Torus** | Simple modulo (`x % W`, `z % H`) | Wraps straight to the bottom edge. To avoid jarring climate jumps, you have to mirror climate (equator in the middle, arctic ring at both edges) | **Lowest** — zero rotation, zero distortion |
| **Cylinder** | East–West modulo (`x % W`) only | Hits an impassable polar ocean or infinite ice sheet at the North and South caps | **Low** — matches standard flat-grid engines cleanly |
| **Cube-Sphere** | 6 flat square faces stitched into a cube, projected onto a sphere | **True polar crossing** — you walk over the North Pole face and descend the opposite longitude seamlessly | **Moderate** — crossing a face seam rotates your local compass/grid by 90° |

The **Cube-Sphere** is the sweet spot if you want genuine pole-to-pole circumnavigation without polar pinching (where latitude/longitude grid squares crush into tiny triangles at the poles). Because each of the 6 faces is a standard square chunk grid, your terrain solver, ControlNet canvas, and engine adapters still work on flat 2D arrays—they just consult a tiny 6-face adjacency lookup table whenever a river, trade edge, or player crosses a face border.

---

### 2. Shared Border Chunks & Invisible Crossing

Your idea of aliasing edge chunks so edits persist from either direction is rock solid. In engine terms, you achieve this by separating **Canonical Chunk Storage** from **Visual Ghost Rendering**:

* **One Canonical ID:** The chunk at the eastern edge (`x = W - 1`) and the chunk visible just past the western seam (`x = -1`) point to the exact same `ChunkID` in your headless harness. Break a block, drop a rock, or burn a barn near the seam, and you mutate that single record—both sides stay 100% synchronised with zero duplication.
* **Halo Rendering:** As the player approaches a border, the engine adapter renders a strip of chunks from the wrapped side (matching the view distance, e.g., 2–4 km) right past the seam so the horizon stays completely unbroken.
* **Floating Origin Beats "Teleporting":** A finite loop prevents coordinates from shooting off toward infinity, which kills extreme Far Lands bugs—*but* standard 32-bit floats (`float32`) still start jittering visually around **8–16 km** from `(0, 0, 0)`. If a designer builds a 500 km planet, you'll hit float jitter long before reaching the edge unless the engine adapter also uses a **Floating Origin** (periodically re-centring `(0, 0, 0)` on the player's current chunk) or 64-bit world coordinates.

Here's the neat payoff: once you implement a Floating Origin, you don't even need a special "edge teleport." The player stays near `(0, 0, 0)` at all times, and the world simply streams wrapped `ChunkID`s smoothly underneath their feet.

---

### 3. Scaling From Micro-Planet to Continent Without Rewriting Rules

To let a designer dial the planet size up or down at creation time—from a cosy 16 km circumference up to a massive 2,000 km world—your AI Director's rulebook just needs to split its parameters into two measurement scales:

* **Normalised Planetary Coordinates (0.0 to 1.0):** Use relative latitude for insolation, prevailing wind belts, and baseline temperature (`0.0` at the equator, `1.0` at the poles). Shrink the planet, and the climate gradient naturally compresses—meaning a short hike north moves you smoothly from temperate woodland into pine taiga and then barren Arctic tundra.
* **Fixed Metric Constants (Metres & Kilometres):** Keep physical and human scales locked in absolute metric units—river widths, deer territory radii, maximum daily raft travel (~30 km), and village spacing.

When you shrink the planet, the solver doesn't scale houses down into dollhouses; it simply fits fewer kingdoms and towns across each climate band before hitting the tundra, where low food yield automatically thins out settlements into isolated trappers' outposts and sparse coastal whaling camps.

---

### 4. What If a Designer *Does* Want Near-Infinite Worlds?

You can still support an open-ended "infinite" mode using the exact same harness—just flip the topology flag from **Closed Manifold** to **Sliding Macro-Tiles**:

1. Divide the infinite plane into large **Macro-Regions** (e.g., 64 km × 64 km) generated on demand as the player nears their borders.
2. Bind climate to an unbounded or periodic function of the North–South coordinate (e.g., heading north steadily cools the climate until you cross into permanent glacial ice sheets, or cycles through repeating latitude bands).
3. Run bidirectional diffusion across a 3×3 neighbourhood of Macro-Regions around the player, freezing already-visited regions as hard ControlNet pins so newly generated regions adapt causally to what the player already explored.

Keeping the topology abstract behind a single `NeighbourQuery(chunk_id, direction)` interface means your solver code never actually cares whether it's running on a Cube-Sphere planet, a Torus, or an infinite sliding grid—it just asks the topology layer who its neighbours are and diffuses across them.

You do **not** need to design or train a custom real-time neural diffusion model for towns, economies, or player pins. In fact, training one would break the whole point of your AI Director—because neural weights are frozen black boxes that can't adapt on the fly when a designer invents a new fantasy economy or sci-fi rulebook.

The confusion comes from the word **diffusion** doing two completely different jobs in this stack:

1. **Neural Diffusion (Continuous Geography Only):** This is what Alexander Goslin's *Terrain Diffusion* (*InfiniteDiffusion*, SIGGRAPH 2026) does. It uses consistency-distilled neural networks trained on real Earth elevation and climate datasets (ETOPO, WorldClim) to stream seamless, seed-consistent heightmaps in real time—generating a 46 km tile in ~0.66 seconds on a consumer GPU. You **reuse** a pre-trained model like this via C++ ONNX Runtime strictly for raw geography (L0).
2. **Mathematical & Symbolic Diffusion (Everything Else):** Biomes, rivers, towns, trade flows, NPC households, and player ControlNet pins run on a **non-neural, deterministic C++ solver**. It uses classical iterative relaxation—screened Poisson grids, min-cost flow graphs, damped belief propagation, and constrained grammars. It needs **zero ML training**, runs in milliseconds on a CPU, and executes whatever rules your design-time AI compiles.

You also never run global diffusion at 60 FPS. The runtime harness is **pull-based and event-driven**: it solves coarse planetary structure once, then runs tiny local relaxation passes on background threads only when the player enters an uncached chunk or drops a major world-altering pin.

---

### 1. System Architecture: The Four Core Modules

Before touching Unreal or Minecraft, you build four strictly isolated modules. The design-time AI lives completely outside the compiled C++ runtime.

| Module | Phase | Implementation | Primary Job | Latency Target |
| --- | --- | --- | --- | --- |
| **1. `RuleForge` (AI Compiler)** | Offline (Design Time) | LLM Agent + Deterministic Validator (Python/TS or Rust) | Turns a creative brief into a verified **Causal IR** rulebook + engine asset bindings | Seconds–Minutes (Offline) |
| **2. `FieldKernel` (Spatial Store)** | Runtime (Headless) | C++20 Library + ONNX Runtime (Optional L0) | Manages tiled, constant-memory height/climate/biome grids and executes continuous PDE warps | < 20 ms per coarse tile (Background) |
| **3. `CausalEngine` (Graph Solver)** | Runtime (Headless) | C++20 Library (Data-Oriented) | Runs L1–L3 bidirectional supply/demand relaxation, escalation operators, and L4 local packing | < 15 ms per chunk stream-in |
| **4. `DeltaLedger` (Persistence)** | Runtime (Headless) | C++20 Spatial Hash + SQLite/Binary Log | Stores ControlNet pins (infinite persistence) and player edits (decaying persistence) with lazy evaluation | < 0.5 ms per player event |

---

### 2. How the Design-Time Agent Builds Runtime Rules (`RuleForge`)

If you ask an LLM to emit raw C++ procedural generation scripts, it will generate subtle bugs, segfaults, and unstable loops. Recent research on LLM-driven procedural world generation (such as *CityGenAgent*, 2026) solves this by having the AI output **structured, editable intermediate programs** validated against hard spatial and semantic constraints rather than raw code or geometry.

Your design-time AI acts as a **compiler targeting a strict Causal Intermediate Representation (IR)**. It builds the rulebook across a 4-stage automated feedback loop:

1. **Ontology & Stock/Flow Synthesis:** Given your creative brief and a JSON Schema, the agent defines all continuous fields (e.g., `elevation`, `moisture`, `deer_density`), discrete entities (`WoodlandTown`, `HunterHut`, `Blacksmith`), and resource balances (inputs, outputs, radii).
2. **Escalation Ladder Authoring:** For every hard requirement (e.g., `Town requires Water`), the agent writes ranked fallback operators with energy costs—so the C++ solver knows whether to inject an aquifer, build a trade road, or activate a genre-specific anomaly when a ControlNet sketch creates a paradox.
3. **Static & Mathematical Verification (Non-AI Gatekeeper):** A deterministic validator compiles the IR into binary tables and rejects bad rulebooks before they ever hit the engine. It checks:

* **Conservation & Dead-Ends:** Does every consumed resource have at least one valid producer or escalation path?
* **Convergence Stability:** Because belief propagation on loopy 2D grids can oscillate instead of converging, the validator checks feedback loop gains and enforces damping bounds on cyclical dependencies (e.g., `Guards -> Iron -> Mine -> Food -> Guards`).

1. **Headless Monte Carlo Dry-Run:** The validator spins up the actual C++ `CausalEngine` in headless mode across 20 random seeds plus 5 adversarial ControlNet stress tests (like a desert city or island mine). If a rule causes starvation everywhere or fails to converge in 30 iterations, the validator sends the exact residual-energy log back to the AI agent to patch the rulebook automatically.

#### Example Causal IR Payload (Compiled by AI, Read by C++)

```json
{
  "entity_id": "hunter_hut",
  "lod_tier": 4,
  "parent_role": "woodland_settlement",
  "spatial_constraints": {
    "placement_band": "settlement_perimeter",
    "max_slope_deg": 18.0,
    "field_affinities": [
      { "field": "forest_density", "min": 0.45, "weight": 2.0 },
      { "field": "deer_density", "min": 0.25, "weight": 3.0 }
    ]
  },
  "economic_ledger": {
    "consumes": [
      { "item": "bow", "rate_per_day": 0.01, "utility_tension": 0.9 },
      { "item": "iron_arrowheads", "rate_per_day": 0.4, "utility_tension": 0.5 }
    ],
    "produces": [
      { "item": "venison", "rate_per_day": 4.0 },
      { "item": "raw_leather", "rate_per_day": 1.2 }
    ]
  },
  "escalation_fallbacks": [
    {
      "trigger": "deficit(iron_arrowheads) > 0.5",
      "energy_cost": 1.2,
      "action": "swap_variant",
      "target_tag": "flint_arrows_primitive"
    }
  ],
  "l4_interior_grammar": {
    "required_tags": ["weapon_rack:bow", "tanning_rack", "firewood_pile"],
    "wealth_scaled_tags": ["dried_meat_bundles", "woven_baskets"]
  }
}

```

Notice what happens here: **zero engine code changes** when you switch from a medieval forest to a Martian colony. You just swap the compiled binary IR file.

---

### 3. The C++ Runtime Spec: How Game-Time "Diffusion" Actually Executes

To get *Terrain Diffusion*'s best trick—constant-memory, $O(1)$ random-access streaming—while also supporting ControlNet pins and player edits, you structure the C++ harness around **three update cadences**.

#### Data Architecture (Data-Oriented Layout)

* **`InfiniteTileCache`:** Mirrors Goslin's `infinite-tensor` design in C++. Stores L0/L1 spatial fields as fixed-size overlapping tiles (e.g., 64×64 float16 grids per channel) in an LRU memory pool. Tiles only compute when queried, using deterministic window hashing so overlapping seams always match.
* **`CausalGraph` (Compressed Sparse Row):** Stores all L2/L3 macro nodes (settlements, mines, river junctions) and directed edges (rivers, trade roads) in contiguous flat arrays so a full regional relaxation pass stays inside CPU L2/L3 cache.
* **`DeltaRingStore`:** A spatial hash table keyed by `(FaceID, ChunkX, ChunkZ)`. Each entry stores either a permanent ControlNet pin (`persistence = INF`) or a runtime player edit (`timestamp`, `reversion_pressure`, `significance_tier`, `mutation_payload`).

#### Cadence A: World Creation & Canvas Authoring (Interactive Seconds)

1. **L0 Synthesis:** Feed the user's rough ControlNet GeoTIFFs (elevation, temperature, moisture) plus their AI Direction slider (`snr` strength) into a pre-trained consistency-distilled ONNX model (such as an exported `terrain-diffusion-30m` graph). Because consistency models denoise in just 1–2 steps, coarse continent refinement updates in under a second.
2. **Continuous Warping:** Run 1D isotonic regression on user-painted river splines + a coarse 2D screened Poisson blend to carve honest valleys without breaking high-res rock detail.
3. **L2/L3 Graph Solve:** Seed candidate resource nodes from L0/L1 peaks, connect navigable waterways and least-cost roads, and run 15–30 damped iterations of bidirectional supply/demand message passing until residual violation energy settles. Save the tiny L2/L3 graph (~5–20 MB for an entire planet) to disk.

#### Cadence B: Player Movement & Chunk Streaming (Background Thread, < 15 ms)

When the player crosses a chunk boundary, the engine adapter requests chunks in a ring ahead of the player:

1. **Lazy Pull:** `FieldKernel` checks `InfiniteTileCache` for the overlapping L0/L1 tiles. On a cache miss, it runs the local upsampler + applies any cached Poisson height deltas ($\Delta H$).
2. **Delta Overlay:** `DeltaLedger` fetches all active pins and player mutations in that chunk. For any decaying player edit, it evaluates `elapsed_time * reversion_pressure` **right now** (lazy evaluation—zero background CPU cost while the player is away). If an edit expired, it fires its Resolution Hook (e.g., moves abandoned camp loot to the nearest trader node, deletes the edit).
3. **Deterministic L4 Realisation:** Using `Hash(WorldSeed, ChunkID, ParentLedgerState)`, a fast local constraint packer (bounded WFC + bounding-box placement using the engine's exported Asset Metadata manifest) resolves exact building layouts, interior props, and NPC spawn slots.
4. **Emit Manifest:** Returns a flat binary `ChunkManifest` containing height buffers, spline vertices, and an array of `{Transform, SemanticRoleTag, Seed, ActiveDeltaFlags}`.

#### Cadence C: Live Player Actions (Event-Driven, < 2 ms)

Players acting as "runtime ControlNet pins" does **not** mean re-running the neural network when someone steals a bow. You tier mutations by **causal blast radius**:

| Mutation Tier | Example | Immediate Action | Diffusion Trigger |
| --- | --- | --- | --- |
| **Micro (L4 Local)** | Stealing a hunter's bow, dropping a rock, breaking a door | Write 1 record to `DeltaLedger` with computed `ReversionPressure` | **None.** Evaluated lazily when the player returns or sleeps. |
| **Meso (L3 Settlement)** | Burning a town's granary, building a permanent camp, killing the blacksmith | Write delta + flag parent `SettlementNode` as **dirty** | Triggers a 1-hop local graph relaxation (< 2 ms) on the settlement ledger and connected trade edges. |
| **Macro (L0/L1 Terrain)** | Damming a major river, blowing a tunnel through a ridge | Write permanent geometry pin + flag affected watershed tiles as **dirty** | Enqueues an async local Poisson + hydrology inpaint over the downstream watershed cone (takes 50–200 ms on a worker thread, then hot-swaps affected chunks). |

---

### 4. The Engine-Agnostic Boundary (Anchor Contract)

Keeping Unreal, Godot, or Minecraft strictly as replaceable clients only requires five clean C-ABI functions (wrapped in FlatBuffers or Cap'n Proto for zero-copy deserialisation):

```cpp
// Core Headless Harness C-ABI Boundary
struct HarnessHandle;

// 1. Boot with compiled AI Rulebook (Causal IR) + Engine Asset Bounding Boxes
HarnessHandle* wh_init(const char* causal_ir_path, const char* asset_manifest_path, uint64_t world_seed);

// 2. Editor Canvas / ControlNet Pins (infinite persistence)
SolveTelemetry wh_apply_control_pin(HarnessHandle* h, const ControlPinBuffer* pin, float ai_guidance_weight);

// 3. Async Chunk Streamer (called as player moves)
ChunkManifest* wh_query_chunk(HarnessHandle* h, TopologyCoord coord, uint8_t lod_level, double world_time_sec);

// 4. Runtime Player Mutation Hook (called on loot, build, destroy, kill)
void wh_push_delta(HarnessHandle* h, const PlayerDeltaEvent* evt);

// 5. Coarse Economic Heartbeat (called every few in-game hours, NOT per frame)
void wh_tick_macro_sim(HarnessHandle* h, double delta_world_hours);

```

With this boundary locked in, you can build and stress-test the entire system without opening Unreal or Minecraft once.

---

### 5. Phased Implementation Plan (Core First, Engines Last)

Build in strict vertical slices where every phase produces a measurable, visual verification artefact:

* **Phase 1: The Headless Data Core & 2D Inspector (Weeks 1–3)**
* Implement `InfiniteTileCache` (tiled 2D grids with wrap-around topology), `CausalGraph`, and a lightweight standalone C++ viewer (e.g., SDL3 + Dear ImGui) that renders heatmaps, river splines, town graphs, and residual energy overlays.
* *Exit Gate:* You can click to paint an uphill river or desert city in the 2D viewer and watch the Poisson warp + escalation ladder resolve in under 50 ms without diverging.

* **Phase 2: `RuleForge` AI Compiler + Validator (Weeks 4–5)**
* Define the v1.0 JSON Schema for the Causal IR. Build the static verifier (conservation + convergence checks) and the headless Monte Carlo harness runner.
* Connect an LLM to compile plain-English world briefs into valid IR packages.
* *Exit Gate:* Feed two completely different prompts ("Feudal river valley" vs. "Arid caravan canyon") and verify both pass static checks and generate distinct, stable economies in the 2D viewer.

* **Phase 3: `DeltaLedger` & Homeostasis Engine (Week 6)**
* Implement `ReversionPressure`, significance ring buffers, lazy expiry hooks, and L4→L3 upward compression.
* *Exit Gate:* In the 2D inspector, click "Steal Bow", "Abandon Camp", and "Burn Crops", scrub the time slider forward by hours/weeks/seasons, and verify memory returns to baseline while trader inventories and town ledgers update realistically.

* **Phase 4: Optional ONNX L0 Terrain Integration (Week 7)**
* Export a lightweight consistency-distilled terrain model (e.g., `terrain-diffusion-30m`) to ONNX and wire it into `FieldKernel` as a swappable L0 provider behind the same interface as procedural noise.
* *Exit Gate:* Real-time tile streaming in the C++ viewer at < 100 ms amortized per tile on GPU, with seamless fallback to CPU noise when no GPU is present.

* **Phase 5: First Engine Adapter (Week 8+)**
* Lock the `wh_*` C-ABI and write a thin greybox adapter for Unreal PCG or Godot (or a Minecraft Fabric mod) consuming `ChunkManifest` and firing `wh_push_delta`.
