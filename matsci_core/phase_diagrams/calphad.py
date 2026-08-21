"""
calphad.py

Thin wrapper layer around pycalphad for binary phase diagram calculations.
Keep this module GUI-free — it should be usable from a script, a notebook,
or any tool's frontend (DearPyGui, PySide6, etc.) identically.

Install dependency (not yet in requirements): pip install pycalphad
"""

from dataclasses import dataclass
from typing import Optional
from pycalphad import Database, binplot
import matplotlib.pyplot as plt


@dataclass
class PhaseRegion:
    """A single stable-phase region at a given composition/temperature point."""
    phases: list[str]
    phase_fractions: dict[str, float]


@dataclass
class TieLine:
    """Tie-line endpoints within a two-phase region."""
    composition_left: float
    composition_right: float
    temperature: float


def load_database(tdb_path: str):
    try:
     dbf = Database(tdb_path)
    except FileNotFoundError:
        raise SystemExit(f"Error: TDB file '{tdb_path}' not found.")
    return dbf

def compute_zpf_regions(
    database,
    components: tuple[str, str],
    phases: list[str],
    temperature_range: tuple[float, float],
    composition_range: tuple[float, float] = (0.0, 1.0),
    composition_step: float = 0.02,
    pressure: float = 101325,
):
    """
    Compute raw ZPF two-phase region data once. Reused by both
    calculate_binary_diagram (for plotting) and get_tie_line_from_regions
    (for tie-line lookups), so mapping only runs a single time.
    """
    from pycalphad import variables as v
    from pycalphad.mapping import BinaryStrategy

    element = components[0]
    T_min, T_max = temperature_range
    X_min, X_max = composition_range

    conds = {
        v.N: 1,
        v.P: pressure,
        v.T: (T_min, T_max, 10),
        v.X(element): (X_min, X_max, composition_step),
    }

    mapping_components = list(components)+ ["VA"]

    strategy = BinaryStrategy(database, mapping_components, phases=phases, conditions=conds)
    strategy.do_map()

    return strategy.get_tieline_data(v.X(element), v.T)


def calculate_binary_diagram(
    database,
    components: tuple[str, str],
    phases: list[str],
    temperature_range: tuple[float, float],
    composition_range: tuple[float, float] = (0.0, 1.0),
    composition_step: float = 0.02,
    pressure: float = 101325,
):
    """Flatten ZPF regions into plot-ready boundary curves."""
    zpf_regions = compute_zpf_regions(
        database, components, phases, temperature_range,
        composition_range, composition_step, pressure,
    )

    boundary_curves = []
    for region in zpf_regions:
        for phase_data in region.data:
            boundary_curves.append({
                "phase": phase_data.phase,
                "x": phase_data.x.tolist(),
                "y": phase_data.y.tolist(),
            })
    return boundary_curves
   


def _interpolate_x_at_temperature(x_arr, y_arr, temperature: float) -> Optional[float]:
    """Linearly interpolate a phase boundary's composition at a given temperature."""
    y_min, y_max = min(y_arr), max(y_arr)
    if temperature < y_min or temperature > y_max:
        return None

    for i in range(len(y_arr) - 1):
        y0, y1 = y_arr[i], y_arr[i + 1]
        if (y0 <= temperature <= y1) or (y1 <= temperature <= y0):
            if y1 == y0:
                return float(x_arr[i])
            t = (temperature - y0) / (y1 - y0)
            return float(x_arr[i] + t * (x_arr[i + 1] - x_arr[i]))
    return None


def get_tie_line_from_regions(
    zpf_regions,
    composition: float,
    temperature: float,
) -> Optional[TieLine]:
    """
    Find the tie-line at (composition, temperature) using already-computed
    full-diagram ZPF region data — no new mapping call.
    """
    for region in zpf_regions:
        if len(region.phases) != 2:
            continue

        phase_a_data, phase_b_data = region.data
        x_a = _interpolate_x_at_temperature(phase_a_data.x, phase_a_data.y, temperature)
        x_b = _interpolate_x_at_temperature(phase_b_data.x, phase_b_data.y, temperature)

        if x_a is None or x_b is None:
            continue

        low, high = min(x_a, x_b), max(x_a, x_b)
        if low <= composition <= high:
            return TieLine(composition_left=low, composition_right=high, temperature=temperature)

    return None


def get_phase_region_at_point(
    database,
    components: tuple[str, str],
    composition: float,
    temperature: float,
    phases: Optional[list[str]] = None,
) -> PhaseRegion:
    """
    Determine which phase(s) are stable at a given composition/temperature,
    and their fractions (via pycalphad's equilibrium solver).

    composition is mole fraction of components[0], matching the convention
    used in calculate_binary_diagram / get_tie_line.
    """
    from pycalphad import equilibrium, variables as v
    import numpy as np

    element = components[0]
    comps = list(components) + ["VA"]  # vacancies required by most CALPHAD models

    if phases is None:
        phases = list(database.phases.keys())

    eq = equilibrium(
        database,
        comps,
        phases,
        {v.N: 1, v.P: 101325, v.T: temperature, v.X(element): composition},
    )

    phase_names = np.asarray(eq.Phase.values).squeeze()
    fractions = np.asarray(eq.NP.values).squeeze()

    phase_fractions: dict[str, float] = {}
    for name, frac in zip(np.atleast_1d(phase_names), np.atleast_1d(fractions)):
        name = str(name).strip()
        if name == "" or np.isnan(frac):
            continue
        phase_fractions[name] = phase_fractions.get(name, 0.0) + float(frac)

    return PhaseRegion(
        phases=list(phase_fractions.keys()),
        phase_fractions=phase_fractions,
    )



def get_phase_region_from_regions(
    zpf_regions,
    composition: float,
    temperature: float,
) -> PhaseRegion:
    """
    Determine stable phase(s) and fractions at (composition, temperature)
    using already-computed ZPF region data — no fresh equilibrium() call.

    NOTE: this is an interpolation-based approximation, not an exact
    thermodynamic calculation. Validate against get_phase_region_at_point
    (the real equilibrium solve) at a few points before fully trusting it,
    especially near invariant reactions or region edges.
    """
    # 1. Check two-phase regions first (same logic as tie-line lookup)
    for region in zpf_regions:
        if len(region.phases) != 2:
            continue

        phase_a_data, phase_b_data = region.data
        x_a = _interpolate_x_at_temperature(phase_a_data.x, phase_a_data.y, temperature)
        x_b = _interpolate_x_at_temperature(phase_b_data.x, phase_b_data.y, temperature)

        if x_a is None or x_b is None:
            continue

        low, high = min(x_a, x_b), max(x_a, x_b)
        if low <= composition <= high:
            # lever rule
            phase_low_name = phase_a_data.phase if x_a == low else phase_b_data.phase
            phase_high_name = phase_b_data.phase if phase_low_name == phase_a_data.phase else phase_a_data.phase

            span = high - low
            if span == 0:
                fraction_high = 0.5
            else:
                fraction_high = (composition - low) / span
            fraction_low = 1.0 - fraction_high

            return PhaseRegion(
                phases=[phase_low_name, phase_high_name],
                phase_fractions={
                    phase_low_name: fraction_low,
                    phase_high_name: fraction_high,
                },
            )

    # 2. Not in any two-phase region — find the bracketing single-phase boundaries
    boundary_points = []  # (composition, phase_name)
    for region in zpf_regions:
        for phase_data in region.data:
            x = _interpolate_x_at_temperature(phase_data.x, phase_data.y, temperature)
            if x is not None:
                boundary_points.append((x, phase_data.phase))

    if not boundary_points:
        return PhaseRegion(phases=[], phase_fractions={})

    boundary_points.sort(key=lambda p: p[0])

    # find the nearest boundary point(s) surrounding `composition`
    lower = max((p for p in boundary_points if p[0] <= composition), default=None, key=lambda p: p[0])
    upper = min((p for p in boundary_points if p[0] >= composition), default=None, key=lambda p: p[0])

    candidate = None
    if lower and upper:
        candidate = lower if abs(lower[0] - composition) <= abs(upper[0] - composition) else upper
    elif lower:
        candidate = lower
    elif upper:
        candidate = upper

    if candidate is None:
        return PhaseRegion(phases=[], phase_fractions={})

    phase_name = candidate[1]
    return PhaseRegion(phases=[phase_name], phase_fractions={phase_name: 1.0})

def group_boundary_curves_by_phase(boundary_curves: list[dict]) -> list[dict]:
    """
    Merge multiple disconnected segments belonging to the same phase into
    a single series (with NaN gaps between disconnected pieces), so a
    plotting legend shows one entry per phase instead of one per segment.
    """
    grouped = {}
    for segment in boundary_curves:
        phase = segment["phase"]
        if phase not in grouped:
            grouped[phase] = {"phase": phase, "x": [], "y": []}
        else:
            # NaN separator so DearPyGui doesn't draw a connecting line
            # between unrelated segments of the same phase
            grouped[phase]["x"].append(float("nan"))
            grouped[phase]["y"].append(float("nan"))
        grouped[phase]["x"].extend(segment["x"])
        grouped[phase]["y"].extend(segment["y"])

    return list(grouped.values())

def compare_phase_region_methods(
    database,
    zpf_regions,
    components: tuple[str,str],
    composition: float,
    temperature: float,
) -> dict:
    """
    Compare the exact equilibrium-based phase region calculation against
    the interpolation-based one, and report percent error per phase.

    Returns a dict with both results and per-phase error, e.g.:
        {
            "exact": PhaseRegion(...),
            "interp": PhaseRegion(...),
            "phase_errors_pct": {"FCC_A1": 0.42, "HCP_A3": 3.1},
            "max_error_pct": 3.1,
        }
    """
    exact = get_phase_region_at_point(database, components, composition, temperature, phases=None)
    interp = get_phase_region_from_regions(zpf_regions, composition, temperature)

    phase_errors_pct = {}
    all_phases = set(exact.phase_fractions) | set(interp.phase_fractions)

    for phase in all_phases:
        exact_frac = exact.phase_fractions.get(phase, 0.0)
        interp_frac = interp.phase_fractions.get(phase, 0.0)

        if exact_frac == 0.0:
            # phase present in interp but not exact (or vice versa) —
            # report as 100% error if either side has a nonzero fraction
            error_pct = 100.0 if interp_frac > 0 else 0.0
        else:
            error_pct = abs(exact_frac - interp_frac) / exact_frac * 100.0

        phase_errors_pct[phase] = error_pct

    max_error_pct = max(phase_errors_pct.values()) if phase_errors_pct else 0.0

    return {
        "exact": exact,
        "interp": interp,
        "phase_errors_pct": phase_errors_pct,
        "max_error_pct": max_error_pct,
    }

def estimate_temperature_range(
    database,
    components: tuple[str, str],
    phases: list[str] = None,
    coarse_temperature_range: tuple[float, float] = (250, 3000),
    coarse_temperature_step: int = 25,
    composition_step: float = 0.1,
    margin_kelvin: float = 30,
) -> tuple[float, float]:
    """
    Estimate a sensible temperature range for a binary system by running a
    coarse, low-resolution mapping pass over a wide range, then tightening
    to just above/below where the diagram's boundary curves actually fall.

    NOT exact — the coarse resolution can miss narrow features, and the
    result is meant as a starting point (auto-filled into the temp range
    inputs), not a guaranteed-correct bound. The user can still adjust
    it manually before generating the real diagram.
    """
    from pycalphad import variables as v
    from pycalphad.mapping import BinaryStrategy

    element = components[0]
    T_min, T_max = coarse_temperature_range

    conds = {
        v.N: 1,
        v.P: 101325,
        v.T: (T_min, T_max, coarse_temperature_step),
        v.X(element): (0.0, 1.0, composition_step),
    }

    mapping_components = list(components)+ ["VA"]
    strategy = BinaryStrategy(database, mapping_components, phases=phases, conditions=conds)
    strategy.do_map()
    zpf_data = strategy.get_tieline_data(v.X(element), v.T)

    all_temps = []
    for region in zpf_data:
        for phase_data in region.data:
            all_temps.extend(phase_data.y.tolist())

    if not all_temps:
        # mapping found nothing at all in the coarse range — fall back
        # to the original wide range rather than returning garbage
        return coarse_temperature_range

    observed_min = min(all_temps)
    observed_max = max(all_temps)

    return (
        max(coarse_temperature_range[0], observed_min - margin_kelvin),
        min(coarse_temperature_range[1], observed_max + margin_kelvin),
    )

############################ TEST SECTION ######################
'''
from pycalphad import variables as v
from pycalphad.mapping import BinaryStrategy

tdb_path = "Materials/Lib/site-packages/pycalphad/tests/databases/alzn_mey.tdb"
dbf = load_database(tdb_path)

result = calculate_binary_diagram(
    dbf,
    ("AL", "ZN"),
    phases=None,
    temperature_range=(300, 1000),
)
print("Number of curve segments:", len(result))
print("First segment:", result[0])
'''

