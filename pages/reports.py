"""Reports & Exports page (CSV and Excel downloads)."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

import analytics
import database as db
from ui_components import render_empty_state, render_kpi_card, render_page_header
from utils import (
    build_excel_report_bytes,
    dataframe_to_csv_bytes,
    format_currency,
    format_date_display,
)


def render_reports(settings: dict[str, str]) -> None:
    """Render the Reports and Export page."""
    currency = settings.get("currency", "INR")
    date_fmt = settings.get("date_format", "%d %b %Y")

    render_page_header(
        eyebrow="Reporting Suite",
        title="Reports & Data Exports",
        subtitle="Generate filtered trip-wise, category-wise, or monthly financial reports and download as CSV or multi-sheet Excel.",
    )

    trips = db.get_all_trips()
    all_expenses = db.get_all_expenses()

    if not trips or not all_expenses:
        render_empty_state(
            "No Records Available for Reporting",
            "Add trips and expenses (or load sample data in Settings) to generate downloadable reports.",
        )
        return

    exp_dates = [date.fromisoformat(e["expense_date"]) for e in all_expenses]
    min_date, max_date = min(exp_dates), max(exp_dates)

    r_col1, r_col2, r_col3, r_col4 = st.columns([1.3, 1.2, 0.85, 0.85])
    with r_col1:
        report_type = st.selectbox(
            "Report Type",
            options=[
                "Trip-wise Expense Report",
                "Category-wise Expense Report",
                "Monthly Expense Report",
                "Detailed Transaction Ledger",
            ],
        )
    with r_col2:
        trip_filter_options = ["All Trips"] + [t["trip_name"] for t in trips]
        selected_trip_name = st.selectbox("Trip Scope", options=trip_filter_options)
    with r_col3:
        start_dt = st.date_input(
            "From Date", value=min_date, min_value=min_date, max_value=max_date
        )
    with r_col4:
        end_dt = st.date_input(
            "To Date", value=max_date, min_value=min_date, max_value=max_date
        )

    if end_dt < start_dt:
        st.error("To Date cannot be earlier than From Date.")
        return

    selected_trip_id = None
    if selected_trip_name != "All Trips":
        selected_trip_id = next(
            (t["trip_id"] for t in trips if t["trip_name"] == selected_trip_name), None
        )

    filtered_expenses = db.get_all_expenses(
        trip_id=selected_trip_id,
        start_date=start_dt,
        end_date=end_dt,
        sort_by="expense_date",
        sort_order="DESC",
    )

    if not filtered_expenses:
        render_empty_state(
            "No Transactions in Selected Scope",
            "Adjust the trip scope or date range to generate your report.",
        )
        return

    expenses_df = analytics.expenses_to_dataframe(filtered_expenses)
    cat_df = analytics.aggregate_by_category(expenses_df)
    monthly_df = analytics.aggregate_by_month(expenses_df)

    total_expenses = float(expenses_df["amount"].sum())
    tx_count = int(len(expenses_df))
    avg_tx = float(expenses_df["amount"].mean())
    highest_tx = float(expenses_df["amount"].max())

    # Report KPI Summary
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            "Total Expenses",
            format_currency(total_expenses, currency),
            f"Scope: {selected_trip_name}",
            icon="∑",
            icon_tone="purple",
        )
    with k2:
        render_kpi_card(
            "Transactions",
            str(tx_count),
            f"{format_date_display(start_dt, date_fmt)} → {format_date_display(end_dt, date_fmt)}",
            icon="#",
            icon_tone="cyan",
        )
    with k3:
        render_kpi_card(
            "Average Transaction",
            format_currency(avg_tx, currency),
            "Mean amount in selection",
            icon="≈",
            icon_tone="teal",
        )
    with k4:
        render_kpi_card(
            "Highest Expense",
            format_currency(highest_tx, currency),
            "Peak single transaction",
            icon="▲",
            icon_tone="amber",
        )

    # Build raw export DataFrame + pretty display DataFrame based on report type
    filtered_trips = (
        trips
        if selected_trip_id is None
        else [t for t in trips if t["trip_id"] == selected_trip_id]
    )
    trip_comp_df = analytics.aggregate_trip_comparison(filtered_trips, expenses_df)

    if report_type == "Trip-wise Expense Report":
        export_df = trip_comp_df[
            [
                "trip_id",
                "trip_name",
                "destination",
                "status",
                "budget",
                "actual_spent",
                "remaining_budget",
                "utilization_pct",
                "tx_count",
            ]
        ].rename(
            columns={
                "trip_id": "Trip ID",
                "trip_name": "Trip Name",
                "destination": "Destination",
                "status": "Status",
                "budget": f"Budget ({currency})",
                "actual_spent": f"Actual Spent ({currency})",
                "remaining_budget": f"Remaining Budget ({currency})",
                "utilization_pct": "Utilization (%)",
                "tx_count": "Transactions",
            }
        )
        file_slug = "trip_wise_report"
    elif report_type == "Category-wise Expense Report":
        export_df = cat_df.rename(
            columns={
                "category": "Category",
                "amount": f"Total Amount ({currency})",
                "count": "Transactions",
                "percentage": "Share (%)",
            }
        )
        file_slug = "category_wise_report"
    elif report_type == "Monthly Expense Report":
        export_df = monthly_df.rename(
            columns={
                "month_key": "Year-Month",
                "month_label": "Month",
                "amount": f"Total Amount ({currency})",
                "count": "Transactions",
            }
        )
        file_slug = "monthly_expense_report"
    else:
        export_df = expenses_df[
            [
                "expense_id",
                "expense_date",
                "expense_title",
                "trip_name",
                "destination",
                "category",
                "payment_method",
                "amount",
                "description",
            ]
        ].rename(
            columns={
                "expense_id": "Expense ID",
                "expense_date": "Date",
                "expense_title": "Title",
                "trip_name": "Trip",
                "destination": "Destination",
                "category": "Category",
                "payment_method": "Payment Method",
                "amount": f"Amount ({currency})",
                "description": "Description",
            }
        )
        file_slug = "detailed_transactions_report"

    transactions_export_df = expenses_df[
        [
            "expense_id",
            "expense_date",
            "expense_title",
            "trip_name",
            "category",
            "payment_method",
            "amount",
            "description",
        ]
    ].rename(
        columns={
            "expense_id": "Expense ID",
            "expense_date": "Date",
            "expense_title": "Title",
            "trip_name": "Trip",
            "category": "Category",
            "payment_method": "Payment Method",
            "amount": f"Amount ({currency})",
            "description": "Description",
        }
    )

    category_export_df = cat_df.rename(
        columns={
            "category": "Category",
            "amount": f"Total Amount ({currency})",
            "count": "Transactions",
            "percentage": "Share (%)",
        }
    )

    st.markdown(
        f'<div class="vl-section-title">{report_type} Preview</div>',
        unsafe_allow_html=True,
    )
    st.dataframe(export_df, use_container_width=True, hide_index=True)

    st.markdown(
        '<div class="vl-section-title">Category-wise Totals Summary</div>',
        unsafe_allow_html=True,
    )
    cat_summary_display = cat_df.copy()
    cat_summary_display["Amount"] = cat_summary_display["amount"].apply(
        lambda v: format_currency(v, currency)
    )
    cat_summary_display["Share"] = cat_summary_display["percentage"].apply(
        lambda v: f"{v:.1f}%"
    )
    st.dataframe(
        cat_summary_display[["category", "Amount", "Share", "count"]].rename(
            columns={"category": "Category", "count": "Transactions"}
        ),
        use_container_width=True,
        hide_index=True,
    )

    # Downloads
    st.markdown(
        '<div class="vl-section-title">Download Report</div>',
        unsafe_allow_html=True,
    )
    dl1, dl2 = st.columns(2)
    with dl1:
        csv_bytes = dataframe_to_csv_bytes(export_df)
        st.download_button(
            label="Download Report as CSV",
            data=csv_bytes,
            file_name=f"{file_slug}_{start_dt.isoformat()}_to_{end_dt.isoformat()}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    with dl2:
        summary_rows = [
            {"Metric": "Report Type", "Value": report_type},
            {"Metric": "Trip Scope", "Value": selected_trip_name},
            {
                "Metric": "Date Range",
                "Value": f"{start_dt.isoformat()} to {end_dt.isoformat()}",
            },
            {"Metric": "Currency", "Value": currency},
            {"Metric": "Total Expenses", "Value": round(total_expenses, 2)},
            {"Metric": "Number of Transactions", "Value": tx_count},
            {"Metric": "Average Transaction Amount", "Value": round(avg_tx, 2)},
            {"Metric": "Highest Expense", "Value": round(highest_tx, 2)},
        ]
        try:
            excel_bytes = build_excel_report_bytes(
                summary_rows=summary_rows,
                report_df=export_df,
                transactions_df=transactions_export_df,
                category_df=category_export_df,
                report_title=f"VoyageLedger — {report_type}",
            )
            st.download_button(
                label="Download Full Workbook as Excel (.xlsx)",
                data=excel_bytes,
                file_name=f"{file_slug}_{start_dt.isoformat()}_to_{end_dt.isoformat()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        except ImportError:
            st.info("Install `openpyxl` to enable Excel (.xlsx) report exports.")
