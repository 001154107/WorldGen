The fastest way to stall a project this ambitious is building the full production plumbing—Cube-Sphere seam rotations, FlatBuffers, ONNX Runtime, and 3D engine plugins—before proving that the core causal math actually feels alive. You already have the completed Deep Research specification and the phase-gated agent scaffolding; the smartest move now is to **aggressively strip scope for Prototype v0.1** so you are painting rivers and watching economies react within days, not months.

---

## 1. Choose Your First Prototype Vehicle

Before spinning up the full 5-phase C++20 build, decide between two concrete entry paths:

| Approach | Stack | Time to Clickable Demo | Best If... | Main Trade-off |
| --- | --- | --- | --- | --- |
| **Path A: Rapid "Proof-of-Feel" Spike** *(Recommended first)* | Python (NumPy/SciPy) or Browser HTML5 Canvas | **1–2 days** | You want to tune the energy weights, valley-carving radius, and economic decay curves visually before locking C++ structs | Throwaway code—you will re-implement the tuned maths in C++20 afterwards |
| **Path B: Thin-Slice C++20 Phase 1A** | C++20 + SDL3 + Dear ImGui (`core/` + `inspector/`)

 | **4–7 days** | You want zero throwaway code and are ready to let a coding agent execute directly off your Master Spec

 | Slower iteration when tweaking numerical damping or visual feel |

If you pick **Path A**, spend one weekend proving the math feels good in a quick 2D script, record the winning damping constants in `.agent/DECISIONS.md`, and *then* hand the locked spec to the C++20 coding agent. If you pick **Path B**, split Phase 1 into **Phase 1A (Flat/Torus Grid + Solvers + 2D Viewer)** and **Phase 1B (Cube-Sphere 6-Face Seams)**—a Torus has the lowest complexity with zero coordinate rotation, letting you test the actual diffusion mechanics immediately instead of debugging 90° seam transforms on day two.

---

## 2. What to Cut vs. Keep for Prototype v0.1

Your first functional prototype only needs to prove **one closed causal loop** in 2D. Everything else is distraction until that loop works.

**Keep in v0.1:**

* **One hardcoded genre rulebook:** Hand-verify the single *"Riverland Feudal Valley"* JSON (mountain mine, river, forest, deer, woodland town, hunter, blacksmith, trader raft, lake city) before automating LLM compilation.


* **Simple CPU height noise:** Use deterministic procedural terrain behind your `ITerrainProvider` interface so you have zero GPU/model setup friction.


* **The two signature ControlNet warps:** *Uphill River* (1D isotonic regression + coarse 2D Screened Poisson valley warp) and *Desert City* (Escalation Ladder injecting an aquifer and/or trade route) driven by the `0.0`–`1.0` AI Direction slider.


* **The 2D Inspector & Time Scrub:** Visual heatmaps, river/trade splines, and clickable persistence buttons (*Steal Bow*, *Abandon Camp*, *Burn Farm*) with a time slider.



**Explicitly cut from v0.1 (defer to later phases):**

* **3D game engines (Unreal, Godot, Minecraft)** and the C-ABI / FlatBuffers contract.


* **ONNX neural terrain diffusion** (Phase 4).


* **Live LLM calls (`RuleForge`)** (Phase 2)—prove the C++ solver consumes a static JSON rulebook cleanly first.


* **Cube-Sphere polar seams**—start on a flat or Torus grid behind your abstract `ITopology` interface, then drop Cube-Sphere in once the solvers converge cleanly.



---

## 3. Step-by-Step Path From Today to Playable 3D Greybox

1. **Audit & Split Your Deep Research Output (Day 1):**
* Export your completed Deep Research report into `docs/MASTER_SPEC.md` and extract Section 4's schemas into `schemas/`.


* Do a 20-minute human sanity check on Section 1 (locked libraries) and Section 3 (exact equations and convergence thresholds). Coding agents burn hours if a deep-research spec cites a mismatched CMake package name or an ambiguous matrix sign.




2. **Lock the Repo & Agent Guardrails (Day 1):**
* Initialise git, hash `docs/MASTER_SPEC.md` (`sha256sum`) into `.agent/STATE.json`, and create `.agent/DECISIONS.md` and `.agent/HANDOFF.md`.


* Place your phase-gated system prompt in `AGENTS.md` (or `CLAUDE.md`) and write a tiny external `scripts/verify_gate.py` script that runs your build, tests, and determinism hash check.




3. **Milestone 1 — Interactive 2D Causal Canvas (Days 2–5):**
* Build the headless `FieldKernel` + `CausalGraph` solvers and the SDL3 + Dear ImGui 2D Inspector (or your quick Path A spike).


* *Success check:* Open the window, crank the AI Direction slider to `1.0`, drag a river straight over a mountain ridge, and watch a natural valley gorge appear in under 50 ms. Drop a 40,000-person city in a desert and watch an oasis or caravan route emerge.




4. **Milestone 2 — Persistence Sandbox (Days 6–8):**
* Add `DeltaLedger` and the time-scrub panel to your 2D Inspector.


* *Success check:* Trigger *Steal Bow* and scrub forward 24 hours—verify the hunter replaces it, town wood/coin drops, and the delta shrinks to 0 bytes. Trigger *Abandon Camp* and watch loot migrate to the local trader's ledger. Flood 10,000 rocks in the wilderness and verify RAM stays flat.




5. **Milestone 3 — `RuleForge` Genre Hot-Swap (Days 9–11):**
* Build the static mathematical validator (conservation checks + loop-gain damping bounds) and wire up your offline LLM compiler.


* *Success check:* Compile a second genre (*Arid Caravan Canyon*), drop the new JSON into the 2D Inspector, and watch a completely different economy stabilise with zero C++ changes.




6. **Milestone 4 — First Playable 3D Greybox (Weeks 3–4):**
* Lock the 5-function C-ABI (`wh_init`, `wh_apply_control_pin`, `wh_query_chunk`, `wh_push_delta`, `wh_tick_macro_sim`).


* Pick **Godot 4 (GDExtension)** for the fastest solo iteration speed—or **Unreal 5 PCG** if AAA visuals are your end goal—and build a pure greybox using coloured boxes for cabins, hunters, and bows.


* *Success check:* Sketch a river and town on the canvas, walk into the 3D village, steal the bow box, walk away and fast-forward time, and return to see the replaced bow and updated town ledger.





Do you want to kick off with a **Path A interactive browser prototype** right now to test the Uphill River warp and Desert City escalation live, or jump straight into setting up the **Path B C++20 repo and `verify_gate.py**`?