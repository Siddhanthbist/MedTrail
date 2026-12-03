
import sys
import re
import tempfile
from pathlib import Path

import streamlit as st
import pandas as pd

# PROJECT ROOT
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Project module imports
from src.normalization.name_matcher import match_test_name
from src.normalization.unit_normalizer import normalize_unit

from src.database.load_data import (
    save_report_data,
    load_dashboard_stats,
    load_all_measurements,
    load_patient_trends
)
from src.review.review import (
    get_review_queue,
    count_needing_review,
    approve_measurement,
    correct_measurement
)
from src.export.export import get_csv_bytes, get_excel_bytes



# PAGE CONFIGURATION

st.set_page_config(
    page_title="MedTrail | Health Timeline",
    page_icon="🩺",
    layout="wide"
)


# PROJECT PATHS

DATA_FILE = PROJECT_ROOT / "data" / "interim" / "all_synthetic_extracted.csv"


# CUSTOM STYLING

st.markdown("""
<style>
    .main {
        background-color: #f7f9fc;
    }

    h1 {
        color: #17324d;
    }

    .subtitle {
        color: #667788;
        font-size: 17px;
    }
</style>
""", unsafe_allow_html=True)


# SIDEBAR

st.sidebar.title("🩺 MedTrail")
st.sidebar.caption("Your Health, Through the Years")

page = st.sidebar.radio(
    "Navigation",
    ["Dashboard", "Upload Reports", "Measurements", "Health Trends","Review","Export Data"]
)

st.sidebar.divider()
st.sidebar.caption("MedTrail | Academic Project")


# LOAD SYNTHETIC DATA

@st.cache_data
def load_data():
    if DATA_FILE.exists():
        return pd.read_csv(DATA_FILE)

    return pd.DataFrame()


df = load_data()



# DASHBOARD

if page == "Dashboard":

    st.title("Your Health, Through the Years.")

    st.markdown(
        '<p class="subtitle">Explore your health measurements '
        'and track changes over time.</p>',
        unsafe_allow_html=True
    )

    # Load dashboard data from SQLite
    stats = load_dashboard_stats()
    dashboard_df = load_all_measurements()

    if not dashboard_df.empty:

        col1, col2, col3 = st.columns(3)

        col1.metric("Reports Processed", stats["reports"])
        col2.metric("Measurements", stats["measurements"])
        col3.metric("Unique Tests", stats["unique_tests"])

        st.divider()

        st.subheader("Recent Measurements")

        recent_df = dashboard_df.copy()

        if "report_date" in recent_df.columns:
            recent_df["report_date"] = pd.to_datetime(
                recent_df["report_date"], errors="coerce"
            )
            recent_df = recent_df.sort_values(
                "report_date", ascending=False
            )

        display_columns = [
            "source_file",
            "page_number",
            "raw_test_name",
            "raw_value",
            "raw_unit",
            "raw_reference_range",
            "raw_flag"
        ]

        st.dataframe(
            recent_df[display_columns].head(10),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No measurements have been uploaded yet.")


    st.title("Your Health, Through the Years.")

    st.markdown(
        '<p class="subtitle">Explore your health measurements '
        'and track changes over time.</p>',
        unsafe_allow_html=True
    )

    if not df.empty:

        col1, col2, col3 = st.columns(3)

        col1.metric("Reports Processed", df["source_file"].nunique())
        col2.metric("Measurements", len(df))
        col3.metric("Unique Tests", df["raw_test_name"].nunique())

        st.divider()

        st.subheader("Recent Measurements")

        st.dataframe(
            df[
                [
                    "source_file",
                    "page_number",
                    "raw_test_name",
                    "raw_value",
                    "raw_unit",
                    "raw_reference_range",
                    "raw_flag"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No synthetic measurement data found yet.")


# UPLOAD AND PROCESS HEALTH REPORTS

elif page == "Upload Reports":

    from src.extraction.table_extractor import extract_measurements

    st.title("Upload and Process Health Reports")

    st.write(
        "Upload a laboratory PDF to extract, normalize, "
        "and review its measurements."
    )

    uploaded_files = st.file_uploader(
        "Choose health report PDFs",
        type=["pdf"],
        accept_multiple_files=True
    )

    if uploaded_files:

        if st.button("Process Reports", type="primary"):

            all_results = []
            save_results = []

            progress = st.progress(0)
            status = st.empty()

            for file_index, uploaded_file in enumerate(uploaded_files):
                file_results = []

                status.write(f"Processing {uploaded_file.name}...")

                # Save uploaded PDF temporarily

                with tempfile.NamedTemporaryFile(
                    suffix=".pdf",
                    delete=False
                ) as temp_file:

                    temp_file.write(uploaded_file.getvalue())
                    temp_path = Path(temp_file.name)

                try:

                    # Extract measurements

                    extracted_records = extract_measurements(temp_path)

                    for record in extracted_records:

                        record = record.copy()

                        # Match raw test name to canonical name

                        name_result = match_test_name(
                            record["raw_test_name"]
                        )

                        canonical_test = name_result.get("canonical_test")

                        # Normalize units only when test is recognized

                        if canonical_test:

                            unit_result = normalize_unit(
                                canonical_test,
                                record["raw_value"],
                                record["raw_unit"]
                            )

                            record["canonical_value"] = unit_result.get(
                                "canonical_value"
                            )

                            record["canonical_unit"] = unit_result.get(
                                "canonical_unit"
                            )

                            unit_needs_review = unit_result.get(
                                "needs_review", False
                            )

                        else:

                            record["canonical_value"] = None
                            record["canonical_unit"] = None
                            unit_needs_review = True

                        record["canonical_test"] = canonical_test

                        record["confidence"] = name_result.get(
                            "confidence", 0
                        )

                        record["needs_review"] = (
                            name_result.get("needs_review", True)
                            or unit_needs_review
                        )

                        record["match_type"] = name_result.get(
                            "match_type", "unknown"
                        )

                        record["source_file"] = uploaded_file.name

                        all_results.append(record)
                        file_results.append(record)

                    # Save this PDF and its measurements to SQLite
                    if file_results:
                        result = save_report_data(
                            file_results,
                            uploaded_file.name,
                            is_synthetic=True
                        )
                        save_results.append(result)

                        if result["status"] == "success":
                            st.success(
                                f"{uploaded_file.name}: "
                                f"{result['measurements_saved']} measurements saved to database."
                            )
                        elif result["status"] == "duplicate":
                            st.warning(
                                f"{uploaded_file.name} has already been uploaded. "
                                "No duplicate records were saved."
                            )
                    else:
                        st.warning(
                            f"No measurements were found in {uploaded_file.name}."
                        )

                except Exception as error:

                    st.error(
                        f"Could not process or save {uploaded_file.name}: {error}"
                    )

                finally:

                    temp_path.unlink(missing_ok=True)

                progress.progress(
                    (file_index + 1) / len(uploaded_files)
                )

            status.success("Processing finished!")

            if save_results:
                successful = sum(
                    result["status"] == "success" for result in save_results
                )
                duplicates = sum(
                    result["status"] == "duplicate" for result in save_results
                )
                st.info(
                    f"Database summary: {successful} new report(s) saved, "
                    f"{duplicates} duplicate report(s) skipped."
                )

            if all_results:

                results_df = pd.DataFrame(all_results)

                st.session_state["processed_measurements"] = results_df

    # Display processed results

    if "processed_measurements" in st.session_state:

        results_df = st.session_state["processed_measurements"]

        st.divider()
        st.subheader("Extracted and Normalized Measurements")

        col1, col2, col3 = st.columns(3)

        col1.metric("Measurements", len(results_df))

        col2.metric(
            "Recognized Tests",
            results_df["canonical_test"].notna().sum()
        )

        col3.metric(
            "Needs Review",
            results_df["needs_review"].sum()
        )

        st.dataframe(
            results_df,
            width="stretch",
            hide_index=True
        )

        csv_data = results_df.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Processed Measurements",
            data=csv_data,
            file_name="medtrail_processed_measurements.csv",
            mime="text/csv"
        )



# MEASUREMENTS

elif page == "Measurements":

    st.title("Explore Measurements")

    # Load records from SQLite
    measurements_df = load_all_measurements()

    if not measurements_df.empty:

        test_names = sorted(
            measurements_df["raw_test_name"].dropna().unique()
        )

        selected_test = st.selectbox(
            "Select a health measurement",
            ["All"] + test_names
        )

        filtered_df = measurements_df.copy()

        if selected_test != "All":

            filtered_df = filtered_df[
                filtered_df["raw_test_name"] == selected_test
            ]

        st.dataframe(
            filtered_df,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            f"{len(filtered_df)} measurement records displayed."
        )

    else:

        st.warning("No measurements available.")




# HEALTH TRENDS

elif page == "Health Trends":

    st.title("Health Trends")

    # Load historical measurements from SQLite
    trend_df = load_patient_trends()

    if not trend_df.empty:

        # Keep records with valid normalized values and dates
        trend_df = trend_df.dropna(
            subset=[
                "report_date",
                "canonical_test",
                "canonical_value"
            ]
        ).copy()

        if not trend_df.empty:

            test_names = sorted(
                trend_df["canonical_test"].unique()
            )

            selected_test = st.selectbox(
                "Choose a test",
                test_names
            )

            selected_df = trend_df[
                trend_df["canonical_test"] == selected_test
            ].copy()

            selected_df = selected_df.sort_values(
                "report_date"
            )

            # Check whether units are consistent
            units = selected_df[
                "canonical_unit"
            ].dropna().unique()

            if len(units) == 1:

                st.subheader(
                    f"{selected_test} Over Time"
                )

                st.caption(
                    f"Standardized unit: {units[0]}"
                )

                chart_df = selected_df[
                    ["report_date", "canonical_value"]
                ].copy()

                # Historical trend chart
                st.line_chart(
                    chart_df,
                    x="report_date",
                    y="canonical_value",
                    x_label="Report Date",
                    y_label=f"Value ({units[0]})",
                    height=400
                )

                st.subheader("Measurement History")

                display_df = selected_df[
                    [
                        "report_date",
                        "source_file",
                        "raw_test_name",
                        "raw_value",
                        "raw_unit",
                        "canonical_value",
                        "canonical_unit"
                    ]
                ].sort_values(
                    "report_date"
                )

                st.dataframe(
                    display_df,
                    width="stretch",
                    hide_index=True
                )

                st.caption(
                    f"{len(selected_df)} historical measurement(s) displayed."
                )

            else:

                st.warning(
                    "Measurements have inconsistent or missing units. "
                    "A reliable trend chart cannot be displayed."
                )

        else:

            st.warning(
                "No measurements with valid report dates and "
                "normalized values were found."
            )

    else:

        st.warning("No measurements available.")


# REVIEW

elif page == "Review":

    st.title("Review Measurements")

    st.write(
        "Check measurements that need manual verification. "
        "Original PDF values will never be changed."
    )

    # Load measurements requiring review
    review_df = get_review_queue()
    pending_count = count_needing_review()

    st.metric("Measurements Pending Review", pending_count)

    if not review_df.empty:

        st.subheader("Measurements Requiring Attention")

        st.dataframe(
            review_df,
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        st.subheader("Review a Measurement")

        selected_id = st.selectbox(
            "Select Measurement ID",
            review_df["measurement_id"].tolist()
        )

        selected_row = review_df[
            review_df["measurement_id"] == selected_id
        ].iloc[0]

        st.write("Original PDF information")

        st.write(
            f"**Test:** {selected_row['raw_test_name']}"
        )
        st.write(
            f"**Original value:** "
            f"{selected_row['raw_value']} {selected_row['raw_unit']}"
        )

        st.divider()

        st.write("Choose an action")

        action = st.radio(
            "Review action",
            ["Approve as correct", "Correct measurement"],
            horizontal=True
        )

        if action == "Approve as correct":

            if st.button("Approve Measurement"):

                try:
                    approve_measurement(int(selected_id))

                    st.success("Measurement approved successfully.")

                    st.rerun()

                except Exception as error:

                    st.error(f"Could not approve measurement: {error}")

        else:

            with st.form("correct_measurement_form"):

                canonical_test = st.text_input(
                    "Standardized Test Name",
                    value=str(selected_row["canonical_test"] or "")
                )

                current_value = selected_row["canonical_value"]

                canonical_value = st.number_input(
                    "Standardized Value",
                    value=(
                        float(current_value)
                        if pd.notna(current_value)
                        else 0.0
                    )
                )

                canonical_unit = st.text_input(
                    "Standardized Unit",
                    value=str(selected_row["canonical_unit"] or "")
                )

                submitted = st.form_submit_button(
                    "Save Correction"
                )

                if submitted:

                    try:

                        correct_measurement(
                            measurement_id=int(selected_id),
                            canonical_test=canonical_test,
                            canonical_value=canonical_value,
                            canonical_unit=canonical_unit
                        )

                        st.success(
                            "Measurement corrected successfully."
                        )

                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Could not correct measurement: {error}"
                        )

    else:

        st.success(
            "All measurements have been reviewed. "
            "There are no pending items."
        )
# EXPORT DATA

elif page == "Export Data":

    st.title("Export Your Health Data")

    st.write(
        "Download your health measurements for personal records "
        "or further analysis."
    )

    export_df = load_all_measurements()

    st.metric(
        "Total Measurements Available",
        len(export_df)
    )

    st.divider()

    st.subheader("Download Data")

    col1, col2 = st.columns(2)

    with col1:

        st.write("**CSV Export**")
        st.caption("Download all measurements in CSV format.")

        csv_data = get_csv_bytes()

        st.download_button(
            label="Download CSV",
            data=csv_data,
            file_name="medtrail_measurements.csv",
            mime="text/csv",
            use_container_width=True
        )

    with col2:

        st.write("**Excel Export**")
        st.caption(
            "Download Measurements, Summary, and Needs Review sheets."
        )

        excel_data = get_excel_bytes()

        st.download_button(
            label="Download Excel",
            data=excel_data,
            file_name="medtrail_health_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
        )