# Phase Diagram Tool

Interactive binary phase diagram viewer built on pycalphad and DearPyGui.
Load any CALPHAD `.tdb` database, pick two components, and explore the
diagram with a draggable point that shows live phase fractions, tie-lines,
and rough mechanical property estimates.

## Running

From the project root (after `pip install -e .`):

```
python tools/phase_diagram_tool/app.py
```

## Usage

1. **Load TDB File...** — opens a file picker filtered to `.tdb` files.
   pycalphad ships several example databases under
   `<venv>/Lib/site-packages/pycalphad/tests/databases/` if you don't
   have your own.
2. **Component A / Component B** — populated automatically from whatever
   elements are actually defined in the loaded database.
3. **Temp range (K)** — the composition/temperature window to map. Use
   **Auto-detect Range** to run a coarse scan and estimate a sensible
   range automatically, then adjust by hand if needed.
4. **Generate Diagram** — computes the diagram and renders it.
5. **Drag the yellow point** anywhere on the plot to inspect that
   composition/temperature — the readout below updates live with:
   - Stable phase(s) and their fractions (lever rule in two-phase fields)
   - A tie-line drawn across any two-phase region
   - A rough mechanical property estimate (see caveats below)

## How it works

- Phase boundaries are computed once via pycalphad's `BinaryStrategy`
  mapping API (`matsci_core.phase_diagrams.calphad.compute_zpf_regions`),
  **not** re-run on every interaction.
- Phase-region and tie-line lookups during dragging use **linear
  interpolation** over that one-time-computed data, not a fresh
  `equilibrium()` solve each time — this keeps the UI responsive.
  This has been validated against the real solve
  (`calphad.compare_phase_region_methods`) with mean error ~0.01% and
  max ~0.06% across random points on the Al-Zn system — see
  `validate.py` to re-check this on a different system.

## Known limitations

- **Mechanical property estimates are Level 1 only**: phase-fraction-
  weighted averaging of a small, sparse reference table
  (`matsci_core/mechanical_props/estimator.py`), assuming **equilibrium**
  conditions (slow cooling / long soak). Real heat-treated microstructures
  (quenched, aged, etc.) can differ substantially — see project issues
  #26-28 for planned kinetics-aware modeling.
- **`BinaryStrategy` requires vacancies (`VA`) explicit in the components
  list** — this is handled internally now (see commit fixing missing
  solid phases), but worth knowing if you extend this module: any new
  `BinaryStrategy` call needs the same `+ ["VA"]` treatment or solid
  solution phases will silently go missing.
- **Invariant reactions (three-phase points) are not drawn** — this is a
  pycalphad mapping limitation as of this writing, not specific to this
  tool.
- **Interpolation accuracy depends on mapping resolution.** Systems with
  very narrow miscibility gaps or sharp features may need a finer
  `composition_step`/temperature step than the defaults to be captured
  correctly — run `validate.py` against a new system before trusting the
  interactive readout if the diagram looks visually incomplete near a
  narrow feature.
- **Only binary (two-component) systems are supported** — this tool uses
  `BinaryStrategy` specifically; a database with more elements just lets
  you pick any two of them.

## Files

- `app.py` — the DearPyGui frontend (this tool)
- `validate.py` — standalone diagnostic comparing interpolation-based
  lookups against pycalphad's exact equilibrium solver; run this after
  changing mapping resolution or loading a new system to sanity-check
  accuracy
