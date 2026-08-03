# matsci-toolbox

General-purpose materials science tool box. Each tool is an independent,
standalone script; shared calculation logic lives in `matsci_core` so tools
(and future cross-tool consumers like the alloy builder) never duplicate it.

## Layout

- `matsci_core/` — shared, GUI-free calculation library (install with
  `pip install -e .` from this directory).
  - `phase_diagrams/` — CALPHAD-based binary phase diagram calculations
  - `crystal_structures/` — lattice generation (FCC/BCC/HCP, etc.)
  - `diffusion/` — Fick's law solvers
  - `defects/` — point defect equilibrium calculations (Schottky, Frenkel)
  - `mechanical_props/` — property estimation
  - `io.py` — shared export/import format for passing state between tools
- `tools/` — one folder per standalone GUI tool, each runnable on its own.
- `shell/` — lightweight launcher that lists tools and subprocess-launches
  whichever one you pick. No tool depends on the shell to run.

## Setup

```
pip install -e .
```

Then run any tool directly, e.g.:

```
python tools/phase_diagram_tool/app.py
```
