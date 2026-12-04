
import streamlit as st


def render_sidebar():

    st.sidebar.markdown(
        """
        <div style="padding: 12px 4px 22px 4px;">
            <div style="font-size: 28px; font-weight: 750; color: white;">
                🩺 MedTrail
            </div>
            <div style="font-size: 12px; color: #B7CBD7; margin-top: 5px;">
                YOUR HEALTH, THROUGH THE YEARS
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.sidebar.divider()

    page = st.sidebar.radio(
        "WORKSPACE",
        [
            "Dashboard",
            "Upload Reports",
            "Measurements",
            "Health Trends",
            "Review",
            "Export Data"
        ],
        label_visibility="visible"
    )

    st.sidebar.divider()

    st.sidebar.markdown(
        """
        <div style="font-size: 12px; color: #B7CBD7;">
            <b>MedTrail</b><br>
            Health Report Analytics<br><br>
            Academic Project
        </div>
        """,
        unsafe_allow_html=True
    )

    return page
