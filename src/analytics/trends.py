# trends module:It calculates how lab values change over time for one patient
#Here all functions take DataFrame from load_patient_trends() and return a new DataFrame
#Here values of the same test are only compared when the canonical unit is also the same
from __future__ import annotations

import pandas as pd

#Here tests are grouped by name and unit, so different units are never mixed
GROUP_COLUMNS = ["canonical_test", "canonical_unit"]


def _direction(change):
    #Here we returnUp, Down or Same, empty when there is no earlier value
    if pd.isna(change):
        return None
    if change > 0:
        return "Up"
    if change < 0:
        return "Down"
    return "Same"


def get_test_history(data: pd.DataFrame, canonical_test: str) -> pd.DataFrame:
    #Here we get all results of one test, oldest report first
    rows = data[data["canonical_test"] == canonical_test]
    return rows.sort_values("report_date").reset_index(drop=True)


def add_changes(data: pd.DataFrame) -> pd.DataFrame:
    #Here we add the previous value,change,percent change and direction to every row
    data = data.sort_values(GROUP_COLUMNS + ["report_date"]).reset_index(drop=True)
    values = data.groupby(GROUP_COLUMNS, dropna=False)["canonical_value"]
    data["previous_value"] = values.shift(1)
    data["change"] = data["canonical_value"] - data["previous_value"]
    percent = data["change"] / data["previous_value"] * 100
    data["percent_change"] = percent.where(data["previous_value"] != 0).round(2)
    data["direction"] = data["change"].apply(_direction)
    return data


def latest_values(data: pd.DataFrame) -> pd.DataFrame:
    #Here we get newest result of every test
    data = data.dropna(subset=["canonical_test", "canonical_value"])
    data = data.sort_values("report_date")
    latest = data.groupby(GROUP_COLUMNS, dropna=False).tail(1)
    return latest.sort_values(GROUP_COLUMNS).reset_index(drop=True)


def mark_out_of_range(data: pd.DataFrame) -> pd.DataFrame:
    data = data.copy()
    value = data["canonical_value"]
    low = data["ref_low"]
    high = data["ref_high"]

    has_reference = low.notna() | high.notna()
    below_range = low.notna() & (value < low)
    above_range = high.notna() & (value > high)

    data["out_of_range"] = (below_range | above_range).where(has_reference, None)

    return data
def interpret_range_trend(previous_value, current_value,
                          previous_low, previous_high,
                          current_low, current_high):

    def get_position(value, low, high):
        if pd.isna(value) or (pd.isna(low) and pd.isna(high)):
            return None, None

        if pd.notna(low) and value < low:
            return "Below", low - value

        if pd.notna(high) and value > high:
            return "Above", value - high

        return "Within", 0.0

    previous_position, previous_distance = get_position(
        previous_value, previous_low, previous_high
    )

    current_position, current_distance = get_position(
        current_value, current_low, current_high
    )

    if previous_position is None or current_position is None:
        return "Neutral"

    if previous_position == "Within" and current_position == "Within":
        return "Neutral"

    if previous_position != "Within" and current_position == "Within":
        return "Improving"

    if previous_position == "Within" and current_position != "Within":
        return "Worsening"

    if previous_position != current_position:
        return "Neutral"

    if current_distance < previous_distance:
        return "Improving"

    if current_distance > previous_distance:
        return "Worsening"

    return "Neutral"

def summarize_trends(data: pd.DataFrame) -> pd.DataFrame:
    #Here we have one row per test
    columns = GROUP_COLUMNS + ["readings", "first_value", "latest_value", "lowest",
                               "highest", "first_date", "latest_date", "change",
                               "direction"]
    data = data.dropna(subset=["canonical_test", "canonical_value"])
    if data.empty:
        return pd.DataFrame(columns=columns)
    data = data.sort_values("report_date")
    summary = data.groupby(GROUP_COLUMNS, dropna=False).agg(
        readings=("canonical_value", "count"),
        first_value=("canonical_value", "first"),
        latest_value=("canonical_value", "last"),
        lowest=("canonical_value", "min"),
        highest=("canonical_value", "max"),
        first_date=("report_date", "first"),
        latest_date=("report_date", "last"),
    ).reset_index()
    summary["change"] = summary["latest_value"] - summary["first_value"]
    summary["direction"] = summary["change"].apply(_direction)
    return summary[columns]