
import streamlit as st


def render_metric_cards(reports, measurements, unique_tests, pending):

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Reports Processed",
        reports
    )

    col2.metric(
        "Measurements",
        measurements
    )

    col3.metric(
        "Unique Tests",
        unique_tests
    )

    col4.metric(
        "Pending Reviews",
        pending
    )
