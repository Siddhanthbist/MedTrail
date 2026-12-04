
import sys
import tempfile
from pathlib import Path
import plotly.graph_objects as go
import streamlit as st
import pandas as pd
import fitz

# PROJECT ROOT

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# PROJECT IMPORTS

from components.sidebar import render_sidebar
from components.header import render_header
from components.metric_cards import render_metric_cards

from src.normalization.name_matcher import match_test_name
from src.normalization.unit_normalizer import normalize_unit

from src.extraction.table_extractor import extract_measurements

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
    page_title="MedTrail | Health Analytics",
    page_icon="🩺",
    layout="wide"
)


# LOAD THEME

THEME_FILE = PROJECT_ROOT / "app" / "styles" / "theme.css"

if THEME_FILE.exists():
    with open(THEME_FILE, encoding="utf-8") as file:
        st.markdown(
            f"<style>{file.read()}</style>",
            unsafe_allow_html=True
        )


# SIDEBAR

page = render_sidebar()


# DASHBOARD

if page == "Dashboard":

    render_header(
        "Your Health Overview",
        "Explore your health measurements and track changes over time."
    )

    stats = load_dashboard_stats()
    dashboard_df = load_all_measurements()
    pending_count = count_needing_review()

    render_metric_cards(
        reports=stats["reports"],
        measurements=stats["measurements"],
        unique_tests=stats["unique_tests"],
        pending=pending_count
    )

    st.divider()

    if not dashboard_df.empty:

        st.subheader("Recent Measurements")

        recent_df = dashboard_df.copy()

        if "report_date" in recent_df.columns:
            recent_df["report_date"] = pd.to_datetime(
                recent_df["report_date"],
                errors="coerce"
            )

            recent_df = recent_df.sort_values(
                "report_date",
                ascending=False
            )

        display_columns = [
            "report_date",
            "source_file",
            "page_number",
            "raw_test_name",
            "raw_value",
            "raw_unit",
            "raw_reference_range",
            "raw_flag"
        ]

        available_columns = [
            column for column in display_columns
            if column in recent_df.columns
        ]

        st.dataframe(
            recent_df[available_columns].head(10),
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            f"Showing the latest {min(10, len(recent_df))} "
            "measurement records."
        )

    else:

        st.info(
            "No measurements have been uploaded yet. "
            "Upload a health report to get started."
        )



# UPLOAD AND PROCESS HEALTH REPORTS

elif page == "Upload Reports":

    render_header(
        "Upload Health Reports",
        "Upload laboratory PDFs to extract, organize, and review your measurements."
    )

    # UPLOAD SECTION

    with st.container(border=True):

        st.markdown("### Select Your Health Reports")

        st.write(
            "Upload one or more laboratory reports in PDF format."
        )

        st.caption(
            "Supported format: PDF"
        )

        uploaded_files = st.file_uploader(
            "Choose PDF files",
            type=["pdf"],
            accept_multiple_files=True,
            key="health_report_uploader"
        )

        if uploaded_files:

            st.success(
                f"{len(uploaded_files)} report(s) selected."
            )

            st.markdown("#### Selected Files")

            for uploaded_file in uploaded_files:

                file_size = len(uploaded_file.getvalue()) / 1024

                col1, col2 = st.columns([3, 1])

                with col1:
                    st.write(f"📄 {uploaded_file.name}")

                with col2:
                    st.caption(f"{file_size:.1f} KB")

            st.divider()

            process_button = st.button(
                "Process Reports",
                type="primary",
                use_container_width=True
            )

        else:

            st.info(
                "Select PDF reports to begin the extraction process."
            )

            process_button = False

    # PROCESS REPORTS

    if process_button:

        all_results = []
        save_results = []

        st.markdown("### Processing Reports")

        progress = st.progress(0)
        status = st.empty()

        st.session_state.pop(
            "processed_measurements",
            None
        )

        for file_index, uploaded_file in enumerate(uploaded_files):

            file_results = []
            temp_path = None

            status.info(
                f"Processing {uploaded_file.name}..."
            )

            try:

                with tempfile.NamedTemporaryFile(
                    suffix=".pdf",
                    delete=False
                ) as temp_file:

                    temp_file.write(uploaded_file.getvalue())
                    temp_path = Path(temp_file.name)

                # Extract measurements

                # PDF DIAGNOSTICS

                pdf_document = fitz.open(temp_path)

                page_count = len(pdf_document)

                total_text = ""

                for page in pdf_document:
                    total_text += page.get_text()

                text_length = len(total_text.strip())

                st.write(f"PDF pages: {page_count}")
                st.write(f"Extractable text characters: {text_length}")

                if text_length < 30:
                    st.warning(
                        "This PDF appears to contain scanned pages or very little "
                        "extractable text. OCR may be required."
                    )

                else:
                    st.success(
                        "Text detected in PDF. Checking laboratory measurement format."
                    )

                pdf_document.close()

                # EXTRACT MEASUREMENTS

                extracted_records = extract_measurements(temp_path)

                st.write(
                    f"Measurements detected by extractor: {len(extracted_records)}"
                )

                for record in extracted_records:

                    record = record.copy()

                    # Match test name

                    name_result = match_test_name(
                        record["raw_test_name"]
                    )

                    canonical_test = name_result.get(
                        "canonical_test"
                    )

                    # Normalize units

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
                            "needs_review",
                            False
                        )

                    else:

                        record["canonical_value"] = None
                        record["canonical_unit"] = None

                        unit_needs_review = True

                    record["canonical_test"] = canonical_test

                    record["confidence"] = name_result.get(
                        "confidence",
                        0
                    )

                    record["needs_review"] = (
                        name_result.get("needs_review", True)
                        or unit_needs_review
                    )

                    record["match_type"] = name_result.get(
                        "match_type",
                        "unknown"
                    )

                    record["source_file"] = uploaded_file.name

                    all_results.append(record)
                    file_results.append(record)

                # Save measurements to SQLite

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
                            f"{result['measurements_saved']} "
                            "measurements saved."
                        )

                    elif result["status"] == "duplicate":

                        st.warning(
                            f"{uploaded_file.name} was already uploaded. "
                            "Duplicate records were skipped."
                        )

                else:

                    st.warning(
                        f"No measurements were found in "
                        f"{uploaded_file.name}."
                    )

            except Exception as error:

                st.error(
                    f"Could not process {uploaded_file.name}: {error}"
                )

            finally:

                if temp_path is not None:
                    temp_path.unlink(missing_ok=True)

            progress.progress(
                (file_index + 1) / len(uploaded_files)
            )

        status.success("Report processing completed.")

        # DATABASE SUMMARY

        if save_results:

            successful = sum(
                result["status"] == "success"
                for result in save_results
            )

            duplicates = sum(
                result["status"] == "duplicate"
                for result in save_results
            )

            st.info(
                f"{successful} new report(s) saved | "
                f"{duplicates} duplicate report(s) skipped."
            )

        # EXTRACTED RESULTS

        if all_results:

            results_df = pd.DataFrame(all_results)

            st.session_state["processed_measurements"] = results_df

    # DISPLAY PROCESSED RESULTS

    if "processed_measurements" in st.session_state:

        results_df = st.session_state["processed_measurements"]

        st.divider()

        st.subheader("Extraction Results")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Measurements Extracted",
            len(results_df)
        )

        col2.metric(
            "Recognized Tests",
            int(results_df["canonical_test"].notna().sum())
        )

        col3.metric(
            "Needs Review",
            int(results_df["needs_review"].sum())
        )

        st.markdown("### Extracted Measurements")

        st.dataframe(
            results_df,
            use_container_width=True,
            hide_index=True
        )

        csv_data = results_df.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download Processed Measurements",
            data=csv_data,
            file_name="medtrail_processed_measurements.csv",
            mime="text/csv",
            use_container_width=True
        )


# MEASUREMENTS

elif page == "Measurements":

    render_header(
        "Explore Measurements",
        "Search, filter, and review measurements extracted from your health reports."
    )

    measurements_df = load_all_measurements()

    if not measurements_df.empty:

        filtered_df = measurements_df.copy()

        # SEARCH AND FILTERS

        st.markdown("### Search and Filters")

        col1, col2 = st.columns([2, 1])

        with col1:

            search_text = st.text_input(
                "Search measurements",
                placeholder="Search test name or report filename..."
            )

        with col2:

            test_names = sorted(
                filtered_df["raw_test_name"].dropna().unique()
            )

            selected_test = st.selectbox(
                "Test Name",
                ["All"] + test_names
            )

        col3, col4 = st.columns(2)

        with col3:

            review_filter = st.selectbox(
                "Review Status",
                ["All", "Needs Review", "Reviewed"]
            )

        with col4:

            sort_order = st.selectbox(
                "Sort by Date",
                ["Newest First", "Oldest First"]
            )

        # APPLY SEARCH

        if search_text:

            search_mask = (
                filtered_df["raw_test_name"]
                .fillna("")
                .astype(str)
                .str.contains(search_text, case=False, na=False)
            )

            if "source_file" in filtered_df.columns:

                file_mask = (
                    filtered_df["source_file"]
                    .fillna("")
                    .astype(str)
                    .str.contains(search_text, case=False, na=False)
                )

                search_mask = search_mask | file_mask

            filtered_df = filtered_df[search_mask]

        # APPLY TEST FILTER

        if selected_test != "All":

            filtered_df = filtered_df[
                filtered_df["raw_test_name"] == selected_test
            ]

        # APPLY REVIEW FILTER

        if review_filter == "Needs Review":

            filtered_df = filtered_df[
                filtered_df["needs_review"] == 1
            ]

        elif review_filter == "Reviewed":

            filtered_df = filtered_df[
                filtered_df["needs_review"] == 0
            ]

        # DATE FILTER

        if "report_date" in filtered_df.columns:

            filtered_df["report_date"] = pd.to_datetime(
                filtered_df["report_date"],
                errors="coerce"
            )

            valid_dates = filtered_df["report_date"].dropna()

            if not valid_dates.empty:

                min_date = valid_dates.min().date()
                max_date = valid_dates.max().date()

                date_range = st.date_input(
                    "Report Date Range",
                    value=(min_date, max_date),
                    min_value=min_date,
                    max_value=max_date
                )

                if isinstance(date_range, tuple) and len(date_range) == 2:

                    start_date, end_date = date_range

                    filtered_df = filtered_df[
                        filtered_df["report_date"].dt.date.between(
                            start_date,
                            end_date
                        )
                    ]

            filtered_df = filtered_df.sort_values(
                "report_date",
                ascending=(sort_order == "Oldest First"),
                na_position="last"
            )

        st.divider()

        # SUMMARY CARDS

        total_records = len(filtered_df)

        pending_records = (
            int(filtered_df["needs_review"].fillna(0).astype(bool).sum())
            if "needs_review" in filtered_df.columns
            else 0
        )

        unique_tests = (
            filtered_df["raw_test_name"].nunique()
            if "raw_test_name" in filtered_df.columns
            else 0
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Measurements Found",
            total_records
        )

        col2.metric(
            "Unique Tests",
            unique_tests
        )

        col3.metric(
            "Needs Review",
            pending_records
        )

        st.divider()

        # MEASUREMENT TABLE

        st.markdown("### Measurement Records")

        display_columns = [
            "report_date",
            "source_file",
            "raw_test_name",
            "raw_value",
            "raw_unit",
            "canonical_test",
            "canonical_value",
            "canonical_unit",
            "needs_review"
        ]

        available_columns = [
            column for column in display_columns
            if column in filtered_df.columns
        ]

        display_df = filtered_df[available_columns].copy()

        if "report_date" in display_df.columns:
            display_df["report_date"] = (
                pd.to_datetime(
                    display_df["report_date"],
                    errors="coerce"
                ).dt.strftime("%Y-%m-%d")
            )

        display_df = display_df.rename(
            columns={
                "report_date": "Report Date",
                "source_file": "Source Report",
                "raw_test_name": "Original Test",
                "raw_value": "Original Value",
                "raw_unit": "Original Unit",
                "canonical_test": "Standardized Test",
                "canonical_value": "Standardized Value",
                "canonical_unit": "Standardized Unit",
                "needs_review": "Needs Review"
            }
        )

        if "Needs Review" in display_df.columns:

            display_df["Needs Review"] = (
                display_df["Needs Review"]
                .fillna(0)
                .astype(bool)
                .map({
                    True: "Needs Review",
                    False: "Reviewed"
                })
            )

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            f"Displaying {total_records} measurement record(s)."
        )

    else:

        st.info(
            "No measurements are available yet. "
            "Upload a health report to get started."
        )




# HEALTH TRENDS

elif page == "Health Trends":

    render_header(
        "Health Trends",
        "Explore your historical laboratory results and track changes over time."
    )

    trend_df = load_patient_trends()

    if not trend_df.empty:

        # PREPARE DATA

        trend_df = trend_df.copy()

        trend_df["report_date"] = pd.to_datetime(
            trend_df["report_date"],
            errors="coerce"
        )

        trend_df["canonical_value"] = pd.to_numeric(
            trend_df["canonical_value"],
            errors="coerce"
        )

        trend_df = trend_df.dropna(
            subset=[
                "report_date",
                "canonical_test",
                "canonical_value",
                "canonical_unit"
            ]
        )

        if not trend_df.empty:

            st.markdown("### Select Measurement")

            test_names = sorted(
                trend_df["canonical_test"].unique()
            )

            selected_test = st.selectbox(
                "Choose a health measurement",
                test_names
            )

            selected_df = trend_df[
                trend_df["canonical_test"] == selected_test
            ].copy()

            # UNIT FILTER

            units = sorted(
                selected_df["canonical_unit"].dropna().unique()
            )

            if len(units) > 1:

                selected_unit = st.selectbox(
                    "Select Standardized Unit",
                    units
                )

                selected_df = selected_df[
                    selected_df["canonical_unit"] == selected_unit
                ].copy()

            else:

                selected_unit = units[0]

            selected_df = selected_df.sort_values(
                "report_date"
            )

            # DATE FILTER

            st.markdown("### Date Range")

            min_date = selected_df["report_date"].min().date()
            max_date = selected_df["report_date"].max().date()

            date_range = st.date_input(
                "Select report date range",
                value=(min_date, max_date),
                min_value=min_date,
                max_value=max_date,
                key="trend_date_range"
            )

            if isinstance(date_range, tuple) and len(date_range) == 2:

                start_date, end_date = date_range

                selected_df = selected_df[
                    selected_df["report_date"].dt.date.between(
                        start_date,
                        end_date
                    )
                ]

            # CHECK FILTERED DATA

            if not selected_df.empty:

                selected_df = selected_df.sort_values(
                    "report_date"
                )

                latest_row = selected_df.iloc[-1]

                latest_value = float(
                    latest_row["canonical_value"]
                )

                # LATEST AND PREVIOUS VALUES

                st.divider()

                st.markdown("### Measurement Summary")

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Latest Value",
                    f"{latest_value:g} {selected_unit}"
                )

                if len(selected_df) >= 2:

                    previous_row = selected_df.iloc[-2]

                    previous_value = float(
                        previous_row["canonical_value"]
                    )

                    col2.metric(
                        "Previous Value",
                        f"{previous_value:g} {selected_unit}"
                    )

                    if previous_value != 0:

                        percentage_change = (
                            (latest_value - previous_value)
                            / abs(previous_value)
                        ) * 100

                        col3.metric(
                            "Change",
                            f"{percentage_change:+.2f}%"
                        )

                    else:

                        col3.metric(
                            "Change",
                            "N/A"
                        )

                else:

                    col2.metric(
                        "Previous Value",
                        "Not available"
                    )

                    col3.metric(
                        "Change",
                        "Not available"
                    )

                st.caption(
                    "Percentage change compares the latest and previous "
                    "available measurements. It does not indicate whether "
                    "a result is medically better or worse."
                )

                st.divider()

                # INTERACTIVE TREND CHART

                st.markdown(
                    f"### {selected_test} Over Time"
                )

                st.caption(
                    f"Standardized unit: {selected_unit}"
                )

                chart_df = selected_df.copy()

                chart_df["report_date_label"] = (
                    chart_df["report_date"].dt.strftime("%Y-%m-%d")
                )

                hover_columns = {
                    "source_file": True,
                    "raw_value": True,
                    "raw_unit": True
                }

                fig = go.Figure()

                fig.add_trace(
                    go.Scatter(
                        x=chart_df["report_date"],
                        y=chart_df["canonical_value"],
                        mode="lines+markers",
                        name=selected_test,
                        line=dict(
                            color="#168C8C",
                            width=3
                        ),
                        marker=dict(
                            size=10,
                            color="#168C8C"
                        ),
                        customdata=chart_df[
                            [
                                "report_date_label",
                                "source_file",
                                "raw_value",
                                "raw_unit"
                            ]
                        ].fillna("").values,
                        hovertemplate=(
                            "<b>%{customdata[0]}</b><br>"
                            "Standardized Value: %{y}<br>"
                            "Source: %{customdata[1]}<br>"
                            "Original Value: %{customdata[2]} "
                            "%{customdata[3]}"
                            "<extra></extra>"
                        )
                    )
                )

                # REFERENCE RANGE
                # Display only if the available limits are consistent.

                has_reference_columns = (
                    "ref_low" in chart_df.columns
                    and "ref_high" in chart_df.columns
                )

                reference_available = False

                if has_reference_columns:

                    chart_df["ref_low"] = pd.to_numeric(
                        chart_df["ref_low"],
                        errors="coerce"
                    )

                    chart_df["ref_high"] = pd.to_numeric(
                        chart_df["ref_high"],
                        errors="coerce"
                    )

                    reference_df = chart_df.dropna(
                        subset=["ref_low", "ref_high"]
                    )

                    if not reference_df.empty:

                        low_values = reference_df["ref_low"].unique()
                        high_values = reference_df["ref_high"].unique()

                        if (
                            len(low_values) == 1
                            and len(high_values) == 1
                        ):

                            ref_low = float(low_values[0])
                            ref_high = float(high_values[0])

                            if ref_low <= ref_high:

                                fig.add_hrect(
                                    y0=ref_low,
                                    y1=ref_high,
                                    fillcolor="green",
                                    opacity=0.08,
                                    line_width=0,
                                    annotation_text="Reference Range",
                                    annotation_position="top left"
                                )

                                fig.add_hline(
                                    y=ref_low,
                                    line_dash="dot",
                                    line_color="#168C8C",
                                    opacity=0.7
                                )

                                fig.add_hline(
                                    y=ref_high,
                                    line_dash="dot",
                                    line_color="#168C8C",
                                    opacity=0.7
                                )

                                reference_available = True

                fig.update_layout(
                    height=450,
                    template="plotly_white",
                    hovermode="x unified",
                    margin=dict(
                        l=20,
                        r=20,
                        t=35,
                        b=20
                    ),
                    xaxis_title="Report Date",
                    yaxis_title=f"Value ({selected_unit})",
                    legend=dict(
                        orientation="h",
                        yanchor="bottom",
                        y=1.02,
                        xanchor="left",
                        x=0
                    )
                )

                fig.update_xaxes(
                    showgrid=False
                )

                fig.update_yaxes(
                    gridcolor="#E5ECF1"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )
                st.caption(
                            "Each point represents a measurement from an uploaded report. "
                            "Lines connect available report dates to help visualize historical changes."
                        )

                if reference_available:

                    st.caption(
                        "The shaded area represents the reference range "
                        "where consistent reference limits were available."
                    )

                else:

                    st.caption(
                        "A consistent reference range was not available "
                        "for all selected records, so no reference band "
                        "is displayed."
                    )

                st.divider()

                # MEASUREMENT HISTORY

                st.markdown("### Measurement History")

                history_columns = [
                    "report_date",
                    "source_file",
                    "raw_test_name",
                    "raw_value",
                    "raw_unit",
                    "canonical_value",
                    "canonical_unit"
                ]

                available_columns = [
                    column for column in history_columns
                    if column in selected_df.columns
                ]

                history_df = selected_df[
                    available_columns
                ].copy()

                history_df["report_date"] = (
                    history_df["report_date"].dt.strftime("%Y-%m-%d")
                )

                history_df = history_df.rename(
                    columns={
                        "report_date": "Report Date",
                        "source_file": "Source Report",
                        "raw_test_name": "Original Test",
                        "raw_value": "Original Value",
                        "raw_unit": "Original Unit",
                        "canonical_value": "Standardized Value",
                        "canonical_unit": "Standardized Unit"
                    }
                )

                st.dataframe(
                    history_df,
                    use_container_width=True,
                    hide_index=True
                )

                st.caption(
                    f"{len(selected_df)} historical measurement(s) displayed."
                )

            else:

                st.info(
                    "No measurements were found in the selected date range."
                )

        else:

            st.info(
                "No measurements with valid dates and standardized values "
                "are available yet."
            )

    else:

        st.info(
            "No historical measurements are available. "
            "Upload laboratory reports to start tracking trends."
        )


# REVIEW

elif page == "Review":

    render_header(
        "Measurement Review",
        "Verify measurements that need manual attention."
    )

    st.caption(
        "Original PDF values are preserved and will never be overwritten."
    )

    review_df = get_review_queue()
    pending_count = count_needing_review()

    st.metric(
        "Measurements Pending Review",
        pending_count
    )

    if not review_df.empty:

        st.divider()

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

        # ORIGINAL PDF INFORMATION

        with st.container(border=True):

            st.markdown("### Original PDF Information")

            col1, col2 = st.columns(2)

            with col1:

                st.caption("Original Test")

                st.markdown(
                    f"**{selected_row['raw_test_name']}**"
                )

            with col2:

                st.caption("Original Value")

                st.markdown(
                    f"**{selected_row['raw_value']} "
                    f"{selected_row['raw_unit']}**"
                )

        st.markdown("### Review Action")

        action = st.radio(
            "Choose what you want to do",
            ["Approve as correct", "Correct measurement"],
            horizontal=True
        )

        # APPROVE MEASUREMENT

        if action == "Approve as correct":

            if st.button(
                "Approve Measurement",
                type="primary"
            ):

                try:

                    approve_measurement(int(selected_id))

                    st.success(
                        "Measurement approved successfully."
                    )

                    st.rerun()

                except Exception as error:

                    st.error(
                        f"Could not approve measurement: {error}"
                    )

        # CORRECT MEASUREMENT

        else:

            current_test = selected_row["canonical_test"]
            current_unit = selected_row["canonical_unit"]
            current_value = selected_row["canonical_value"]

            with st.form("correct_measurement_form"):

                canonical_test = st.text_input(
                    "Standardized Test Name",
                    value=(
                        "" if pd.isna(current_test)
                        else str(current_test)
                    )
                )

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
                    value=(
                        "" if pd.isna(current_unit)
                        else str(current_unit)
                    )
                )

                submitted = st.form_submit_button(
                    "Save Correction",
                    type="primary"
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

    render_header(
        "Export Your Health Data",
        "Download your measurements for personal records or further analysis."
    )

    export_df = load_all_measurements()

    st.metric(
        "Total Measurements Available",
        len(export_df)
    )

    st.divider()

    st.subheader("Download Your Data")

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("### CSV Export")

        st.write(
            "Download all measurement records in CSV format."
        )

        st.caption(
            "Suitable for Python, Excel, and other data analysis tools."
        )

        csv_data = get_csv_bytes()

        st.download_button(
            label="Download CSV",
            data=csv_data,
            file_name="medtrail_measurements.csv",
            mime="text/csv",
            use_container_width=True
        )

    with col2:

        st.markdown("### Excel Export")

        st.write(
            "Download a workbook containing three sheets."
        )

        st.caption(
            "Includes Measurements, Summary, and Needs Review."
        )

        excel_data = get_excel_bytes()

        st.download_button(
            label="Download Excel",
            data=excel_data,
            file_name="medtrail_health_report.xlsx",
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            use_container_width=True
        )
