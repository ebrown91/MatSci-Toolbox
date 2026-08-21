"""
app.py — Phase Diagram Tool (DearPyGui frontend)

Standalone entry point: run this file directly.
    python tools/phase_diagram_tool/app.py

Loads a CALPHAD .tdb file via a file picker, lets you choose two
components from that database, and computes/plots the binary phase
diagram interactively.
"""

import dearpygui.dearpygui as dpg
from matsci_core.phase_diagrams import calphad
from matsci_core.mechanical_props import estimator

"""# --- hardcoded system (temporary) -------------------------------------------------
TDB_PATH = "Materials/Lib/site-packages/pycalphad/tests/databases/alzn_mey.tdb"
COMPONENTS = ("AL", "ZN")
TEMPERATURE_RANGE = (300, 1000)
COMPOSITION_RANGE = (0.0, 1.0)
"""
# --- mutable session state (populated once a system is loaded) -----------
DBF = None
ZPF_REGIONS = None
COMPONENTS = None
TEMPERATURE_RANGE = (300, 1000)
COMPOSITION_RANGE = (0.0, 1.0)


def get_element_list(dbf) -> list[str]:
    """
    Extract a clean list of real elements from a pycalphad Database,
    filtering out non-elemental entries (vacancies, electron pseudo-species).
 
    NOTE: pycalphad Database.elements is the attribute this assumes exists —
    worth confirming on your installed version if this comes back empty
    or errors, since database internals can shift between versions.
    """
    raw_elements = sorted(dbf.elements)
    excluded = {"VA", "/-", "ELECTRON_GAS"}
    return [el for el in raw_elements if el not in excluded]

# --- file dialog / system loading -----------------------------------------
 
def on_tdb_file_selected(sender, app_data, user_data):
    tdb_path = app_data["file_path_name"]
    dpg.set_value("tdb_path_display", f"Loaded: {tdb_path}")
 
    try:
        dbf = calphad.load_database(tdb_path)
    except Exception as e:
        dpg.set_value("load_status", f"Error loading database: {e}")
        return
 
    elements = get_element_list(dbf)
    if len(elements) < 2:
        dpg.set_value("load_status", "Database has fewer than 2 usable elements.")
        return
 
    dpg.configure_item("component_a_combo", items=elements)
    dpg.configure_item("component_b_combo", items=elements)
    dpg.set_value("component_a_combo", elements[0])
    dpg.set_value("component_b_combo", elements[1] if len(elements) > 1 else elements[0])
 
    # stash the loaded database on the "generate" button's user_data
    # so we don't need another global for it before commit
    dpg.set_item_user_data("generate_button", dbf)
 
    dpg.set_value("load_status", f"Loaded {len(elements)} elements. Choose components and generate.")
    dpg.configure_item("generate_button", enabled=True)
 
def on_autodetect_range(sender, app_data, user_data):
    dbf = dpg.get_item_user_data("generate_button")
    comp_a = dpg.get_value("component_a_combo")
    comp_b = dpg.get_value("component_b_combo")

    if dbf is None or comp_a == comp_b:
        dpg.set_value("load_status", "Load a TDB and pick two different components first.")
        return

    dpg.set_value("load_status", "Estimating temperature range (coarse scan)...")

    try:
        t_min, t_max = calphad.estimate_temperature_range(dbf, (comp_a, comp_b))
    except Exception as e:
        dpg.set_value("load_status", f"Auto-detect failed: {e}")
        return

    dpg.set_value("temp_min_input", int(t_min))
    dpg.set_value("temp_max_input", int(t_max))
    dpg.set_value("load_status", f"Estimated range: {t_min:.0f}-{t_max:.0f} K. Adjust if needed, then Generate.")

 
def open_tdb_file_dialog(sender, app_data, user_data):
    dpg.show_item("tdb_file_dialog")

def on_generate_diagram(sender, app_data, user_data):
    global DBF, ZPF_REGIONS, COMPONENTS, TEMPERATURE_RANGE
 
    dbf = dpg.get_item_user_data("generate_button")
    if dbf is None:
        dpg.set_value("load_status", "Load a TDB file first.")
        return
 
    comp_a = dpg.get_value("component_a_combo")
    comp_b = dpg.get_value("component_b_combo")
    if comp_a == comp_b:
        dpg.set_value("load_status", "Choose two different components.")
        return
 
    t_min = dpg.get_value("temp_min_input")
    t_max = dpg.get_value("temp_max_input")
    if t_min >= t_max:
        dpg.set_value("load_status", "Min temperature must be less than max.")
        return
 
    DBF = dbf
    COMPONENTS = (comp_a, comp_b)
    TEMPERATURE_RANGE = (t_min, t_max)
 
    dpg.set_value("load_status", f"Computing {comp_a}-{comp_b} phase diagram...")
 
    try:
        ZPF_REGIONS = calphad.compute_zpf_regions(
            DBF, COMPONENTS, phases=None, temperature_range=TEMPERATURE_RANGE,
        )
    except Exception as e:
        dpg.set_value("load_status", f"Error computing diagram: {e}")
        return
 
    boundary_curves = []
    for region in ZPF_REGIONS:
        for phase_data in region.data:
            boundary_curves.append({
                "phase": phase_data.phase,
                "x": phase_data.x.tolist(),
                "y": phase_data.y.tolist(),
            })
    boundary_curves = calphad.group_boundary_curves_by_phase(boundary_curves)
 
    rebuild_diagram(boundary_curves)
 
    dpg.set_value("load_status", f"{comp_a}-{comp_b} diagram ready ({len(boundary_curves)} boundary curves).")

 # --- diagram rendering (rebuildable) ---------------------------------------
 
def rebuild_diagram(boundary_curves):
    """Tear down and recreate the plot group with new data."""
    if dpg.does_item_exist("diagram_group"):
        dpg.delete_item("diagram_group")
 
    with dpg.group(tag="diagram_group", parent="diagram_container"):
        with dpg.plot(label="Phase Diagram", height=500, width=700) as plot_id:
            dpg.add_plot_legend()
 
            x_axis = dpg.add_plot_axis(dpg.mvXAxis, label=f"Composition (mole fraction {COMPONENTS[0]})")
            y_axis = dpg.add_plot_axis(dpg.mvYAxis, label="Temperature (K)")
 
            for segment in boundary_curves:
                dpg.add_line_series(
                    segment["x"],
                    segment["y"],
                    label=segment["phase"],
                    parent=y_axis,
                )
 
            dpg.add_line_series([], [], label="Tie-line", tag="tie_line_series", parent=y_axis)
 
            default_composition = (COMPOSITION_RANGE[0] + COMPOSITION_RANGE[1]) / 2
            default_temperature = (TEMPERATURE_RANGE[0] + TEMPERATURE_RANGE[1]) / 2
 
            dpg.add_drag_point(
                label="Point",
                default_value=[default_composition, default_temperature],
                tag="phase_point",
                color=[255, 255, 0, 255],
                callback=on_drag_point_moved,
                parent=plot_id,
            )
 
        dpg.add_text("Composition: -   |   Temperature: -", tag="position_readout")
        dpg.add_text("Phase region: (not yet computed)", tag="phase_region_readout")
 
    update_phase_region_for_point(default_composition, default_temperature)
 
 
# --- interaction -----------------------------------------------------------
 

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

# --- UI ----------------------------------------------------------------

def build_ui():
    with dpg.window(label="Binary Phase Diagram", tag="primary_window"):
        with dpg.group(horizontal=True):
            dpg.add_button(label="Load TDB File...",callback = open_tdb_file_dialog)
            dpg.add_text("No file loaded",tag = "tdb_path_display")

         
        with dpg.group(horizontal=True):
            dpg.add_text("Component A:")
            dpg.add_combo([], tag="component_a_combo", width=100)
            dpg.add_text("Component B:")
            dpg.add_combo([], tag="component_b_combo", width=100)

        with dpg.group(horizontal=True):
            dpg.add_text("Temp range (K):")
            dpg.add_input_int(tag = "temp_min_input", default_value=300,width=100,min_value = 0)

            dpg.add_text("to")
            dpg.add_input_int(tag="temp_max_input", default_value =1000, width = 100, min_value=0)
            dpg.add_button(label="Auto-detect Range", callback=on_autodetect_range) 
            

        dpg.add_button(label="Generate Diagram",tag="generate_button",callback=on_generate_diagram,enabled=False)
        dpg.add_text("Load a TDB file to begin.",tag="load_status")

        dpg.add_separator()
        dpg.add_group(tag= "diagram_container")#rebuild_diagram() populates this

        with dpg.file_dialog(
            directory_selector=False,
            show=False,
            callback=on_tdb_file_selected,
            tag="tdb_file_dialog",
            width=700,
            height=400,
        ):
            dpg.add_file_extension(".tdb", color=(0, 255, 0, 255))
            dpg.add_file_extension(".*")



def main():

    dpg.create_context()
    dpg.create_viewport(title="Phase Diagram Tool", width=850, height=800)

    build_ui()

    dpg.setup_dearpygui()
    dpg.show_viewport()
    dpg.set_primary_window("primary_window", True)
    dpg.start_dearpygui()
    dpg.destroy_context()


if __name__ == "__main__":
    main()