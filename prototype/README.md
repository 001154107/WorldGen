# Causal WorldGen — Path A Prototype (v0.1)

Interactive "Proof-of-Feel" 2D sandbox for validating **Continuous Terrain Warping** (Tree-PAVA + Screened Poisson) and **Discrete Causal Solvers** (Damped Log-Domain LBP + Min-Cost Flow + Escalation Ladders) before the C++20 runtime build.

See [../docs/PROTOTYPE_SPEC.md](../docs/PROTOTYPE_SPEC.md) for the mathematical specification and parameter calibration log.

## Requirements
- Python 3.11+ with `numpy` and `scipy` (verified with `numpy 2.4.3`, `scipy 1.17.1`).
- No external web framework required (uses Python stdlib `http.server`).

## Quick Start
```powershell
# 1. Run smoke tests
python -m unittest discover -s prototype/tests -v

# 2. Start the interactive 2D Inspector server
python prototype/server.py --port 8765
```
Then open `http://localhost:8765` in your browser.
