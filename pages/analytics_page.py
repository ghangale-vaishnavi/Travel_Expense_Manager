"""Advanced Analytics page with interactive Plotly visualizations."""

from __future__ import annotations

from datetime import date

import streamlit as st

import analytics
import database as db
from ui_components import render_empty_state, render_kpi_card, render_page_header
from utils import format_currency


def render_analytics(settings: dict[str, str]) -> None:
    """Render the interactive Analytics page."""
    currency = settings.get("currency", "INR")

    render_page_header(
        eyebrow="Visual Intelligence",
        title="Advanced Analytics",
        subtitle="Slice your travel expenditures by trip, category, and date range with synchronized interactive charts.",
    )

    trips = db.get_all_trips()
    all_expenses = db.get_all_expenses()

    if not trips or not all_expenses:
        render_empty_state(
            "Insufficient Data for Analytics",
            "Add trips and expense transactions (or load sample data from Settings) to unlock interactive charts.",
        )
        return

    # Interactive Filters
    exp_dates = [date.fromisoformat(e["expense_date"]) for e in all_expenses]
    min_date, max_date = min(exp_dates), max(exp_dates)

    trip_map = {t["trip_name"]: t for t in trips}
    with st.container():
        f1, f2, f3, f4 = st.columns([1.2, 1.2, 0.9, 0.9])
        with f1:
            selected_trip_names = st.multiselect(
                "Select Trip(s)",
                options=list(trip_map.keys()),
                default=list(trip_map.keys()),
            )
        with f2:
            selected_categories = st.multiselect(
                "Select Category(s)",
                options=list(db.EXPENSE_CATEGORIES),
                default=list(db.EXPENSE_CATEGORIES),
            )
        with f3:
            start_dt = st.date_input(
                "Start Date", value=min_date, min_value=min_date, max_value=max_date
            )
        with f4:
            end_dt = st.date_input(
                "End Date", value=max_date, min_value=min_date, max_value=max_date
            )

    if end_dt < start_dt:
        st.error("End Date cannot be earlier than Start Date.")
        return

    selected_trip_ids = {trip_map[name]["trip_id"] for name in selected_trip_names}
    filtered_trips = [t for t in trips if t["trip_id"] in selected_trip_ids]
    filtered_expenses = [
        e
        for e in all_expenses
        if e["trip_id"] in selected_trip_ids
        and e["category"] in selected_categories
        and start_dt <= date.fromisoformat(e["expense_date"]) <= end_dt
    ]

    if not filtered_expenses:
        render_empty_state(
            "No Transactions Match Selected Filters",
            "Expand your trip, category, or date range selection to display visualizations.",
        )
        return

    expenses_df = analytics.expenses_to_dataframe(filtered_expenses)
    kpis = analytics.compute_overview_kpis(filtered_trips, filtered_expenses)

    # Filtered KPI Strip
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Filtered Total Spend",
            format_currency(kpis["total_expenses"], currency),
            f"{kpis['total_transactions']} transaction(s)",
            icon="∑",
            icon_tone="purple",
        )
    with k2:
        render_kpi_card(
            "Selected Trip Budgets",
            format_currency(kpis["total_budget"], currency),
            f"Across {len(filtered_trips)} trip(s)",
            icon="◎",
            icon_tone="cyan",
        )
    with k3:
        render_kpi_card(
            "Avg Transaction",
            format_currency(kpis["avg_transaction"], currency),
            "Mean ticket size",
            icon="≈",
            icon_tone="teal",
        )
    with k4:
        render_kpi_card(
            "Budget Utilization",
            f"{kpis['budget_utilization_pct']:.1f}%",
            "Filtered spend / selected budgets",
            icon="%",
            icon_tone="amber",
        )

    cat_df = analytics.aggregate_by_category(expenses_df)
    monthly_df = analytics.aggregate_by_month(expenses_df)
    daily_df = analytics.aggregate_by_day(expenses_df)
    trip_comp_df = analytics.aggregate_trip_comparison(filtered_trips, expenses_df)
    payment_df = analytics.aggregate_by_payment_method(expenses_df)

    # Row 1: Category Donut & Monthly Bar
    r1_c1, r1_c2 = st.columns(2, gap="medium")
    with r1_c1:
        st.markdown('<div class="vl-section-title">1. Category-wise Spending</div>', unsafe_allow_html=True)
        st.plotly_chart(
            analytics.build_category_donut_chart(cat_df, currency_code=currency),
            use_container_width=True,
            key="ana_cat_donut",
        )
    with r1_c2:
        st.markdown('<div class="vl-section-title">2. Monthly Spending Analysis</div>', unsafe_allow_html=True)
        st.plotly_chart(
            analytics.build_monthly_bar_chart(monthly_df, currency_code=currency),
            use_container_width=True,
            key="ana_monthly_bar",
        )

    # Row 2: Daily Trend & Trip Comparison
    r2_c1, r2_c2 = st.columns(2, gap="medium")
    with r2_c1:
        st.markdown('<div class="vl-section-title">3. Daily Spending Trend</div>', unsafe_allow_html=True)
        show_cum = st.toggle("Show Cumulative Curve", value=False, key="ana_cum_toggle")
        st.plotly_chart(
            analytics.build_daily_trend_chart(
                daily_df, currency_code=currency, show_cumulative=show_cum, height=340
            ),
            use_container_width=True,
            key="ana_daily_line",
        )
    with r2_c2:
        st.markdown('<div class="vl-section-title">4. Trip Comparison</div>', unsafe_allow_html=True)
        st.plotly_chart(
            analytics.build_trip_comparison_chart(trip_comp_df, currency_code=currency, height=375),
            use_container_width=True,
            key="ana_trip_comp",
        )

    # Row 3: Budget vs Actual & Payment Method Analysis
    r3_c1, r3_c2 = st.columns(2, gap="medium")
    with r3_c1:
        st.markdown('<div class="vl-section-title">5. Budget vs Actual Spending</div>', unsafe_allow_html=True)
        st.plotly_chart(
            analytics.build_budget_vs_actual_chart(trip_comp_df, currency_code=currency),
            use_container_width=True,
            key="ana_bva",
        )
    with r3_c2:
        st.markdown('<div class="vl-section-title">6. Payment Method Analysis</div>', unsafe_allow_html=True)
        st.plotly_chart(
            analytics.build_payment_method_chart(payment_df, currency_code=currency),
            use_container_width=True,
            key="ana_payment",
        )
