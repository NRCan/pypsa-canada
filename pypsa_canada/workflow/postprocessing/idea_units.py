"""Configured unit conversion for IDEA exports."""

import logging
from importlib.resources import files
from pathlib import Path
from typing import TextIO

import pandas as pd
import pint
import yaml


def load_idea_units(override_path: str | Path | None = None) -> dict[str, str]:
    """Load IDEA family units, then merge optional overrides."""
    return load_idea_overrides(override_path)[0]


def load_idea_overrides(
    override_path: str | Path | None = None,
) -> tuple[dict[str, str], set[str], bool, dict[str, str]]:
    """Load IDEA units, variable deletions, duplicate settings, and unit labels."""
    with (
        files("pypsa_canada.workflow.postprocessing")
        .joinpath("idea_units.yaml")
        .open(encoding="utf-8") as handle
    ):
        units, remove_duplicates = _read_units(handle)
    delete_variables = set()
    unit_labels = {}
    if override_path:
        with Path(override_path).open(encoding="utf-8") as handle:
            override = yaml.safe_load(handle)
        if not isinstance(override, dict):
            raise ValueError(
                "IDEA units YAML must map variable names to non-empty unit strings"
            )
        delete_variables = override.pop("delete_variables", [])
        if not isinstance(delete_variables, list) or any(
            not isinstance(variable, str) or not variable.strip()
            for variable in delete_variables
        ):
            raise ValueError(
                "IDEA units YAML 'delete_variables' must be a list of "
                "non-empty variable names"
            )
        remove_duplicates = _validate_remove_duplicates(
            override.pop("remove_duplicates", remove_duplicates)
        )
        unit_labels = _validate_units(
            override.pop("unit_labels", {}), "IDEA unit_labels YAML"
        )
        units.update(_validate_units(override))
    return units, set(delete_variables), remove_duplicates, unit_labels


def _read_units(handle: TextIO) -> tuple[dict[str, str], bool]:
    units = yaml.safe_load(handle)
    remove_duplicates = (
        units.pop("remove_duplicates", False) if isinstance(units, dict) else False
    )
    return _validate_units(units), _validate_remove_duplicates(remove_duplicates)


def _validate_remove_duplicates(value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError("IDEA units YAML 'remove_duplicates' must be a boolean")
    return value


def _validate_units(
    units: object, description: str = "IDEA units YAML"
) -> dict[str, str]:
    if not isinstance(units, dict) or any(
        not isinstance(variable, str)
        or not isinstance(unit, str)
        or not variable.strip()
        or not unit.strip()
        for variable, unit in units.items()
    ):
        raise ValueError(
            f"{description} must map variable names to non-empty unit strings"
        )
    return units


def convert_idea_units(
    df: pd.DataFrame,
    units: dict[str, str],
    unit_labels: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Convert values first, then apply custom labels to the resulting units."""
    labels = _validate_units(
        {} if unit_labels is None else unit_labels, "IDEA unit_labels YAML"
    )
    registry = pint.UnitRegistry()
    # Keep currency and CO2 separate from Pint's unrelated built-in dimensions.
    registry.define("CAD = [currency]")
    registry.define("tCO2 = [co2_mass]")
    registry.define("ktCO2 = 1000 * tCO2")
    registry.define("MtCO2 = 1000000 * tCO2")
    registry.define("million_CAD = 1000000 * CAD")
    registry.define("billion_CAD = 1000000000 * CAD")

    def parse(unit: str):
        return registry.parse_units(unit.replace("$", "CAD"))

    for variable, unit in units.items():
        try:
            parse(unit)
        except (pint.errors.PintError, ValueError) as error:
            raise ValueError(f"Invalid IDEA unit {unit!r} for {variable!r}") from error

    result = df.copy()
    result["Value"] = result["Value"].astype(float)

    def matching_unit(variable: str, mapping: dict[str, str]) -> str | None:
        parts = variable.split("|")
        for length in range(len(parts), 0, -1):
            target = mapping.get("|".join(parts[:length]))
            if target is not None:
                return target
        return None

    missing = {
        variable
        for variable in result["Variable"]
        if matching_unit(variable, units) is None
        and matching_unit(variable, labels) is None
    }
    if missing:
        logging.warning(
            "No configured IDEA unit for variables %s; preserving source units",
            sorted(missing),
        )
    for (variable, source), rows in result.groupby(
        ["Variable", "Unit"], dropna=False
    ).indices.items():
        target = matching_unit(variable, units)
        if target is None:
            continue
        if not isinstance(source, str) or not source.strip():
            raise ValueError(f"Missing source unit for IDEA variable {variable!r}")
        try:
            source_unit = parse(source)
            target_units = parse(target)
            annual_cost_families = {
                "Capital costs",
                "FO&M costs",
                "VO&M costs",
                "Fuel costs",
                "Carbon price",
                "Total Capital costs",
                "Total System Cost",
            }
            if (
                variable.split("|")[0] in annual_cost_families
                and source_unit.dimensionality == registry.CAD.dimensionality
                and target_units.dimensionality
                == (registry.CAD / registry.year).dimensionality
            ):
                logging.info(
                    "Treating annual IDEA cost %s in %s as %s/year",
                    variable,
                    source,
                    source,
                )
                source_unit = source_unit / registry.year
            values = registry.Quantity(
                result.iloc[rows]["Value"].to_numpy(), source_unit
            ).to(target_units)
        except (pint.errors.PintError, ValueError) as error:
            raise ValueError(
                f"Cannot convert IDEA variable {variable!r} from {source!r} to {target!r}"
            ) from error
        result.iloc[rows, result.columns.get_loc("Value")] = values.magnitude
        result.iloc[rows, result.columns.get_loc("Unit")] = target
    for variable, rows in result.groupby("Variable").indices.items():
        label = matching_unit(variable, labels)
        if label is not None:
            logging.info(
                "Applying IDEA unit label %s to %s after unit conversion",
                label,
                variable,
            )
            result.iloc[rows, result.columns.get_loc("Unit")] = label
    return result
