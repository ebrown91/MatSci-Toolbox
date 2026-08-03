"""
estimators.py

Level 1 mechanical/physical property estimation: phase-fraction-weighted
averaging of known per-phase reference properties (rule of mixtures).

IMPORTANT CAVEAT: this assumes EQUILIBRIUM conditions (slow cooling / long
soak at temperature). Real heat-treated microstructures (quenched, aged,
etc.) can have substantially different properties at the same nominal
composition/temperature, since equilibrium phase fractions don't capture
cooling-rate-dependent effects like supersaturation, precipitate size, or
retained metastable phases. See project issue #26-28 for planned kinetics-
aware modeling (Level 3) that will eventually supersede this for anything
beyond a rough equilibrium estimate.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PhaseProperties:
    """Known reference properties for a single phase (approximate, literature values)."""
    density_g_cm3: Optional[float] = None
    hardness_hv: Optional[float] = None  # Vickers hardness, approximate
    elastic_modulus_gpa: Optional[float] = None


@dataclass
class EstimatedProperties:
    """Phase-fraction-weighted property estimate for a phase region."""
    density_g_cm3: Optional[float]
    hardness_hv: Optional[float]
    elastic_modulus_gpa: Optional[float]
    is_equilibrium_estimate: bool = True
    missing_data_for: list[str] = field(default_factory=list)


# Reference property lookup table — approximate literature values per phase.
# Sparse/incomplete by design; extend as you find reliable reference data.
# Keys should match CALPHAD phase names with '#2' etc. suffixes stripped.
PHASE_PROPERTY_TABLE: dict[str, PhaseProperties] = {
    "FCC_A1": PhaseProperties(density_g_cm3=2.70, hardness_hv=25, elastic_modulus_gpa=70),   # Al-rich FCC (approx pure Al)
    "HCP_A3": PhaseProperties(density_g_cm3=7.14, hardness_hv=35, elastic_modulus_gpa=108),  # Zn-rich HCP (approx pure Zn)
    "LIQUID": PhaseProperties(),  # no meaningful solid mechanical properties
}


def _strip_phase_suffix(phase_name: str) -> str:
    """Strip CALPHAD's '#2', '#3' miscibility-gap suffixes for lookup purposes."""
    return phase_name.split("#")[0]


def estimate_properties(
    phase_fractions: dict[str, float],
) -> EstimatedProperties:
    """
    Estimate bulk properties via phase-fraction-weighted averaging
    (rule of mixtures) over known reference properties per phase.

    Args:
        phase_fractions: e.g. {"FCC_A1": 0.7, "HCP_A3": 0.3}

    Returns:
        EstimatedProperties with weighted averages, or None for any
        property where reference data was missing for one or more
        present phases (rather than silently under-weighting).
    """
    property_names = ["density_g_cm3", "hardness_hv", "elastic_modulus_gpa"]
    totals = {name: 0.0 for name in property_names}
    missing_data_for = []

    for phase_name, fraction in phase_fractions.items():
        base_name = _strip_phase_suffix(phase_name)
        props = PHASE_PROPERTY_TABLE.get(base_name)

        if props is None:
            missing_data_for.append(phase_name)
            continue

        for prop_name in property_names:
            value = getattr(props, prop_name)
            if value is None:
                if phase_name not in missing_data_for:
                    missing_data_for.append(phase_name)
                continue
            totals[prop_name] += value * fraction

    # If any phase present is missing from the table entirely, the
    # weighted average is unreliable — return None for all properties
    # rather than silently reporting a partial/misleading number.
    if missing_data_for:
        return EstimatedProperties(
            density_g_cm3=None,
            hardness_hv=None,
            elastic_modulus_gpa=None,
            missing_data_for=missing_data_for,
        )

    return EstimatedProperties(
        density_g_cm3=totals["density_g_cm3"],
        hardness_hv=totals["hardness_hv"],
        elastic_modulus_gpa=totals["elastic_modulus_gpa"],
        missing_data_for=[],
    )