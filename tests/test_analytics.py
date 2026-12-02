#Here we Tests for trends.py
import pandas as pd

from src.analytics.trends import (
    add_changes,
    get_test_history,
    latest_values,
    mark_out_of_range,
    summarize_trends,
)
from src.database.load_data import load_patient_trends, save_report_data


def sample_data():
    rows = [
        ("Hemoglobin", "g/dL", "2023-06-02", 12.8, 12.0, 15.5),
        ("Hemoglobin", "g/dL", "2021-03-15", 13.1, 12.0, 15.5),
        ("Hemoglobin", "g/dL", "2022-01-10", 13.1, 12.0, 15.5),
        ("Total Cholesterol", "mg/dL", "2021-03-15", 214.0, None, 200.0),
    ]
    data = pd.DataFrame(rows, columns=["canonical_test", "canonical_unit", "report_date",
                                       "canonical_value", "ref_low", "ref_high"])
    data["report_date"] = pd.to_datetime(data["report_date"])
    return data


def test_get_test_history_is_sorted_by_date():
    history = get_test_history(sample_data(), "Hemoglobin")
    assert list(history["canonical_value"]) == [13.1, 13.1, 12.8]
    assert history["report_date"].is_monotonic_increasing


def test_get_test_history_unknown_test_is_empty():
    assert get_test_history(sample_data(), "TSH").empty


def test_add_changes_values():
    data = add_changes(sample_data())
    hb = data[data["canonical_test"] == "Hemoglobin"]
    assert pd.isna(hb.iloc[0]["previous_value"])
    assert hb.iloc[1]["change"] == 0
    assert round(hb.iloc[2]["change"], 2) == -0.3
    assert hb.iloc[2]["percent_change"] == -2.29


def test_add_changes_direction():
    data = add_changes(sample_data())
    hb = data[data["canonical_test"] == "Hemoglobin"]
    assert pd.isna(hb.iloc[0]["direction"])
    assert list(hb["direction"])[1:] == ["Same", "Down"]


def test_add_changes_does_not_mix_tests():
    data = add_changes(sample_data())
    cholesterol = data[data["canonical_test"] == "Total Cholesterol"]
    assert pd.isna(cholesterol.iloc[0]["previous_value"])


def test_add_changes_does_not_mix_units():
    data = sample_data()
    data.loc[0, "canonical_unit"] = "g/L"
    data.loc[0, "canonical_value"] = 128.0
    changed = add_changes(data)
    row = changed[changed["canonical_unit"] == "g/L"].iloc[0]
    assert pd.isna(row["previous_value"])


def test_add_changes_previous_zero_has_no_percent():
    data = pd.DataFrame({
        "canonical_test": ["CRP", "CRP"], "canonical_unit": ["mg/L", "mg/L"],
        "report_date": pd.to_datetime(["2021-01-01", "2022-01-01"]),
        "canonical_value": [0.0, 2.0],
    })
    result = add_changes(data)
    assert result.iloc[1]["change"] == 2.0
    assert pd.isna(result.iloc[1]["percent_change"])
    assert result.iloc[1]["direction"] == "Up"


def test_latest_values_one_row_per_test():
    latest = latest_values(sample_data())
    assert len(latest) == 2
    hb = latest[latest["canonical_test"] == "Hemoglobin"].iloc[0]
    assert hb["canonical_value"] == 12.8
    assert hb["report_date"] == pd.Timestamp("2023-06-02")


def test_mark_out_of_range():
    data = mark_out_of_range(sample_data())
    cholesterol = data[data["canonical_test"] == "Total Cholesterol"].iloc[0]
    assert bool(cholesterol["out_of_range"]) is True
    assert not data[data["canonical_test"] == "Hemoglobin"]["out_of_range"].any()


def test_summarize_trends():
    summary = summarize_trends(sample_data())
    hb = summary[summary["canonical_test"] == "Hemoglobin"].iloc[0]
    assert hb["readings"] == 3
    assert hb["first_value"] == 13.1
    assert hb["latest_value"] == 12.8
    assert hb["lowest"] == 12.8
    assert hb["highest"] == 13.1
    assert hb["direction"] == "Down"
    assert hb["latest_date"] == pd.Timestamp("2023-06-02")


def test_summarize_empty_data():
    empty = sample_data().iloc[0:0]
    assert summarize_trends(empty).empty
    assert latest_values(empty).empty


def test_trends_work_with_data_from_the_database(tmp_path):
    db = tmp_path / "test.db"
    records = [{"raw_test_name": "Hemoglobin", "raw_value": 13.1, "raw_unit": "g/dL",
                "raw_reference_range": "12.0 - 15.5", "canonical_test": "Hemoglobin",
                "canonical_value": 13.1, "canonical_unit": "g/dL"}]
    save_report_data(records, "lab_a_2021-03-15.pdf", db_path=db)
    records[0]["raw_value"] = 12.8
    records[0]["canonical_value"] = 12.8
    save_report_data(records, "lab_b_2023-06-02.pdf", db_path=db)
    data = load_patient_trends(db_path=db)
    summary = summarize_trends(data)
    assert summary.iloc[0]["readings"] == 2
    assert summary.iloc[0]["direction"] == "Down"