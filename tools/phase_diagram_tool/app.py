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
DBF =None  

def update_phase_region_for_point(composition, temperature):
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

def update_phase_region(sender, app_data, user_data):
    composition = dpg.get_value("composition_slider")
    temperature = dpg.get_value("temperature_slider")
    update_phase_region_for_point(composition, temperature)



def build_ui(boundary_curves):
    with dpg.window(label="Binary Phase Diagram", tag="primary_window"):
        dpg.add_text(f"{COMPONENTS[0]}-{COMPONENTS[1]} phase diagram (hardcoded system)")
        with dpg.plot(label="Phase Diagram", height=500, width=700):
            dpg.add_plot_legend()

            x_axis = dpg.add_plot_axis(dpg.mvXAxis, label=f"Composition (mole fraction {COMPONENTS[0]})")
            y_axis = dpg.add_plot_axis(dpg.mvYAxis, label="Temperature (K)")

            boundary_curves = calphad.group_boundary_curves_by_phase(boundary_curves)
            
            for segment in boundary_curves:
                dpg.add_line_series(
                    segment["x"],
                    segment["y"],
                    label=segment["phase"],
                    parent = y_axis,
                )  
                #empty placeholder series for tie-line: updated live via callback

            dpg.add_line_series(
                [],
                [],
                label="Tie-line",
                tag = "tie_line_series",
                parent=y_axis,
             )
        # Composition slider — will eventually drive a draggable cursor
        # on the plot and a phase-fraction readout via
        # matsci_core.phase_diagrams.calphad.get_phase_region_at_point
        dpg.add_slider_float(
            label=f"Composition (mole fraction {COMPONENTS[0]})",
            default_value=0.5,
            min_value=0.0,
            max_value=1.0,
            format = "%.3f",
            tag="composition_slider",
            callback=update_phase_region,
        )
        dpg.add_slider_float(
            label="Temperature (K)",
            default_value=(TEMPERATURE_RANGE[0] + TEMPERATURE_RANGE[1]) / 2,
            min_value=float(TEMPERATURE_RANGE[0]),
            max_value=float(TEMPERATURE_RANGE[1]),
            format = "%.0f",#whole number
            tag="temperature_slider",
            callback=update_phase_region,
        )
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
    dpg.start_dearpygui()
    dpg.destroy_context()


if __name__ == "__main__":
    main()
