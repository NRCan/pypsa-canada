"""
Export postprocess results to IDEA format.

Snakemake script: reads planning and dispatch summary CSVs,
converts them to the IDEA standardized template format
(Model | Scenario | Region | Time | Variable | Unit | Value)
and saves individual + merged CSVs.
"""

import logging
import os
import shutil
import sys
from pathlib import Path

import pandas as pd
from _benchmarks import (
    finish_benchmark_tracker,
    result_benchmark_csv_path,
    start_benchmark_tracker,
)

from pypsa_canada.workflow.postprocessing.idea_units import (
    convert_idea_units,
    load_idea_overrides,
    load_idea_units,
)

# ── Snakemake wiring ──
snakemake = globals().get("snakemake")
LOG_PATH = (
    str(snakemake.log[0])
    if snakemake is not None and snakemake.log
    else "logs/export_idea.log"
)
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    handlers=[
        logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
    format="%(asctime)s %(levelname)s %(message)s",
)

config = snakemake.config if snakemake is not None else None
summary_csv = str(snakemake.input.summary_csv) if snakemake is not None else None
output_dir = str(snakemake.output.idea_output) if snakemake is not None else None

# ────────────────────────────────────────────
# IDEA Variable Mapping Dictionaries
# ────────────────────────────────────────────

# Maps (Parameter, Variable) combinations to IDEA-style variable names.
# These mirror the cad exporter conventions so the exported labels stay stable.

PARAM_MAPPING = {
    "Total_System_Cost": "Total System Cost",
    "Total_System_Capital_Cost": "Capital costs",
    "Total_Fixed_OM_Cost": "FO&M costs",
    "Total_Variable_Cost": "VO&M costs",
    "Total_Fuel_Cost": "Fuel costs",
    "Annual_Generation": "Dispatch",
    "Annual_Load": "Demand",
    "Emissions": "Emissions",
    "Removed_Emissions": "Emissions",
    "Capacity": "Total generation capacity",
    "Curtailed_Energy": "Curtailment",
    "New_Capacity": "New generation capacity",
    "New_Forced_Capacity": "New generation capacity",
    "Retired_Capacity": "Retired generation capacity",
    "Transmission_Capacity": "Total transmission capacity",
    "New_Transmission_Capacity": "New transmission capacity",
    "New_Forced_Transmission_Capacity": "New transmission capacity",
    "Peak_Load": "Capacity|Electricity|Peak Demand|Level",
    "Retired_Transmission_Capacity": "Retired transmission capacity",
    "Storage_Unit_Out": "Dispatch",
    "Store_Out": "Dispatch",
    # "Store_In": "Demand",
    "Line_Flow": "Transmission flow",
    # Planning Costs
    "Capital_Cost": "Capital costs",
    "Fixed_OM_Cost": "FO&M costs",
    "Other_Capacity_Costs": "Capital costs",
    "Capital_Cost_Transmission": "Capital costs",
    "Fixed_OM_Cost_Transmission": "FO&M costs",
    "Other_Capacity_Costs_Transmission": "Capital costs",
    # Dispatch Costs
    "Carbon_Cost": "Carbon price",
    "Fuel_Cost": "Fuel costs",
    "Variable_Cost": "VO&M costs",
}

VAR_MAPPING = {
    "default_biomass": "Biomass|w/o CCS",
    "default_biogas": "Biogas|w/o CCS",
    "coal_IGCC": "Coal|IGCC|w/o CCS",
    "coal_pulverized": "Coal|Pulverized|w/o CCS",
    "default_diesel": "Diesel|w/o CCS",
    "gas_CC": "Gas|CC|w/o CCS",
    "gas_CT": "Gas|CT|w/o CCS",
    "hydro_ror": "Hydro|Run",
    "import": "Import",
    "default_nuclear": "Nuclear|Conventional",
    "default_SMR": "Nuclear|SMR",
    "default_oil": "Oil|w/o CCS",
    "default_solar_PV": "Solar|PV|Open Land",
    "wind_2021": "Wind|Onshore|Old",
    "wind_new": "Wind|Onshore|New",
    "load_non_commitable": "Flexible Load|Non-Commitable",
    "load_commitable": "Flexible Load|Commitable",
    "hydro_storage": "Hydro|Monthly",
    "default_liion_battery": "Storage|Battery|Lithium",
    "load_shedding": "Load Shedding",
    "default_DAC": "Direct Air Capture",
    "heat_store": "Storage|Heat",
    "goods_store": "Storage|Goods",
    "gas_boiler": "Gas|Boiler",
}


PROVINCE_MAPPING = {
    "NL": "Newfoundland and Labrador",
    "PE": "Prince Edward Island",
    "NS": "Nova Scotia",
    "NB": "New Brunswick",
    "QC": "Quebec",
    "ON": "Ontario",
    "MB": "Manitoba",
    "SK": "Saskatchewan",
    "AB": "Alberta",
    "BC": "British Columbia",
    "YT": "Yukon",
    "NT": "Northwest Territories",
    "NU": "Nunavut",
}

# IDEA output column order
IDEA_COLUMNS = ["Model", "Scenario", "Region", "Time", "Variable", "Unit", "Value"]


# ────────────────────────────────────────────
# Conversion functions
# ────────────────────────────────────────────


def map_to_idea_variable(parameter, variable, region):
    """
    Convert (Parameter, Variable) pair to IDEA-style variable name.

    For generation/capacity parameters: "{IDEA_param}|Electricity|{IDEA_carrier}"
    For transmission parameters: "{IDEA_param}|{destination}"
    For load/misc parameters: "{IDEA_param}"
    """
    idea_param = PARAM_MAPPING.get(parameter, parameter)
    idea_variable = VAR_MAPPING.get(variable.lower(), variable)

    if parameter in {
        "Peak_Load",
        "Total_System_Cost",
        "Total_System_Capital_Cost",
        "Total_Fixed_OM_Cost",
        "Total_Variable_Cost",
        "Total_Fuel_Cost",
    }:
        return idea_param

    # Line flow uses the cad-style "to <destination>" naming.
    if parameter == "Line_Flow":
        if region:
            destination = region.split("->")[-1]
            return f"{idea_param}|to {destination}"
        return idea_param

    # All other mapped parameters are exported with an Electricity technology layer.
    if parameter in PARAM_MAPPING:
        if idea_variable and variable.lower() in ["heat_store", "gas_boiler"]:
            return f"{idea_param}|Heat|{idea_variable}"
        elif idea_variable and variable.lower() == "goods_store":
            return f"{idea_param}|Goods|{idea_variable}"
        elif idea_variable and idea_variable != "All":
            return f"{idea_param}|Electricity|{idea_variable}"
        return idea_param

    if idea_variable != variable:
        return idea_variable

    return idea_param


def convert_to_idea_format(df, units=None, unit_labels=None):
    """
    Convert an IAMC-format summary DataFrame to IDEA format.

    Input columns: Model, Scenario, Region, Parameter, Variable, Time, Value, Unit
    Output columns: Model, Scenario, Region, Time, Variable, Unit, Value
    """
    if df.empty:
        return pd.DataFrame(columns=IDEA_COLUMNS)

    result = df.copy()

    # Keep the metrics supported by the IDEA variable mapping.
    result = result[result["Parameter"].isin(PARAM_MAPPING)]

    if result.empty:
        return pd.DataFrame(columns=IDEA_COLUMNS)

    # Older summaries mislabeled peak power as energy.
    legacy_peak = result["Parameter"].eq("Peak_Load") & result["Unit"].eq("MWh")
    if legacy_peak.any():
        logging.warning("Correcting legacy Peak_Load units from MWh to MW")
        result.loc[legacy_peak, "Unit"] = "MW"

    # Map Parameter + Variable → IDEA Variable
    result["Variable"] = result.apply(
        lambda row: map_to_idea_variable(
            row["Parameter"], row["Variable"], row["Region"]
        ),
        axis=1,
    )

    # Assign the shipping province to the “Region” column for transmission flow
    mask = result["Variable"].str.contains("Transmission flow", na=False)
    result.loc[mask, "Region"] = result.loc[mask, "Region"].str.split("->").str[0]

    # Drop the Parameter column (now encoded in Variable)
    result = result.drop(columns=["Parameter"], errors="ignore")

    # Reorder to IDEA column order
    result = result[IDEA_COLUMNS]

    # Drop rows with zero or null values
    result = result[result["Value"].notna()]
    result = result[result["Value"] != 0]

    return convert_idea_units(
        result, load_idea_units() if units is None else units, unit_labels
    )


def export_idea_csv(df, output_dir, filename):
    """Save a DataFrame to CSV in the output directory."""
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, filename)
    df.to_csv(filepath, index=False)
    logging.info(f"Saved IDEA export: {filepath} ({len(df)} rows)")
    return df


def export_as_idea(output_folder):
    """Export results summary to IDEA format."""
    results = pd.DataFrame()

    if os.path.exists(summary_csv):
        results = pd.read_csv(summary_csv)
        logging.info(f"Loaded results summary: {len(results)} rows")
    else:
        logging.warning(f"Results summary not found: {summary_csv}")

    if results.empty:
        logging.warning("No results found for IDEA export")
        os.makedirs(output_folder, exist_ok=True)
        return pd.DataFrame(columns=IDEA_COLUMNS)

    os.makedirs(output_folder, exist_ok=True)

    # Convert to IDEA format
    units, delete_variables, remove_duplicates, unit_labels = load_idea_overrides(
        ((config or {}).get("postprocess") or {}).get("idea_units_override")
    )
    merged = convert_to_idea_format(results, units, unit_labels)
    if delete_variables:
        missing_variables = delete_variables.difference(merged["Variable"])
        if missing_variables:
            logging.warning(
                "Configured IDEA variables to delete were not present: %s",
                sorted(missing_variables),
            )
        rows_to_delete = merged["Variable"].isin(delete_variables)
        logging.info(
            "Deleting %s IDEA output rows for variables %s",
            rows_to_delete.sum(),
            sorted(delete_variables),
        )
        merged = merged.loc[~rows_to_delete].copy()

    # TODO change this eventually. For now, Idea profile model needs to match NRCan-PyPSA
    merged["Model"] = "NRCan-PyPsa"
    # TODO removing unnecessary average rows for now to match original export. Can re-add if needed.
    merged = merged[~merged["Variable"].str.contains("average", case=False)]
    # Apply province name mapping to Region column
    merged["Region"] = merged["Region"].map(lambda x: PROVINCE_MAPPING.get(x, x))

    if remove_duplicates:
        original_count = len(merged)
        merged = merged.drop_duplicates(keep="first")
        logging.info(
            "Removed %s identical IDEA output rows", original_count - len(merged)
        )

    logging.info(f"Total IDEA export rows: {len(merged)}")
    return merged


# ────────────────────────────────────────────
# Main execution
# ────────────────────────────────────────────


def main():
    if snakemake is None:
        raise RuntimeError("export_idea.py must be executed by Snakemake")

    benchmark_timer, benchmark_memory = start_benchmark_tracker()

    logging.info("===== IDEA FORMAT EXPORT =====")
    root_path = os.path.dirname(output_dir) or "."
    # output_folder = os.path.join(root_path, "idea_output")
    df = export_as_idea(root_path)

    if not df.empty:
        output_filepath = os.path.join(root_path, "idea_outputs.csv")
        df.to_csv(output_filepath, index=False)
        logging.info(f"Saved IDEA export: {output_filepath} ({len(df)} rows)")

    override = (config.get("postprocess") or {}).get("idea_units_override")
    if override:
        source = Path(override)
        destination = Path(root_path) / "data" / "units" / "idea_units_override.yaml"
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not (destination.exists() and source.samefile(destination)):
            shutil.copy2(source, destination)
        logging.info(f"Saved IDEA unit overrides: {destination}")

    logging.info("IDEA export complete")

    finish_benchmark_tracker(
        result_benchmark_csv_path(output_dir),
        "export_idea",
        benchmark_timer,
        benchmark_memory,
    )


if __name__ == "__main__":
    main()
elif snakemake is not None:
    main()
