"""Smart Expense Insights page powered by Pandas and NumPy statistical analysis."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
import insights
from ui_components import (
    render_empty_state,
    render_insight_card,
    render_kpi_card,
    render_page_header,
)
from utils import format_currency, format_date_display


def render_insights(settings: dict[str, str]) -> None:
    """Render the Smart Insights page."""
    currency = settings.get("currency", "INR")
    date_fmt = settings.get("date_format", "%d %b %Y")

    render_page_header(
        eyebrow="Statistical Intelligence",
        title="Smart Expense Insights",
        subtitle="Automated spending diagnostics, IQR statistical anomaly detection, budget forecasts, and tailored cost-control recommendations.",
    )

    trips = db.get_all_trips()
    expenses = db.get_all_expenses()

    if not trips or not expenses:
        render_empty_state(
            "No Expense Records to Analyze",
            "Record travel expenses or load sample data in Settings to generate statistical insights and anomaly detection.",
        )
        return

    report = insights.generate_smart_insights(trips, expenses, currency_code=currency)
    sm = report["summary_metrics"]
    anomalies = report["anomalies"]
    projections = report["trip_projections"]
    cards = report["insight_cards"]

    # Top Statistical KPI Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Highest Category",
            sm["highest_category"],
            f"{format_currency(sm['highest_category_amount'], currency)} ({sm['highest_category_pct']:.1f}%)",
            icon="▲",
            icon_tone="purple",
        )
    with c2:
        render_kpi_card(
            "Lowest Category",
            sm["lowest_category"],
            f"{format_currency(sm['lowest_category_amount'], currency)} ({sm['lowest_category_pct']:.1f}%)",
            icon="▼",
            icon_tone="teal",
        )
    with c3:
        render_kpi_card(
            "Avg Daily Spending",
            format_currency(sm["avg_daily_spending"], currency),
            f"Across {sm['distinct_spending_days']} active spend day(s)",
            icon="◷",
            icon_tone="cyan",
        )
    with c4:
        max_tx = sm["most_expensive_tx"]
        render_kpi_card(
            "Most Expensive Txn",
            format_currency(max_tx["amount"], currency),
            f"{max_tx['expense_title'][:28]} ({max_tx['category']})",
            icon="★",
            icon_tone="amber",
        )

    c5, c6, c7, c8 = st.columns(4)
    with c5:
        render_kpi_card(
            "Mean Transaction",
            format_currency(sm["avg_expense_amount"], currency),
            f"Median: {format_currency(sm['median_expense_amount'], currency)}",
            icon="μ",
            icon_tone="cyan",
        )
    with c6:
        render_kpi_card(
            "Spend Volatility (SD)",
            format_currency(sm["std_expense_amount"], currency),
            "Transaction size dispersion",
            icon="σ",
            icon_tone="purple",
        )
    with c7:
        render_kpi_card(
            "Weekend vs Weekday",
            f"{sm['weekend_share_pct']:.1f}% / {sm['weekday_share_pct']:.1f}%",
            "Weekend / Weekday spend split",
            icon="◫",
            icon_tone="teal",
        )
    with c8:
        outlier_cnt = len(anomalies["outliers"])
        render_kpi_card(
            "IQR Outliers Flagged",
            str(outlier_cnt),
            (
                f"Upper fence: {format_currency(anomalies['upper_bound'], currency)}"
                if anomalies["sufficient_data"]
                else "Need 4+ txns for IQR"
            ),
            icon="!",
            icon_tone="rose" if outlier_cnt > 0 else "teal",
        )

    # Actionable Insight Cards
    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="vl-section-title">Automated Diagnostic & Recommendation Cards</div>',
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns(2, gap="medium")
    for idx, card in enumerate(cards):
        target_col = left_col if idx % 2 == 0 else right_col
        with target_col:
            render_insight_card(card)

    # Trip Budget Forecast & Sufficiency Table
    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="vl-section-title">Trip Expenditure Projections & Budget Sufficiency</div>',
        unsafe_allow_html=True,
    )
    proj_rows = []
    for p in projections:
        status_label = {
            "exceeded": "Exceeded",
            "at_risk": "At Risk",
            "on_track": "On Track",
        }.get(p["health"], "On Track")
        proj_rows.append(
            {
                "Trip": p["trip_name"],
                "Status": p["status"],
                "Budget": format_currency(p["budget"], currency),
                "Actual Spent": format_currency(p["actual_spent"], currency),
                "Expected / Day": format_currency(p["expected_daily_budget"], currency),
                "Actual / Day": format_currency(p["actual_daily_rate"], currency),
                "Estimated Total": format_currency(p["estimated_total"], currency),
                "Safe Daily Cap": format_currency(max(0.0, p["safe_daily_allowance"]), currency),
                "Health": status_label,
            }
        )
    st.dataframe(pd.DataFrame(proj_rows), use_container_width=True, hide_index=True)

    # IQR Anomaly Detection Breakdown
    st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="vl-section-title">IQR Anomaly Detection Ledger</div>',
        unsafe_allow_html=True,
    )
    if not anomalies["sufficient_data"]:
        st.info(
            "At least 4 expense records are required to compute Interquartile Range (Q1, Q3, IQR) fences."
        )
    else:
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Q1 (25th Pct)", format_currency(anomalies["q1"], currency))
        b2.metric("Median (50th Pct)", format_currency(anomalies["median"], currency))
        b3.metric("Q3 (75th Pct)", format_currency(anomalies["q3"], currency))
        b4.metric("Upper Fence (Q3 + 1.5×IQR)", format_currency(anomalies["upper_bound"], currency))

        if anomalies["outliers"]:
            outlier_rows = [
                {
                    "Date": format_date_display(o["expense_date"], date_fmt),
                    "Transaction": o["expense_title"],
                    "Trip": o["trip_name"],
                    "Category": o["category"],
                    "Amount": format_currency(o["amount"], currency),
                    "Above Fence By": format_currency(o["excess_above_threshold"], currency),
                }
                for o in anomalies["outliers"]
            ]
            st.dataframe(pd.DataFrame(outlier_rows), use_container_width=True, hide_index=True)
        else:
            st.success(
                "All recorded transactions fall within normal statistical IQR boundaries."
            )
