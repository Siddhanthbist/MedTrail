
import streamlit as st


def render_metric_cards(reports, measurements, unique_tests, pending):

    metrics = [
        ("📄 Reports", reports, "Reports uploaded"),
        ("📊 Measurements", measurements, "Extracted results"),
        ("🧪 Unique Tests", unique_tests, "Tests identified"),
        ("🔍 Pending", pending, "Need review"),
    ]

    columns = st.columns(4)

    for column, (label, value, description) in zip(columns, metrics):

        with column:
            with st.container(border=True, height=165):

                st.markdown(
                    f"**{label}**"
                )

                st.markdown(
                    f"<div style='font-size:32px; font-weight:700; "
                    f"color:#243746; margin-top:12px;'>{value}</div>",
                    unsafe_allow_html=True
                )

                st.caption(description)
