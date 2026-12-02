"""Main entry point for Smart Travel Expense Manager (VoyageLedger)."""

from __future__ import annotations

import html
import streamlit as st

import database as db
from pages.analytics_page import render_analytics
from pages.dashboard import render_dashboard
from pages.expenses import render_expenses
from pages.insights_page import render_insights
from pages.reports import render_reports
from pages.settings import render_settings
from pages.trips import render_add_trip, render_my_trips
from ui_components import LOGO_PATH, inject_custom_css
from utils import APP_NAME, APP_SUBTITLE, APP_VERSION

st.set_page_config(
    page_title=f"{APP_NAME} | {APP_SUBTITLE}",
    page_icon=str(LOGO_PATH) if LOGO_PATH.exists() else "✈",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_ITEMS: list[tuple[str, str]] = [
    ("Overview Dashboard", "◩"),
    ("My Trips", "✈"),
    ("Add New Trip", "＋"),
    ("Expense Manager", "◫"),
    ("Analytics", "◔"),
    ("Smart Insights", "✦"),
    ("Reports", "▤"),
    ("Settings", "⚙"),
]


def _render_sidebar(settings: dict[str, str]) -> str:
    """Render custom SaaS sidebar navigation, brand logo, profile, and version."""
    with st.sidebar:
        logo_col, brand_col = st.columns([0.28, 0.72], gap="small")
        with logo_col:
            if LOGO_PATH.exists():
                st.image(str(LOGO_PATH), width=46)
        with brand_col:
            st.markdown(
                f"""
                <div class="vl-brand-card">
                    <div class="vl-brand-title">{html.escape(APP_NAME)}</div>
                    <div class="vl-brand-sub">Travel Finance</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown('<div class="vl-nav-label">Navigation</div>', unsafe_allow_html=True)

        if "current_page" not in st.session_state:
            st.session_state["current_page"] = "Overview Dashboard"

        current_page = st.session_state["current_page"]

        for page_name, icon in NAV_ITEMS:
            is_active = current_page == page_name
            if st.button(
                f"{icon}  {page_name}",
                key=f"nav_{page_name}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                if current_page != page_name:
                    st.session_state["current_page"] = page_name
                    st.rerun()

        # Sidebar Profile Summary
        trips = db.get_all_trips()
        traveler_name = settings.get("traveler_name", "Alex Mercer")
        traveler_role = settings.get("traveler_role", "Travel Finance Workspace")
        initials = "".join(part[0].upper() for part in traveler_name.split()[:2]) or "VL"
        currency = settings.get("currency", "INR")

        st.markdown(
            f"""
            <div class="vl-profile-card">
                <div class="vl-profile-row">
                    <div class="vl-avatar">{html.escape(initials)}</div>
                    <div>
                        <div class="vl-profile-name">{html.escape(traveler_name)}</div>
                        <div class="vl-profile-role">{html.escape(traveler_role)}</div>
                    </div>
                </div>
                <div class="vl-profile-meta">
                    <span>Currency: <strong>{html.escape(currency)}</strong></span>
                    <span>Trips: <strong>{len(trips)}</strong></span>
                </div>
            </div>
            <div class="vl-version-footer">
                {html.escape(APP_NAME)} · v{html.escape(APP_VERSION)} · SQLite Local
            </div>
            """,
            unsafe_allow_html=True,
        )

    return st.session_state["current_page"]


def main() -> None:
    """Initialize database, inject styling, and dispatch the active page."""
    db.init_db()
    inject_custom_css()
    settings = db.get_settings()

    active_page = _render_sidebar(settings)

    page_routes = {
        "Overview Dashboard": render_dashboard,
        "My Trips": render_my_trips,
        "Add New Trip": render_add_trip,
        "Expense Manager": render_expenses,
        "Analytics": render_analytics,
        "Smart Insights": render_insights,
        "Reports": render_reports,
        "Settings": render_settings,
    }

    renderer = page_routes.get(active_page, render_dashboard)
    renderer(settings)


if __name__ == "__main__":
    main()
