"""Automated tests for analytics aggregations, Plotly figures, insights, and exports."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

import analytics
import database as db
import insights
from utils import build_excel_report_bytes, dataframe_to_csv_bytes, format_currency


@pytest.fixture()
def populated_db(tmp_path: Path) -> Path:
    """Initialize a temporary database populated with sample trips and expenses."""
    db_file = tmp_path / "analytics_test.db"
    db.init_db(db_file)
    db.load_sample_data(db_file)
    return db_file


def test_kpis_and_aggregations(populated_db: Path) -> None:
    """Verify KPI math and Pandas aggregations match SQLite totals."""
    trips = db.get_all_trips(db_path=populated_db)
    expenses = db.get_all_expenses(db_path=populated_db)
    kpis = analytics.compute_overview_kpis(trips, expenses)

    assert kpis["total_trips"] == 4
    assert kpis["total_transactions"] == 28
    assert kpis["total_budget"] == pytest.approx(240000.0, rel=1e-4)
    assert kpis["total_expenses"] > 0
    assert kpis["remaining_budget"] == pytest.approx(
        kpis["total_budget"] - kpis["total_expenses"], rel=1e-4
    )

    exp_df = analytics.expenses_to_dataframe(expenses)
    cat_df = analytics.aggregate_by_category(exp_df)
    assert pytest.approx(cat_df["amount"].sum(), rel=1e-4) == kpis["total_expenses"]
    assert pytest.approx(cat_df["percentage"].sum(), abs=0.15) == 100.0

    monthly_df = analytics.aggregate_by_month(exp_df)
    assert not monthly_df.empty
    assert pytest.approx(monthly_df["amount"].sum(), rel=1e-4) == kpis["total_expenses"]

    daily_df = analytics.aggregate_by_day(exp_df)
    assert daily_df["cumulative_amount"].iloc[-1] == pytest.approx(
        kpis["total_expenses"], rel=1e-4
    )

    pay_df = analytics.aggregate_by_payment_method(exp_df)
    assert len(pay_df) == 5

    trip_comp_df = analytics.aggregate_trip_comparison(trips, exp_df)
    assert len(trip_comp_df) == 4

    # Verify all 6 Plotly charts build without errors
    assert len(analytics.build_category_donut_chart(cat_df).data) == 1
    assert len(analytics.build_monthly_bar_chart(monthly_df).data) == 1
    assert len(analytics.build_daily_trend_chart(daily_df).data) == 1
    assert len(analytics.build_trip_comparison_chart(trip_comp_df).data) == 1
    assert len(analytics.build_budget_vs_actual_chart(trip_comp_df).data) == 2
    assert len(analytics.build_payment_method_chart(pay_df).data) == 1


def test_smart_insights_and_iqr_anomalies(populated_db: Path) -> None:
    """Verify statistical insights engine and IQR anomaly detection."""
    trips = db.get_all_trips(db_path=populated_db)
    expenses = db.get_all_expenses(db_path=populated_db)

    result = insights.generate_smart_insights(
        trips, expenses, currency_code="INR", reference_date=date(2026, 11, 30)
    )
    assert result["has_data"] is True
    sm = result["summary_metrics"]
    assert sm["highest_category"] == "Transportation"
    assert sm["avg_daily_spending"] > 0
    assert sm["most_expensive_tx"]["amount"] == 58500.0

    anomalies = result["anomalies"]
    assert anomalies["sufficient_data"] is True
    assert len(anomalies["outliers"]) >= 1
    assert anomalies["outliers"][0]["expense_title"] == "International Flight Booking"
    assert len(result["insight_cards"]) >= 4


def test_currency_formatting_and_exports(populated_db: Path) -> None:
    """Verify INR/USD formatting and CSV/Excel report byte generation."""
    assert format_currency(145000, "INR") == "₹1,45,000.00"
    assert format_currency(145000, "USD") == "$145,000.00"
    assert format_currency(-500, "INR") == "-₹500.00"

    expenses = db.get_all_expenses(db_path=populated_db)
    exp_df = analytics.expenses_to_dataframe(expenses)
    cat_df = analytics.aggregate_by_category(exp_df)

    csv_bytes = dataframe_to_csv_bytes(cat_df)
    assert b"Transportation" in csv_bytes

    xlsx_bytes = build_excel_report_bytes(
        summary_rows=[{"Metric": "Total", "Value": float(exp_df["amount"].sum())}],
        report_df=cat_df,
        transactions_df=exp_df[["expense_id", "expense_title", "amount"]],
        category_df=cat_df,
    )
    assert xlsx_bytes[:2] == b"PK"
