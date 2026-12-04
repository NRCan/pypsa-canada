from importlib.resources import files as package_files


def idea_unit_config_inputs(wildcards):
    paths = [str(package_files("pypsa_canada.workflow.postprocessing").joinpath("idea_units.yaml"))]
    override = (config.get("postprocess") or {}).get("idea_units_override")
    if override:
        paths.append(override)
    return paths


rule export_idea:
    input:
        summary_csv=f"{RUN_OUTPUT_DIR}/results_summary.csv",
        units_config=idea_unit_config_inputs
    output:
        idea_output=f"{RUN_OUTPUT_DIR}/idea_outputs.csv"
    log:
        f"{RUN_LOG_DIR}/export_idea_{TIMESTAMP}.log"
    script:
        "../scripts/export_idea.py"
