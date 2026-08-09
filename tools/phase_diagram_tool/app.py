"""
app.py — Phase Diagram Tool (DearPyGui frontend)

Standalone entry point: run this file directly.
    python tools/phase_diagram_tool/app.py

TEMPORARY: Al-Zn system is hardcoded below just to confirm real pycalphad
data renders correctly. Swap this for a proper system/TDB picker later
(see issue #6).
"""

import dearpygui.dearpygui as dpg
from matsci_core.phase_diagrams import calphad
from matsci_core.mechanical_props import estimator

# --- hardcoded system (temporary) -------------------------------------------------
TDB_PATH = "Materials/Lib/site-packages/pycalphad/tests/databases/alzn_mey.tdb"
COMPONENTS = ("AL", "ZN")
TEMPERATURE_RANGE = (300, 1000)
COMPOSITION_RANGE = (0.0, 1.0)


def load_diagram_data():
    dbf = calphad.load_database(TDB_PATH)
    zpf_regions = calphad.compute_zpf_regions(
        dbf, COMPONENTS, phases=None, temperature_range=TEMPERATURE_RANGE,
    )
    boundary_curves = []
    for region in zpf_regions:
        for phase_data in region.data:
            boundary_curves.append({
                "phase": phase_data.phase,
                "x": phase_data.x.tolist(),
                "y": phase_data.y.tolist(),
            })
    return dbf, zpf_regions, boundary_curves


# populated in main()
ZPF_REGIONS = None
DBF = None


def update_phase_region_for_point(composition, temperature):
    # keep the position readout in sync with units, regardless of phase result
    dpg.set_value(
        "position_readout",
        f"Composition: {composition:.3f} mol frac {COMPONENTS[0]}   |   Temperature: {temperature:.0f} K",
    )

    region = calphad.get_phase_region_from_regions(ZPF_REGIONS, composition, temperature)

    if region.phases:
        fraction_str = ", ".join(f"{p}: {region.phase_fractions[p]:.2f}" for p in region.phases)

        est = estimator.estimate_properties(region.phase_fractions)
        if est.missing_data_for:
            prop_str = f"(no property data for: {', '.join(est.missing_data_for)})"
        else:
            prop_str = (
                f"density={est.density_g_cm3:.2f} g/cm3, "
                f"hardness~{est.hardness_hv:.0f} HV, "
                f"E~{est.elastic_modulus_gpa:.0f} GPa "
                f"(equilibrium estimate)"
            )

        dpg.set_value("phase_region_readout", f"Phase region: {fraction_str}  |  {prop_str}")
    else:
        dpg.set_value("phase_region_readout", "Phase region: (none found)")

    if len(region.phases) == 2:
        tie_line = calphad.get_tie_line_from_regions(ZPF_REGIONS, composition, temperature)
        if tie_line is not None:
            dpg.set_value("tie_line_series", [
                [tie_line.composition_left, tie_line.composition_right],
                [tie_line.temperature, tie_line.temperature],
            ])
        else:
            dpg.set_value("tie_line_series", [[], []])
    else:
        dpg.set_value("tie_line_series", [[], []])


def on_drag_point_moved(sender, app_data, user_data):
    composition, temperature = dpg.get_value("phase_point")[:2]

    # clamp to the known axis bounds
    composition = max(COMPOSITION_RANGE[0], min(COMPOSITION_RANGE[1], composition))
    temperature = max(float(TEMPERATURE_RANGE[0]), min(float(TEMPERATURE_RANGE[1]), temperature))

    dpg.set_value("phase_point", [composition, temperature, 0, 0])

    update_phase_region_for_point(composition, temperature)


def build_ui(boundary_curves):
    with dpg.window(label="Binary Phase Diagram", tag="primary_window"):
        dpg.add_text(f"{COMPONENTS[0]}-{COMPONENTS[1]} phase diagram (hardcoded system)")
        dpg.add_text("Drag the yellow point to explore composition/temperature.")

        with dpg.plot(label="Phase Diagram", height=500, width=700) as plot_id:
            dpg.add_plot_legend()

            x_axis = dpg.add_plot_axis(dpg.mvXAxis, label=f"Composition (mole fraction {COMPONENTS[0]})")
            y_axis = dpg.add_plot_axis(dpg.mvYAxis, label="Temperature (K)")

            boundary_curves = calphad.group_boundary_curves_by_phase(boundary_curves)

            for segment in boundary_curves:
                dpg.add_line_series(
                    segment["x"],
                    segment["y"],
                    label=segment["phase"],
                    parent=y_axis,
                )

            dpg.add_line_series(
                [],
                [],
                label="Tie-line",
                tag="tie_line_series",
                parent=y_axis,
            )

            dpg.add_drag_point(
                label="Point",
                default_value=[0.5, (TEMPERATURE_RANGE[0] + TEMPERATURE_RANGE[1]) / 2],
                tag="phase_point",
                color=[255, 255, 0, 255],
                callback=on_drag_point_moved,
                parent=plot_id,
            )

        dpg.add_text("Composition: -   |   Temperature: -", tag="position_readout")
        dpg.add_text("Phase region: (not yet computed)", tag="phase_region_readout")


def main():
    global DBF, ZPF_REGIONS
    print("Computing phase diagram — this may take a moment...")
    DBF, ZPF_REGIONS, boundary_curves = load_diagram_data()
    print(f"Got {len(boundary_curves)} boundary segments.")

    dpg.create_context()
    dpg.create_viewport(title="Phase Diagram Tool", width=800, height=700)

    build_ui(boundary_curves)

    dpg.setup_dearpygui()
    dpg.show_viewport()
    dpg.set_primary_window("primary_window", True)

    # initialize the readouts to match the drag point's starting position
    default_composition = 0.5
    default_temperature = (TEMPERATURE_RANGE[0] + TEMPERATURE_RANGE[1]) / 2
    update_phase_region_for_point(default_composition, default_temperature)

    dpg.start_dearpygui()
    dpg.destroy_context()


if __name__ == "__main__":
    main()