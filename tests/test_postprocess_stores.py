"""Annual Store supply and withdrawal extraction."""

import pandas as pd
import pypsa
import pytest
from postprocess_helpers import calc_annual, create_templates, format_network


@pytest.mark.parametrize("planning", [False, True])
@pytest.mark.parametrize("aggregate", [False, True])
def test_annual_store_supply_and_withdrawal(planning, aggregate):
    n = pypsa.Network()
    snapshots = pd.date_range("2030-01-01", periods=2, freq="h")
    if planning:
        snapshots = pd.MultiIndex.from_product(
            [[2030, 2040], snapshots], names=["period", "timestep"]
        )
    n.set_snapshots(snapshots)
    if planning:
        n.set_investment_periods([2030, 2040])
    n.snapshot_weightings.loc[:, "objective"] = [2, 3] * (2 if planning else 1)
    n.add("Bus", "bus", province="ON")
    n.add("Carrier", "battery")
    for name in ["store_a", "store_b"]:
        n.add("Store", name, bus="bus", carrier="battery", e_nom=100)
    n.stores["model"] = "battery"
    if planning:
        n.add(
            "Store",
            "future",
            bus="bus",
            carrier="battery",
            e_nom=100,
            build_year=2040,
        )
        n.stores.loc["future", "model"] = "battery"
    n.stores_t.p = pd.DataFrame(
        {name: [10.0, -5.0] * (2 if planning else 1) for name in n.stores.index},
        index=n.snapshots,
    )
    n, _ = format_network(n, "Provincial")

    result = calc_annual(
        n, 2030, aggregate, planning, create_templates(n), "Model", "Scenario"
    )
    result = result[result.Parameter.isin(["Store_Out", "Store_In"])]

    assert set(result["Unit"]) == {"MWh"}
    assert set(result["Region"]) == {"ON"}
    assert set(result["Variable"]) == (
        {"battery"} if aggregate else {"store_a", "store_b"}
    )
    assert result.groupby("Parameter")["Value"].sum().to_dict() == {
        "Store_In": 30.0,
        "Store_Out": 40.0,
    }
    assert len(result) == (2 if aggregate else 4)
