"""
validate.py — Phase Diagram Tool diagnostic

Standalone diagnostic: compares interpolation-based phase region/tie-line
lookups (calphad.get_phase_region_from_regions) against pycalphad's exact
equilibrium solver (calphad.get_phase_region_at_point) across random
composition/temperature points.

Run this any time you:
  - change the mapping resolution (composition_step / temperature step)
  - swap in a new TDB file or system
  - change the composition/temperature range

...to confirm the interpolation shortcuts still hold up before trusting
them in the interactive GUI.

Usage:
    python tools/phase_diagram_tool/validate.py
"""
import random

from matsci_core.phase_diagrams import calphad

# Keep these in sync with tools/phase_diagram_tool/app.py's hardcoded
# system until issue #6 (system/TDB picker) replaces both with real config.
TDB_PATH = "Materials/Lib/site-packages/pycalphad/tests/databases/alzn_mey.tdb"
COMPONENTS = ("AL", "ZN")
TEMPERATURE_RANGE = (300, 1000)

NUM_SAMPLE_POINTS = 30
COMPOSITION_SAMPLE_RANGE = (0.05, 0.95)
TEMPERATURE_SAMPLE_RANGE = (320, 900)
RANDOM_SEED = 42


def main():
    print("Loading database and computing ZPF regions...")
    dbf = calphad.load_database(TDB_PATH)
    zpf_regions = calphad.compute_zpf_regions(
        dbf,
        COMPONENTS,
        phases=None,
        temperature_range=TEMPERATURE_RANGE,
    )

    random.seed(RANDOM_SEED)

    print(f"\n{'comp':>6} {'temp':>6} {'max err %':>10}  phases")
    errors = []
    for _ in range(NUM_SAMPLE_POINTS):
        comp = random.uniform(*COMPOSITION_SAMPLE_RANGE)
        temp = random.uniform(*TEMPERATURE_SAMPLE_RANGE)

        result = calphad.compare_phase_region_methods(
            dbf, zpf_regions, COMPONENTS, comp, temp
        )
        errors.append(result["max_error_pct"])

        phases_str = f"exact={result['exact'].phases} interp={result['interp'].phases}"
        print(f"{comp:6.3f} {temp:6.1f} {result['max_error_pct']:10.2f}  {phases_str}")

    print(f"\nMean error: {sum(errors) / len(errors):.2f}%")
    print(f"Max error:  {max(errors):.2f}%")
    print(f"Points with >10% error: {sum(1 for e in errors if e > 10)}/{len(errors)}")


if __name__ == "__main__":
    main()