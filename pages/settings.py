"""Settings page: preferences, database info, sample data, and safe reset."""

from __future__ import annotations

import html
import streamlit as st

import database as db
from ui_components import render_page_header
from utils import (
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
    CURRENCY_CONFIG,
    DATE_FORMAT_OPTIONS,
)


def render_settings(settings: dict[str, str]) -> None:
    """Render the Application Settings & Maintenance page."""
    render_page_header(
        eyebrow="Configuration & Maintenance",
        title="Settings",
        subtitle="Customize currency and date formatting, inspect SQLite storage health, load sample data, or reset your workspace.",
    )

    col_pref, col_info = st.columns([1.25, 1.0], gap="large")

    with col_pref:
        st.markdown(
            '<div class="vl-section-title">Display & Profile Preferences</div>',
            unsafe_allow_html=True,
        )
        with st.form("settings_preferences_form"):
            currency_codes = list(CURRENCY_CONFIG.keys())
            curr_labels = {
                code: f"{info['symbol']} — {info['name']}"
                for code, info in CURRENCY_CONFIG.items()
            }
            current_curr = settings.get("currency", "INR")
            if current_curr not in currency_codes:
                current_curr = "INR"

            selected_currency = st.selectbox(
                "Display Currency (Default: INR)",
                options=currency_codes,
                index=currency_codes.index(current_curr),
                format_func=lambda c: curr_labels[c],
            )

            date_keys = list(DATE_FORMAT_OPTIONS.keys())
            current_dfmt = settings.get("date_format", "%d %b %Y")
            if current_dfmt not in date_keys:
                current_dfmt = "%d %b %Y"

            selected_date_fmt = st.selectbox(
                "Date Format Preference",
                options=date_keys,
                index=date_keys.index(current_dfmt),
                format_func=lambda k: DATE_FORMAT_OPTIONS[k],
            )

            traveler_name = st.text_input(
                "Traveler / Workspace Name",
                value=settings.get("traveler_name", "Alex Mercer"),
                max_chars=60,
            )
            traveler_role = st.text_input(
                "Profile Subtitle",
                value=settings.get("traveler_role", "Travel Finance Workspace"),
                max_chars=60,
            )

            save_prefs = st.form_submit_button(
                "Save Preferences", type="primary", use_container_width=True
            )

        if save_prefs:
            try:
                db.update_settings(
                    {
                        "currency": selected_currency,
                        "date_format": selected_date_fmt,
                        "traveler_name": traveler_name.strip() or "Traveler",
                        "traveler_role": traveler_role.strip() or "Travel Workspace",
                    }
                )
                st.success("Preferences saved to SQLite database.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))

    with col_info:
        db_info = db.get_database_info()
        st.markdown(
            '<div class="vl-section-title">Application & Database Info</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
            <div class="vl-card">
                <div class="vl-card-title">{html.escape(APP_NAME)} · {html.escape(APP_SUBTITLE)}</div>
                <div class="vl-card-sub">Version {html.escape(APP_VERSION)}</div>
                <div style="margin-top:0.85rem; font-size:0.85rem; color:#cbd5e1; line-height:1.75;">
                    <div><strong>Stack:</strong> Python 3 · Streamlit · SQLite · Pandas · Plotly · NumPy</div>
                    <div><strong>Database File:</strong> <code>{html.escape(db_info['db_path'])}</code></div>
                    <div><strong>Database Size:</strong> {db_info['size_kb']} KB</div>
                    <div><strong>Stored Trips:</strong> {db_info['trip_count']}</div>
                    <div><strong>Stored Expenses:</strong> {db_info['expense_count']}</div>
                    <div><strong>Foreign Key Enforcement:</strong> Enabled (<code>PRAGMA foreign_keys = ON</code>)</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    col_sample, col_reset = st.columns(2, gap="large")

    with col_sample:
        st.markdown(
            '<div class="vl-section-title">Sample Data Generator</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            """
            <div class="vl-card">
                <div class="vl-card-title">Populate Realistic Demo Portfolio</div>
                <div class="vl-card-sub">
                    Inserts 4 realistic trips (Manali & Spiti, Goa Workation, Tokyo & Kyoto, Jaipur Weekend)
                    and 28 categorized expenses across all 7 categories and 5 payment methods.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Load Sample Dataset", type="primary", use_container_width=True):
            result = db.load_sample_data()
            st.success(
                f"Inserted {result['trips_added']} sample trips and {result['expenses_added']} expenses."
            )
            st.rerun()

    with col_reset:
        st.markdown(
            '<div class="vl-section-title">Application Reset</div>',
            unsafe_allow_html=True,
        )
        st.warning(
            "Resetting the database will permanently delete all stored trips and expenses. "
            "Your data will not be deleted unless you explicitly confirm below."
        )
        confirm_checkbox = st.checkbox(
            "I understand this will permanently erase all trips and expenses.",
            key="settings_confirm_reset_cb",
        )
        reset_prefs_too = st.checkbox(
            "Also restore default preferences (Currency: INR, Default Date Format)",
            key="settings_confirm_reset_prefs",
        )
        confirm_phrase = st.text_input(
            "Type RESET to enable confirmation",
            placeholder="Type RESET",
            key="settings_reset_phrase",
        )
        can_reset = confirm_checkbox and confirm_phrase.strip().upper() == "RESET"
        if st.button(
            "Reset Application Database",
            type="primary",
            disabled=not can_reset,
            use_container_width=True,
        ):
            db.reset_database(reset_settings=reset_prefs_too)
            st.success("Application database has been cleanly reset.")
            st.rerun()
