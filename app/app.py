
import sys
import re
import tempfile
from pathlib import Path

import streamlit as st
import pandas as pd

# PROJECT ROOT — must be configured before importing src
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Project module imports — now Python can find src
from src.normalization.name_matcher import match_test_name
from src.normalization.unit_normalizer import normalize_unit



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
    ["Dashboard", "Upload Reports", "Measurements", "Health Trends"]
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

            progress = st.progress(0)
            status = st.empty()

            for file_index, uploaded_file in enumerate(uploaded_files):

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

                except Exception as error:

                    st.error(
                        f"Could not process {uploaded_file.name}: {error}"
                    )

                finally:

                    temp_path.unlink(missing_ok=True)

                progress.progress(
                    (file_index + 1) / len(uploaded_files)
                )

            status.success("Processing finished!")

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

    if not df.empty:

        test_names = sorted(
            df["raw_test_name"].dropna().unique()
        )

        selected_test = st.selectbox(
            "Select a health measurement",
            ["All"] + test_names
        )

        filtered_df = df.copy()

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

    if not df.empty:

        trend_df = df.copy()

        # Extract report dates from filenames

        def extract_report_date(filename):

            match = re.search(
                r"\d{4}-\d{2}-\d{2}",
                str(filename)
            )

            if match:
                return pd.to_datetime(
                    match.group(),
                    errors="coerce"
                )

            return pd.NaT

        trend_df["report_date"] = trend_df["source_file"].apply(
            extract_report_date
        )

        # Normalize test names and measurement values

        canonical_tests = []
        canonical_values = []
        canonical_units = []

        for _, record in trend_df.iterrows():

            name_result = match_test_name(
                record["raw_test_name"]
            )

            canonical_test = name_result.get("canonical_test")

            canonical_tests.append(canonical_test)

            if canonical_test:

                unit_result = normalize_unit(
                    canonical_test,
                    record["raw_value"],
                    record["raw_unit"]
                )

                canonical_values.append(
                    unit_result.get("canonical_value")
                )

                canonical_units.append(
                    unit_result.get("canonical_unit")
                )

            else:

                canonical_values.append(None)
                canonical_units.append(None)

        trend_df["canonical_test"] = canonical_tests

        trend_df["canonical_value"] = pd.to_numeric(
            pd.Series(
                canonical_values,
                index=trend_df.index
            ),
            errors="coerce"
        )

        trend_df["canonical_unit"] = canonical_units

        # Keep records with valid dates and normalized values

        trend_df = trend_df.dropna(
            subset=[
                "report_date",
                "canonical_test",
                "canonical_value"
            ]
        )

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
