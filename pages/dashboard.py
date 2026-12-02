"""Overview Dashboard page."""

from __future__ import annotations

import html
import pandas as pd
import streamlit as st

import analytics
import database as db
from ui_components import (
    render_empty_state,
    render_kpi_card,
    render_page_header,
    render_progress_bar_html,
    render_status_badge,
)
from utils import format_currency, format_date_display


def render_dashboard(settings: dict[str, str]) -> None:
    """Render the main Overview Dashboard page."""
    currency = settings.get("currency", "INR")
    date_fmt = settings.get("date_format", "%d %b %Y")

    render_page_header(
        eyebrow="Executive Overview",
        title="Travel Finance Dashboard",
        subtitle="Real-time visibility into trip budgets, spending trajectories, category allocation, and latest transactions.",
    )

    trips = db.get_all_trips()
    expenses = db.get_all_expenses()
    kpis = analytics.compute_overview_kpis(trips, expenses)

    # 6 Required KPI Cards (3 x 2 clean SaaS grid)
    row1 = st.columns(3)
    with row1[0]:
        render_kpi_card(
            label="Total Travel Expenses",
            value=format_currency(kpis["total_expenses"], currency),
            delta=f"{kpis['total_transactions']} recorded transaction(s)",
            icon="₹" if currency == "INR" else "$",
            icon_tone="purple",
        )
    with row1[1]:
        render_kpi_card(
            label="Total Travel Budget",
            value=format_currency(kpis["total_budget"], currency),
            delta=f"Across {kpis['total_trips']} planned/active trip(s)",
            icon="◎",
            icon_tone="cyan",
        )
    with row1[2]:
        rem = kpis["remaining_budget"]
        rem_tone = "negative" if rem < 0 else ("warning" if kpis["budget_utilization_pct"] >= 85 else "positive")
        rem_label = "Over total budget" if rem < 0 else "Available across all trips"
        render_kpi_card(
            label="Remaining Budget",
            value=format_currency(rem, currency),
            delta=rem_label,
            icon="◫",
            icon_tone="rose" if rem < 0 else "teal",
            delta_tone=rem_tone,
        )

    row2 = st.columns(3)
    with row2[0]:
        active_cnt = sum(1 for t in trips if t["status"] == "Ongoing")
        render_kpi_card(
            label="Total Trips",
            value=str(kpis["total_trips"]),
            delta=f"{active_cnt} ongoing · {sum(1 for t in trips if t['status'] == 'Completed')} completed",
            icon="✈",
            icon_tone="cyan",
        )
    with row2[1]:
        render_kpi_card(
            label="Average Expense Per Trip",
            value=format_currency(kpis["avg_expense_per_trip"], currency),
            delta=f"Avg transaction: {format_currency(kpis['avg_transaction'], currency)}",
            icon="≈",
            icon_tone="amber",
        )
    with row2[2]:
        util = kpis["budget_utilization_pct"]
        util_tone = "negative" if util > 100 else ("warning" if util >= 85 else "positive")
        util_note = (
            "Budget exceeded"
            if util > 100
            else ("Approaching budget cap" if util >= 85 else "Healthy utilization")
        )
        render_kpi_card(
            label="Budget Utilization",
            value=f"{util:.1f}%",
            delta=util_note,
            icon="%",
            icon_tone="rose" if util > 100 else "purple",
            delta_tone=util_tone,
        )

    # Empty state handling
    if not trips and not expenses:
        render_empty_state(
            "No Travel Data Yet",
            "Start by creating your first trip and logging travel expenses, or load realistic sample data to explore all charts and smart insights.",
        )
        cta_cols = st.columns([1, 1, 1])
        with cta_cols[0]:
            if st.button("Add New Trip", type="primary", use_container_width=True):
                st.session_state["current_page"] = "Add New Trip"
                st.rerun()
        with cta_cols[1]:
            if st.button("Load Sample Data", type="secondary", use_container_width=True):
                result = db.load_sample_data()
                st.success(
                    f"Loaded {result['trips_added']} sample trips and {result['expenses_added']} expenses."
                )
                st.rerun()
        with cta_cols[2]:
            if st.button("Go to Settings", type="secondary", use_container_width=True):
                st.session_state["current_page"] = "Settings"
                st.rerun()
        return

    expenses_df = analytics.expenses_to_dataframe(expenses)

    # Section A & B: Spending Overview + Expense Distribution
    col_left, col_right = st.columns([1.45, 1.0], gap="medium")

    with col_left:
        st.markdown('<div class="vl-section-title">Spending Overview</div>', unsafe_allow_html=True)
        if expenses_df.empty:
            render_empty_state(
                "No Expenses Recorded",
                "Trips exist in your database, but no expenses have been logged yet. Head to Expense Manager to record your first transaction.",
            )
        else:
            tab_daily, tab_cumulative, tab_monthly = st.tabs(
                ["Daily Spending", "Cumulative Spend", "Monthly Trends"]
            )
            daily_df = analytics.aggregate_by_day(expenses_df)
            monthly_df = analytics.aggregate_by_month(expenses_df)

            with tab_daily:
                fig_daily = analytics.build_daily_trend_chart(
                    daily_df, currency_code=currency, show_cumulative=False, height=340
                )
                st.plotly_chart(fig_daily, use_container_width=True, key="dash_daily")
            with tab_cumulative:
                fig_cum = analytics.build_daily_trend_chart(
                    daily_df, currency_code=currency, show_cumulative=True, height=340
                )
                st.plotly_chart(fig_cum, use_container_width=True, key="dash_cum")
            with tab_monthly:
                fig_month = analytics.build_monthly_bar_chart(
                    monthly_df, currency_code=currency, height=340
                )
                st.plotly_chart(fig_month, use_container_width=True, key="dash_month")

    with col_right:
        st.markdown('<div class="vl-section-title">Expense Distribution</div>', unsafe_allow_html=True)
        if expenses_df.empty:
            render_empty_state(
                "No Category Breakdown",
                "Add expenses to visualize percentage contribution across travel categories.",
            )
        else:
            cat_df = analytics.aggregate_by_category(expenses_df)
            fig_cat = analytics.build_category_donut_chart(
                cat_df, currency_code=currency, height=310
            )
            st.plotly_chart(fig_cat, use_container_width=True, key="dash_cat_donut")

            # Compact category share summary
            cat_display = cat_df.copy()
            cat_display["Amount"] = cat_display["amount"].apply(
                lambda x: format_currency(x, currency)
            )
            cat_display["Share"] = cat_display["percentage"].apply(lambda p: f"{p:.1f}%")
            cat_display = cat_display.rename(columns={"category": "Category", "count": "Txns"})
            st.dataframe(
                cat_display[["Category", "Amount", "Share", "Txns"]],
                use_container_width=True,
                hide_index=True,
                height=175,
            )

    st.markdown("<div style='height: 0.4rem'></div>", unsafe_allow_html=True)

    # Section C & D: Recent Transactions + Budget Monitoring
    sec_c, sec_d = st.columns([1.15, 1.0], gap="medium")

    with sec_c:
        st.markdown('<div class="vl-section-title">Recent Transactions</div>', unsafe_allow_html=True)
        if not expenses:
            render_empty_state(
                "No Recent Transactions",
                "Your latest travel purchases and bookings will appear here once recorded.",
            )
        else:
            recent_rows = []
            for item in expenses[:8]:
                recent_rows.append(
                    {
                        "Title": item["expense_title"],
                        "Category": item["category"],
                        "Trip": item["trip_name"],
                        "Date": format_date_display(item["expense_date"], date_fmt),
                        "Amount": format_currency(item["amount"], currency),
                    }
                )
            st.dataframe(
                pd.DataFrame(recent_rows),
                use_container_width=True,
                hide_index=True,
                height=340,
            )

    with sec_d:
        st.markdown('<div class="vl-section-title">Budget Monitoring</div>', unsafe_allow_html=True)
        if not trips:
            render_empty_state(
                "No Trip Budgets",
                "Create a trip to monitor planned budgets against actual spending.",
            )
        else:
            trip_comp_df = analytics.aggregate_trip_comparison(trips, expenses_df)
            fig_bva = analytics.build_budget_vs_actual_chart(
                trip_comp_df, currency_code=currency, height=250
            )
            st.plotly_chart(fig_bva, use_container_width=True, key="dash_bva")

            for trip in trips[:4]:
                util = float(trip["utilization_pct"])
                rem = float(trip["remaining_budget"])
                rem_text = (
                    f"Over by {format_currency(abs(rem), currency)}"
                    if rem < 0
                    else f"{format_currency(rem, currency)} left"
                )
                st.markdown(
                    f"""
                    <div class="vl-card" style="padding: 0.78rem 1rem; margin-bottom: 0.55rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <span style="font-weight:600; font-size:0.88rem; color:#f8fafc;">
                                {html.escape(trip['trip_name'])}
                            </span>
                            {render_status_badge(trip['status'])}
                        </div>
                        {render_progress_bar_html(util)}
                        <div style="display:flex; justify-content:space-between; font-size:0.77rem; color:#94a3b8;">
                            <span>Spent {format_currency(trip['total_expenses'], currency)} / {format_currency(trip['budget'], currency)} ({util:.1f}%)</span>
                            <span style="color:{'#fb7185' if rem < 0 else '#34d399'}; font-weight:600;">{html.escape(rem_text)}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
