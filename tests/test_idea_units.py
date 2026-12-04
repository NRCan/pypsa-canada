"""IDEA unit configuration and export tests."""

import builtins
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
import yaml
from click.testing import CliRunner

import pypsa_canada.cli.postprocess as postprocess_cli
from pypsa_canada.cli.export_idea import run_export_idea
from pypsa_canada.cli.postprocess import _run_snakemake_script
from pypsa_canada.workflow.postprocessing.idea_units import (
    convert_idea_units,
    load_idea_overrides,
    load_idea_units,
)


@pytest.fixture
def exporter(tmp_path, monkeypatch):
    """Import the workflow exporter without executing its Snakemake entrypoint."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delattr(builtins, "snakemake", raising=False)
    path = (
        Path(__file__).parents[1]
        / "pypsa_canada"
        / "workflow"
        / "scripts"
        / "export_idea.py"
    )
    spec = importlib.util.spec_from_file_location("idea_export_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def summary_frame():
    """Provide representative summary values, including filtered rows."""
    return pd.DataFrame(
        [
            ["Test", "Scenario", "ON", "Capacity", "wind_2021", 2030, 2000, "MW"],
            [
                "Test",
                "Scenario",
                "ON",
                "Annual_Generation",
                "wind_new",
                2030,
                3000000,
                "MWh",
            ],
            ["Test", "Scenario", "ON", "Emissions", "gas_CC", 2030, 4000000, "tCO2"],
            ["Test", "Scenario", "ON", "Capital_Cost", "wind_new", 2030, 5000000, "$"],
            ["Test", "Scenario", "ON->QC", "Line_Flow", "All", 2030, 6000, "MWh"],
            ["Test", "Scenario", "ON", "Capacity", "wind_new", 2030, 0, "MW"],
            ["Test", "Scenario", "ON", "Unsupported_Metric", "All", 2030, 7000, "MWh"],
        ],
        columns=[
            "Model",
            "Scenario",
            "Region",
            "Parameter",
            "Variable",
            "Time",
            "Value",
            "Unit",
        ],
    )


def test_default_units_preserve_export_and_cover_builtin_variables(exporter):
    """Preserve numeric values while applying default units, including annual costs."""
    units = load_idea_units()
    for parameter in exporter.PARAM_MAPPING:
        assert exporter.PARAM_MAPPING[parameter] in units
    result = exporter.convert_to_idea_format(summary_frame())
    assert list(result.columns) == exporter.IDEA_COLUMNS
    assert result["Value"].tolist() == [2000, 3000000, 4000000, 5000000, 6000]
    assert result["Unit"].tolist() == ["MW", "MWh", "tCO2", "$/yr", "MWh"]
    assert result.iloc[-1]["Variable"] == "Transmission flow|to QC"
    assert result.iloc[-1]["Region"] == "ON"


@pytest.mark.parametrize("source_unit", ["MW", "MWh"])
@pytest.mark.parametrize("variable", ["Load", "All", "Custom load"])
def test_peak_demand_exact_name_and_units(exporter, tmp_path, source_unit, variable):
    """Map peak load independently of load names, including legacy summaries."""
    source = summary_frame().iloc[[0]].copy()
    source["Parameter"] = "Peak_Load"
    source["Variable"] = variable
    source["Unit"] = source_unit
    result = exporter.convert_to_idea_format(source)
    assert result["Variable"].tolist() == ["Capacity|Electricity|Peak Demand|Level"]
    assert result["Unit"].tolist() == ["MW"]
    assert result["Value"].tolist() == [2000]
    override = tmp_path / "units.yaml"
    override.write_text(
        "Capacity|Electricity|Peak Demand|Level: GW\n", encoding="utf-8"
    )
    converted = exporter.convert_to_idea_format(source, load_idea_units(override))
    assert converted["Unit"].tolist() == ["GW"]
    assert converted["Value"].tolist() == pytest.approx([2])


def test_curtailment_mapping_and_unit_override(exporter, tmp_path):
    """Export nonzero curtailed energy and honor its family unit override."""
    source = summary_frame().iloc[[1]].copy()
    source["Parameter"] = "Curtailed_Energy"
    zero = source.copy()
    zero["Value"] = 0
    missing = source.copy()
    missing["Value"] = float("nan")
    source = pd.concat([source, zero, missing], ignore_index=True)
    result = exporter.convert_to_idea_format(source)
    assert result["Variable"].tolist() == ["Curtailment|Electricity|Wind|Onshore|New"]
    assert result["Unit"].tolist() == ["MWh"]
    assert result["Value"].tolist() == [3000000]
    override = tmp_path / "units.yaml"
    override.write_text("Curtailment: GWh\n", encoding="utf-8")
    converted = exporter.convert_to_idea_format(source, load_idea_units(override))
    assert converted["Unit"].tolist() == ["GWh"]
    assert converted["Value"].tolist() == pytest.approx([3000])


def test_store_supply_maps_to_idea_dispatch(exporter):
    source = summary_frame().iloc[[1]].copy()
    source["Parameter"] = "Store_Out"
    source["Variable"] = "default_liion_battery"
    source["Value"] = 1200

    result = exporter.convert_to_idea_format(source)

    assert result["Variable"].tolist() == [
        "Dispatch|Electricity|Storage|Battery|Lithium"
    ]
    assert result["Value"].tolist() == [1200]
    assert result["Unit"].tolist() == ["MWh"]


def test_store_withdrawal_is_excluded_from_idea(exporter):
    source = summary_frame().iloc[[1]].copy()
    source["Parameter"] = "Store_In"
    source["Variable"] = "default_liion_battery"
    assert exporter.convert_to_idea_format(source).empty


def test_override_merge_and_conversion(exporter, tmp_path):
    """Convert power, energy, emissions and currency without mutating input."""
    override = tmp_path / "units.yaml"
    override.write_text(
        yaml.safe_dump(
            {
                "Total generation capacity": "GW",
                "Dispatch|Electricity": "TWh",
                "Emissions": "MtCO2",
                "Capital costs": "million_CAD",
            }
        ),
        encoding="utf-8",
    )
    units = load_idea_units(override)
    source = summary_frame()
    original = source.copy(deep=True)
    result = exporter.convert_to_idea_format(source, units)
    assert result["Value"].tolist() == pytest.approx([2, 3, 4, 5, 6000])
    assert result["Unit"].tolist() == ["GW", "TWh", "MtCO2", "million_CAD", "MWh"]
    pd.testing.assert_frame_equal(source, original)


def test_delete_variables_removes_only_exact_idea_variable_names(
    exporter, tmp_path, caplog
):
    """Delete configured output names exactly, without matching their family."""
    override = tmp_path / "units.yaml"
    override.write_text(
        "delete_variables:\n  - Dispatch|Electricity|Wind|Onshore|New\n",
        encoding="utf-8",
    )
    exporter.config = {"postprocess": {"idea_units_override": str(override)}}
    summary_frame().to_csv(tmp_path / "results_summary.csv", index=False)
    exporter.summary_csv = str(tmp_path / "results_summary.csv")

    result = exporter.export_as_idea(tmp_path)

    assert "Dispatch|Electricity|Wind|Onshore|New" not in result["Variable"].tolist()
    assert (
        "Total generation capacity|Electricity|Wind|Onshore|Old"
        in result["Variable"].tolist()
    )
    assert "Deleting 1 IDEA output rows" in caplog.text


def test_delete_variables_must_be_a_list_of_names(tmp_path):
    """Reject malformed deletion configuration rather than silently ignoring it."""
    override = tmp_path / "units.yaml"
    override.write_text("delete_variables: Dispatch\n", encoding="utf-8")
    with pytest.raises(ValueError, match="delete_variables"):
        load_idea_overrides(override)


@pytest.mark.parametrize("enabled", [None, False, True])
def test_export_removes_only_identical_final_rows(tmp_path, monkeypatch, enabled):
    """Deduplicate after normalization without summing or dropping distinct rows."""
    monkeypatch.delattr(builtins, "snakemake", raising=False)
    original = summary_frame().iloc[[0]].copy()
    duplicate = original.copy()
    duplicate["Model"] = "Another model"
    duplicate["Region"] = "Ontario"
    distinct_rows = []
    for column, value in [
        ("Value", 3000),
        ("Region", "QC"),
        ("Time", 2040),
        ("Scenario", "Other scenario"),
        ("Variable", "wind_new"),
    ]:
        distinct = original.copy()
        distinct[column] = value
        distinct_rows.append(distinct)
    source = pd.concat([original, duplicate, *distinct_rows], ignore_index=True)
    source.to_csv(tmp_path / "results_summary.csv", index=False)
    override = tmp_path / "units.yaml"
    override.write_text(
        yaml.safe_dump({} if enabled is None else {"remove_duplicates": enabled}),
        encoding="utf-8",
    )
    config = tmp_path / "config.yaml"
    config.write_text(
        yaml.safe_dump({"postprocess": {"idea_units_override": str(override)}}),
        encoding="utf-8",
    )

    run_export_idea(tmp_path, config)
    result = pd.read_csv(tmp_path / "idea_outputs.csv")

    deduplicate = enabled is not False
    assert len(result) == (6 if deduplicate else 7)
    assert result.duplicated().sum() == (0 if deduplicate else 1)
    assert result["Value"].tolist() == (
        [2000, 3000, 2000, 2000, 2000, 2000]
        if deduplicate
        else [2000, 2000, 3000, 2000, 2000, 2000, 2000]
    )


@pytest.mark.parametrize("value", ['"true"', "1", "null", "[]"])
@pytest.mark.parametrize("packaged", [False, True])
def test_remove_duplicates_requires_boolean(tmp_path, monkeypatch, value, packaged):
    override = tmp_path / "units.yaml"
    override.write_text(f"remove_duplicates: {value}\n", encoding="utf-8")
    if packaged:
        override.rename(tmp_path / "idea_units.yaml")
        monkeypatch.setattr(
            "pypsa_canada.workflow.postprocessing.idea_units.files",
            lambda package: tmp_path,
        )
    with pytest.raises(ValueError, match="remove_duplicates.*boolean"):
        load_idea_overrides(None if packaged else override)


@pytest.mark.parametrize("enabled", [False, True])
def test_packaged_duplicate_setting_without_override(tmp_path, monkeypatch, enabled):
    (tmp_path / "idea_units.yaml").write_text(
        yaml.safe_dump({"Dispatch": "MWh", "remove_duplicates": enabled}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "pypsa_canada.workflow.postprocessing.idea_units.files",
        lambda package: tmp_path,
    )

    units, _, remove_duplicates, _ = load_idea_overrides()

    assert units == {"Dispatch": "MWh"}
    assert remove_duplicates is enabled


def test_mixed_source_units_and_duplicate_indices():
    """Handle each source unit independently, preserving negative emissions."""
    frame = pd.DataFrame(
        {
            "Variable": ["Dispatch", "Dispatch", "Emissions"],
            "Unit": ["MWh", "GWh", "tCO2"],
            "Value": [1000, 2, -3000000],
        },
        index=[0, 0, 0],
    )
    result = convert_idea_units(frame, {"Dispatch": "GWh", "Emissions": "MtCO2"})
    assert result["Value"].tolist() == pytest.approx([1, 2, -3])
    assert result["Unit"].tolist() == ["GWh", "GWh", "MtCO2"]


def test_unit_labels_follow_conversion_with_longest_prefix_and_boundaries():
    frame = pd.DataFrame(
        {
            "Variable": [
                "Dispatch|Electricity|Storage|Heat",
                "Dispatch|Electricity|Storage|Goods",
                "Dispatch|Electricity|Storage|Goods|Product",
                "Dispatch|Electricity|Storage|GoodsExtra",
                "Custom|Goods",
            ],
            "Unit": ["MWh", "MWh", "MWh", "MWh", "custom_goods"],
            "Value": [1000, 2000, 3000, 4000, 5000],
        },
        index=[0, 0, 0, 0, 0],
    )
    original = frame.copy(deep=True)
    labels = {
        "Dispatch|Electricity|Storage|Heat": "GWhHeat",
        "Dispatch|Electricity|Storage|Goods": "Goods",
        "Dispatch|Electricity|Storage|Goods|Product": "Product",
        "Custom|Goods": "Goods",
    }

    result = convert_idea_units(frame, {"Dispatch": "GWh"}, labels)

    assert result["Unit"].tolist() == ["GWhHeat", "Goods", "Product", "GWh", "Goods"]
    assert result["Value"].tolist() == [1, 2, 3, 4, 5000]
    pd.testing.assert_frame_equal(frame, original)


@pytest.mark.parametrize(
    "content", ["null", "[]", "Heat: null", "Heat: 12", "Heat: ''", "'': Goods"]
)
def test_invalid_unit_labels_fail(tmp_path, content):
    override = tmp_path / "units.yaml"
    value = f"{{{content}}}" if ":" in content else content
    override.write_text(f"unit_labels: {value}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unit_labels"):
        load_idea_overrides(override)


def test_export_cli_applies_unit_labels_after_scaling(tmp_path, monkeypatch):
    monkeypatch.delattr(builtins, "snakemake", raising=False)
    source = summary_frame().iloc[[0]].copy()
    source["Variable"] = "default_liion_battery"
    source.to_csv(tmp_path / "results_summary.csv", index=False)
    variable = "Total generation capacity|Electricity|Storage|Battery|Lithium"
    override = tmp_path / "units.yaml"
    override.write_text(
        yaml.safe_dump(
            {"Total generation capacity": "GW", "unit_labels": {variable: "GWBattery"}}
        ),
        encoding="utf-8",
    )
    config = tmp_path / "config.yaml"
    config.write_text(
        yaml.safe_dump({"postprocess": {"idea_units_override": str(override)}}),
        encoding="utf-8",
    )

    run_export_idea(tmp_path, config)

    output = pd.read_csv(tmp_path / "idea_outputs.csv")
    assert output["Variable"].tolist() == [variable]
    assert output["Value"].tolist() == [2]
    assert output["Unit"].tolist() == ["GWBattery"]
    snapshot = tmp_path / "data" / "units" / "idea_units_override.yaml"
    assert snapshot.read_bytes() == override.read_bytes()


def test_longest_prefix_wins_and_respects_boundaries(caplog):
    """Support family units and specific exceptions without partial matches."""
    frame = pd.DataFrame(
        {
            "Variable": [
                "Dispatch",
                "Dispatch|Heat|Custom",
                "Dispatch|Electricity|Custom",
                "Dispatch|Electricity|Wind|Onshore",
                "Dispatching|Electricity",
            ],
            "Unit": ["MWh"] * 5,
            "Value": [1000000] * 5,
        }
    )
    units = load_idea_units()
    units.update(
        {
            "Dispatch": "TWh",
            "Dispatch|Electricity": "GWh",
            "Dispatch|Electricity|Wind|Onshore": "MWh",
        }
    )
    result = convert_idea_units(frame, units)
    assert result.Value.tolist() == pytest.approx([1, 1, 1000, 1000000, 1000000])
    assert result.Unit.tolist() == ["TWh", "TWh", "GWh", "MWh", "MWh"]
    assert "Dispatching|Electricity" in caplog.text


@pytest.mark.parametrize("target", ["MW", "not_a_unit"])
@pytest.mark.parametrize("labels", [None, {"Dispatch": "GWhHeat"}])
def test_invalid_or_incompatible_units_fail(target, labels):
    """Do not relabel an incompatible value or silently accept a bad unit."""
    frame = pd.DataFrame({"Variable": ["Dispatch"], "Unit": ["MWh"], "Value": [1]})
    with pytest.raises(ValueError, match="Dispatch"):
        convert_idea_units(frame, {"Dispatch": target}, labels)


@pytest.mark.parametrize("content", ["", "[]", "Dispatch: null", "Dispatch: 12"])
def test_invalid_config_fails(tmp_path, content):
    """Reject malformed unit configuration rather than ignoring it."""
    override = tmp_path / "units.yaml"
    override.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="IDEA units YAML"):
        load_idea_units(override)


def test_unknown_variable_warns_and_preserves_source(caplog):
    """Custom variables retain their values unless explicitly configured."""
    frame = pd.DataFrame({"Variable": ["Custom"], "Unit": ["MW"], "Value": [2.5]})
    pd.testing.assert_frame_equal(convert_idea_units(frame, load_idea_units()), frame)
    assert "Custom" in caplog.text


@pytest.mark.parametrize(
    "override_name", ["units.yaml", "data\\units\\idea_units_override.yaml"]
)
def test_export_cli_writes_converted_csv(tmp_path, monkeypatch, override_name):
    """Exercise the real CLI script wiring with an existing summary CSV."""
    monkeypatch.delattr(builtins, "snakemake", raising=False)
    summary_frame().to_csv(tmp_path / "results_summary.csv", index=False)
    override = tmp_path / override_name
    override.parent.mkdir(parents=True, exist_ok=True)
    override.write_text("# Custom energy units\nDispatch: TWh\n", encoding="utf-8")
    config = tmp_path / "config.yaml"
    config.write_text(
        yaml.safe_dump({"postprocess": {"idea_units_override": str(override)}}),
        encoding="utf-8",
    )
    run_export_idea(tmp_path, config)
    assert not hasattr(builtins, "snakemake")
    result = pd.read_csv(tmp_path / "idea_outputs.csv")
    wind = result[result["Variable"] == "Dispatch|Electricity|Wind|Onshore|New"].iloc[0]
    assert wind["Value"] == pytest.approx(3)
    assert wind["Unit"] == "TWh"
    assert result["Model"].unique().tolist() == ["NRCan-PyPsa"]
    snapshot = tmp_path / "data" / "units" / "idea_units_override.yaml"
    assert snapshot.read_bytes() == override.read_bytes()
    assert not (tmp_path / "idea_units_override.yaml").exists()


@pytest.mark.parametrize(
    "config_content",
    [
        "{}",
        "postprocess:",
        "postprocess: {}",
        "postprocess:\n  idea_units_override:",
        'postprocess:\n  idea_units_override: ""',
    ],
)
def test_postprocess_without_override_uses_defaults(tmp_path, config_content):
    """Run summary and IDEA export with optional configuration left empty."""
    source = summary_frame()
    source[source.Parameter.eq("Capacity")].to_csv(
        tmp_path / "Provincial_summary_planning.csv", index=False
    )
    source[source.Parameter.eq("Annual_Generation")].to_csv(
        tmp_path / "Provincial_summary_dispatch.csv", index=False
    )
    # Existing summary files avoid any network solving/postprocessing work.
    planning_dir = tmp_path / "post_process_planning"
    dispatch_dir = tmp_path / "post_process_dispatch"
    planning_dir.mkdir()
    dispatch_dir.mkdir()
    (tmp_path / "Provincial_summary_planning.csv").rename(
        planning_dir / "Provincial_summary_planning.csv"
    )
    (tmp_path / "Provincial_summary_dispatch.csv").rename(
        dispatch_dir / "Provincial_summary_dispatch.csv"
    )
    config = tmp_path / "config.yaml"
    config.write_text(config_content, encoding="utf-8")
    result = CliRunner().invoke(
        postprocess_cli.generate_postprocess,
        ["--run-dir", str(tmp_path), "--config", str(config), "--skip-maps"],
    )
    assert result.exit_code == 0, result.output or repr(result.exception)
    output = pd.read_csv(tmp_path / "idea_outputs.csv")
    assert set(output.Unit) == {"MW", "MWh"}
    assert not (tmp_path / "data" / "units" / "idea_units_override.yaml").exists()
    run_export_idea(tmp_path, config)
    assert not (tmp_path / "data" / "units" / "idea_units_override.yaml").exists()


@pytest.mark.parametrize("force", [False, True])
def test_postprocess_uses_configured_scenario_with_cached_summaries(
    tmp_path, monkeypatch, force
):
    source = summary_frame()
    for stage, parameter in [
        ("planning", "Capacity"),
        ("dispatch", "Annual_Generation"),
    ]:
        directory = tmp_path / f"post_process_{stage}"
        directory.mkdir()
        source[source.Parameter.eq(parameter)].to_csv(
            directory / f"Provincial_summary_{stage}.csv", index=False
        )
    config = tmp_path / "config.yaml"
    scenario = "All Flex+High Carbon tax"
    config.write_text(yaml.safe_dump({"run": {"name": scenario}}), encoding="utf-8")
    executed_stages = []
    original_runner = postprocess_cli._run_snakemake_script

    def run_script(script, snakemake):
        if script.name in ("post_process_planning.py", "post_process_dispatch.py"):
            executed_stages.append(script.name)
        else:
            original_runner(script, snakemake)

    for stage in ("planning", "dispatch"):
        (tmp_path / f"{stage}_solved_network").mkdir()
    monkeypatch.setattr(postprocess_cli, "_run_snakemake_script", run_script)

    result = CliRunner().invoke(
        postprocess_cli.generate_postprocess,
        ["--run-dir", str(tmp_path), "--skip-maps"] + (["--force"] if force else []),
    )

    assert result.exit_code == 0, result.output or repr(result.exception)
    assert executed_stages == (
        ["post_process_planning.py", "post_process_dispatch.py"] if force else []
    )
    for filename in ["results_summary.csv", "idea_outputs.csv"]:
        output = pd.read_csv(tmp_path / filename)
        assert output["Scenario"].unique().tolist() == [scenario]
        assert set(output.loc[output["Value"].ne(0), "Value"]) == {2000, 3000000}


@pytest.mark.parametrize("parameter", ["Annual_Generation", "Store_Out", "Store_In"])
def test_summary_aggregation_preserves_units(tmp_path, parameter):
    """Sum duplicate values without concatenating units or mixing dimensions."""
    source = summary_frame()
    source.loc[source.Parameter.eq("Annual_Generation"), "Parameter"] = parameter
    planning = pd.concat([source.iloc[[0]], source.iloc[[0]]], ignore_index=True)
    dispatch = pd.concat([source.iloc[[1]], source.iloc[[1]]], ignore_index=True)
    other_unit = source.iloc[[1]].copy()
    other_unit["Unit"] = "GWh"
    other_unit["Value"] = 2
    dispatch = pd.concat([dispatch, other_unit], ignore_index=True)
    planning.to_csv(tmp_path / "Provincial_summary_planning.csv", index=False)
    dispatch.to_csv(tmp_path / "Provincial_summary_dispatch.csv", index=False)
    script = (
        Path(__file__).parents[1]
        / "pypsa_canada"
        / "workflow"
        / "scripts"
        / "create_summary.py"
    )
    snakemake = SimpleNamespace(
        input=SimpleNamespace(planning_dir=tmp_path, dispatch_dir=tmp_path),
        output=SimpleNamespace(summary_output=str(tmp_path / "results_summary.csv")),
        params=SimpleNamespace(result_type="Provincial"),
        config={},
        log=[str(tmp_path / "logs" / "summary.log")],
    )
    _run_snakemake_script(script, snakemake)
    result = pd.read_csv(tmp_path / "results_summary.csv")
    assert result["Model"].unique().tolist() == ["Test"]
    assert result.loc[result.Parameter == "Capacity", "Unit"].tolist() == ["MW"]
    assert result.loc[result.Parameter == "Capacity", "Value"].tolist() == [4000]
    generation = result[result.Parameter == parameter].set_index("Unit")
    assert generation.loc["MWh", "Value"] == 6000000
    assert generation.loc["GWh", "Value"] == 2


def test_annual_cost_labels_and_scaling():
    """Declare annual cost basis without changing dollars or allowing other metrics."""
    frame = pd.DataFrame(
        {
            "Variable": [
                "Capital costs|Electricity|Wind",
                "FO&M costs",
                "VO&M costs",
                "Fuel costs",
                "Carbon price",
                "Total Capital costs",
                "Total System Cost",
            ],
            "Unit": ["$"] * 7,
            "Value": [2000000.0] * 7,
        }
    )
    units = {variable.split("|")[0]: "$/yr" for variable in frame.Variable}
    result = convert_idea_units(frame, units)
    assert result.Unit.eq("$/yr").all()
    assert result.Value.tolist() == frame.Value.tolist()
    units["Total System Cost"] = "million_CAD/yr"
    scaled = convert_idea_units(frame, units)
    assert scaled.iloc[-1].Value == pytest.approx(2)
    invalid = pd.DataFrame({"Variable": ["Custom"], "Unit": ["$"], "Value": [1]})
    with pytest.raises(ValueError, match="Cannot convert"):
        convert_idea_units(invalid, {"Custom": "$/yr"})


def test_system_cost_four_categories_excludes_carbon_and_subtotals(exporter, tmp_path):
    """Include each selected cost once, even when overlapping totals exist."""
    spec = importlib.util.spec_from_file_location(
        "four_category_summary",
        Path(__file__).parents[1]
        / "pypsa_canada"
        / "workflow"
        / "scripts"
        / "create_summary.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def frame(parameters, year):
        return pd.DataFrame(
            [
                dict(
                    Model="Test",
                    Scenario="Scenario",
                    Region=region,
                    Time=year,
                    Parameter=parameter,
                    Variable="All",
                    Unit="$",
                    Value=value,
                )
                for parameter, region, value in parameters
            ]
        )

    planning = frame(
        [
            ("Capital_Cost", "ON", 100),
            ("Capital_Cost", "QC", 200),
            ("Capital_Cost_Transmission", "ON->QC", 30),
            ("Fixed_OM_Cost", "ON", 10),
            ("Fixed_OM_Cost_Transmission", "ON->QC", 5),
            ("Other_Capacity_Costs", "QC", 2),
            ("Other_Capacity_Costs_Transmission", "ON->QC", 3),
            ("Total_Capital_Cost", "Canada", 9999),
            ("Total_Capex", "Canada", 9999),
            ("Weighted_Total_Capex", "Canada", 9999),
            ("Fuel_Cost", "ON", 9999),
        ],
        "2035",
    )
    dispatch = frame(
        [
            ("Fuel_Cost", "ON", 40),
            ("Variable_Cost", "ON", 6),
            ("Carbon_Cost", "ON", 9999),
            ("Generator_Opex", "ON", 9999),
            ("Storage_Opex", "QC", 9999),
            ("Transmission_Cost", "ON->QC", 9999),
            ("Total_System_Cost", "Canada", 9999),
        ],
        2035,
    )
    result = module.total_system_cost(planning, dispatch)
    assert result.Region.tolist() == ["Canada"]
    assert result.Time.tolist() == [2035]
    assert result.Value.tolist() == [396]
    aggregates = module.total_system_cost(planning, dispatch, include_subtotals=True)
    categories = aggregates[aggregates.Parameter.ne("Total_System_Cost")]
    assert categories.set_index("Parameter").Value.to_dict() == {
        "Total_System_Capital_Cost": 335,
        "Total_Fixed_OM_Cost": 15,
        "Total_Variable_Cost": 6,
        "Total_Fuel_Cost": 40,
    }
    assert categories.Region.eq("Canada").all()
    assert categories.Value.sum() == result.Value.iloc[0]
    category_units = load_idea_units()
    category_units["Capital costs"] = "million_CAD"
    exported_categories = exporter.convert_to_idea_format(categories, category_units)
    assert set(exported_categories.Variable) == {
        "Capital costs",
        "FO&M costs",
        "VO&M costs",
        "Fuel costs",
    }
    capital = exported_categories[exported_categories.Variable.eq("Capital costs")]
    assert capital.Unit.tolist() == ["million_CAD"]
    assert capital.Value.tolist() == pytest.approx([0.000335])
    two_periods = pd.concat([dispatch, dispatch.assign(Time=2050)], ignore_index=True)
    partial = module.total_system_cost(planning, two_periods, include_subtotals=True)
    later = partial[partial.Time.eq(2050)].set_index("Parameter")
    assert later.loc["Total_System_Capital_Cost", "Value"] == 0
    assert later.loc["Total_Fixed_OM_Cost", "Value"] == 0
    assert later.loc["Total_System_Cost", "Value"] == 46
    units = load_idea_units()
    units["Total System Cost"] = "million_CAD"
    idea = exporter.convert_to_idea_format(result, units)
    assert idea.Variable.tolist() == ["Total System Cost"]
    assert idea.Unit.tolist() == ["million_CAD"]
    assert idea.Value.tolist() == pytest.approx([0.000396])
    operating_only = module.total_system_cost(planning.iloc[:0], dispatch)
    assert operating_only.Value.tolist() == [46]
    invalid = dispatch.copy()
    invalid.loc[invalid.Parameter.eq("Fuel_Cost"), "Unit"] = "MWh"
    with pytest.raises(ValueError, match="source cost values"):
        module.total_system_cost(planning, invalid)
