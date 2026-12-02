"""Statistical expense insights engine, IQR anomaly detection, and recommendations."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from analytics import (
    aggregate_by_category,
    aggregate_by_payment_method,
    expenses_to_dataframe,
)
from utils import format_currency


def detect_anomalies_iqr(expenses_df: pd.DataFrame) -> dict[str, Any]:
    """Detect unusually high expense transactions using the Interquartile Range (IQR) method."""
    if expenses_df.empty or len(expenses_df) < 4:
        return {
            "sufficient_data": False,
            "q1": 0.0,
            "median": 0.0,
            "q3": 0.0,
            "iqr": 0.0,
            "lower_bound": 0.0,
            "upper_bound": 0.0,
            "outliers": [],
        }

    amounts = expenses_df["amount"].astype(float).to_numpy()
    q1 = float(np.percentile(amounts, 25))
    median = float(np.percentile(amounts, 50))
    q3 = float(np.percentile(amounts, 75))
    iqr = float(q3 - q1)

    if iqr > 0:
        upper_bound = q3 + 1.5 * iqr
        lower_bound = max(0.0, q1 - 1.5 * iqr)
    else:
        std_val = float(np.std(amounts))
        mean_val = float(np.mean(amounts))
        upper_bound = mean_val + 2.0 * std_val if std_val > 0 else mean_val
        lower_bound = 0.0

    outlier_df = expenses_df[expenses_df["amount"] > upper_bound].sort_values(
        "amount", ascending=False
    )
    outliers = []
    for _, row in outlier_df.iterrows():
        outliers.append(
            {
                "expense_id": int(row["expense_id"]),
                "expense_title": str(row["expense_title"]),
                "amount": round(float(row["amount"]), 2),
                "category": str(row["category"]),
                "trip_name": str(row.get("trip_name", "")),
                "expense_date": str(row["expense_date"]),
                "excess_above_threshold": round(float(row["amount"]) - upper_bound, 2),
            }
        )

    return {
        "sufficient_data": True,
        "q1": round(q1, 2),
        "median": round(median, 2),
        "q3": round(q3, 2),
        "iqr": round(iqr, 2),
        "lower_bound": round(lower_bound, 2),
        "upper_bound": round(upper_bound, 2),
        "outliers": outliers,
    }


def analyze_trip_projections(
    trips: list[dict[str, Any]],
    expenses_df: pd.DataFrame,
    reference_date: date | None = None,
) -> list[dict[str, Any]]:
    """Estimate total trip expenditure and compare actual vs expected daily pace."""
    today = reference_date or date.today()
    projections: list[dict[str, Any]] = []

    for trip in trips:
        tid = int(trip["trip_id"])
        budget = float(trip.get("budget", 0.0))
        start_dt = date.fromisoformat(str(trip["start_date"])[:10])
        end_dt = date.fromisoformat(str(trip["end_date"])[:10])
        duration_days = max(1, (end_dt - start_dt).days + 1)

        if not expenses_df.empty:
            trip_exps = expenses_df[expenses_df["trip_id"] == tid]
            actual_spent = float(trip_exps["amount"].sum())
            active_days = max(1, int(trip_exps["expense_date"].nunique()))
        else:
            actual_spent = 0.0
            active_days = 0

        if trip["status"] == "Completed":
            elapsed_days = duration_days
        elif trip["status"] == "Ongoing":
            if today < start_dt:
                elapsed_days = max(1, active_days)
            elif today > end_dt:
                elapsed_days = duration_days
            else:
                elapsed_days = max(1, (today - start_dt).days + 1)
        else:
            elapsed_days = max(1, active_days) if active_days > 0 else 1

        expected_daily_budget = budget / duration_days if duration_days > 0 else 0.0
        actual_daily_rate = actual_spent / elapsed_days if actual_spent > 0 else 0.0

        if trip["status"] == "Ongoing" and actual_spent > 0:
            estimated_total = actual_daily_rate * duration_days
        elif trip["status"] == "Planned":
            estimated_total = actual_spent
        else:
            estimated_total = actual_spent

        remaining_budget = budget - actual_spent
        remaining_days = max(0, duration_days - elapsed_days)
        safe_daily_allowance = (
            remaining_budget / remaining_days if remaining_days > 0 else remaining_budget
        )
        utilization_pct = (actual_spent / budget * 100.0) if budget > 0 else 0.0

        if actual_spent > budget:
            health = "exceeded"
        elif estimated_total > budget or utilization_pct >= 85.0:
            health = "at_risk"
        else:
            health = "on_track"

        projections.append(
            {
                "trip_id": tid,
                "trip_name": trip["trip_name"],
                "status": trip["status"],
                "duration_days": duration_days,
                "elapsed_days": elapsed_days,
                "remaining_days": remaining_days,
                "budget": round(budget, 2),
                "actual_spent": round(actual_spent, 2),
                "remaining_budget": round(remaining_budget, 2),
                "utilization_pct": round(utilization_pct, 1),
                "expected_daily_budget": round(expected_daily_budget, 2),
                "actual_daily_rate": round(actual_daily_rate, 2),
                "estimated_total": round(estimated_total, 2),
                "safe_daily_allowance": round(safe_daily_allowance, 2),
                "health": health,
            }
        )

    return projections


def generate_smart_insights(
    trips: list[dict[str, Any]],
    expenses: list[dict[str, Any]],
    currency_code: str = "INR",
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Produce statistical summaries, anomalies, projections, and recommendations."""
    expenses_df = expenses_to_dataframe(expenses)
    anomalies = detect_anomalies_iqr(expenses_df)
    trip_projections = analyze_trip_projections(trips, expenses_df, reference_date)

    if expenses_df.empty:
        return {
            "has_data": False,
            "summary_metrics": {},
            "anomalies": anomalies,
            "trip_projections": trip_projections,
            "insight_cards": [],
        }

    category_df = aggregate_by_category(expenses_df)
    payment_df = aggregate_by_payment_method(expenses_df)

    highest_row = category_df.iloc[0]
    lowest_row = category_df.iloc[-1]

    amounts = expenses_df["amount"].astype(float)
    total_spent = float(amounts.sum())
    distinct_days = max(1, int(expenses_df["expense_date"].nunique()))
    avg_daily_spending = total_spent / distinct_days
    avg_expense_amount = float(amounts.mean())
    median_expense_amount = float(amounts.median())
    std_expense_amount = float(amounts.std(ddof=0)) if len(amounts) > 1 else 0.0

    max_idx = amounts.idxmax()
    max_tx_row = expenses_df.loc[max_idx]
    most_expensive_tx = {
        "expense_id": int(max_tx_row["expense_id"]),
        "expense_title": str(max_tx_row["expense_title"]),
        "amount": round(float(max_tx_row["amount"]), 2),
        "category": str(max_tx_row["category"]),
        "trip_name": str(max_tx_row.get("trip_name", "")),
        "expense_date": str(max_tx_row["expense_date"]),
    }

    df_dates = expenses_df.dropna(subset=["expense_dt"]).copy()
    if not df_dates.empty:
        is_weekend = df_dates["expense_dt"].dt.day_of_week >= 5
        weekend_sum = float(df_dates.loc[is_weekend, "amount"].sum())
        weekday_sum = float(df_dates.loc[~is_weekend, "amount"].sum())
        weekend_share_pct = round((weekend_sum / total_spent) * 100.0, 1) if total_spent > 0 else 0.0
        weekday_share_pct = round((weekday_sum / total_spent) * 100.0, 1) if total_spent > 0 else 0.0
    else:
        weekend_share_pct = 0.0
        weekday_share_pct = 0.0

    top_payment = payment_df.iloc[0] if not payment_df.empty else None

    summary_metrics = {
        "total_spent": round(total_spent, 2),
        "distinct_spending_days": distinct_days,
        "highest_category": str(highest_row["category"]),
        "highest_category_amount": round(float(highest_row["amount"]), 2),
        "highest_category_pct": round(float(highest_row["percentage"]), 1),
        "lowest_category": str(lowest_row["category"]),
        "lowest_category_amount": round(float(lowest_row["amount"]), 2),
        "lowest_category_pct": round(float(lowest_row["percentage"]), 1),
        "avg_daily_spending": round(avg_daily_spending, 2),
        "avg_expense_amount": round(avg_expense_amount, 2),
        "median_expense_amount": round(median_expense_amount, 2),
        "std_expense_amount": round(std_expense_amount, 2),
        "most_expensive_tx": most_expensive_tx,
        "top_payment_method": str(top_payment["payment_method"]) if top_payment is not None else "N/A",
        "top_payment_pct": round(float(top_payment["percentage"]), 1) if top_payment is not None else 0.0,
        "weekend_share_pct": weekend_share_pct,
        "weekday_share_pct": weekday_share_pct,
    }

    cards: list[dict[str, str]] = []

    # 1. Budget overspending & sufficiency cards
    exceeded_trips = [p for p in trip_projections if p["health"] == "exceeded"]
    at_risk_trips = [p for p in trip_projections if p["health"] == "at_risk"]

    for proj in exceeded_trips:
        overspend = abs(proj["remaining_budget"])
        cards.append(
            {
                "title": f"Budget Exceeded: {proj['trip_name']}",
                "category_tag": "Budget Alert",
                "severity": "critical",
                "metric_highlight": f"+{format_currency(overspend, currency_code)} over budget ({proj['utilization_pct']:.1f}%)",
                "summary": (
                    f"Actual spending of {format_currency(proj['actual_spent'], currency_code)} "
                    f"has surpassed the planned {format_currency(proj['budget'], currency_code)} budget."
                ),
                "recommendation": (
                    "Review non-essential discretionary transactions on this trip and reallocate "
                    "contingency funds or adjust future category caps."
                ),
            }
        )

    for proj in at_risk_trips:
        if proj["status"] == "Ongoing" and proj["estimated_total"] > proj["budget"]:
            projected_over = proj["estimated_total"] - proj["budget"]
            cards.append(
                {
                    "title": f"Projected Overspend: {proj['trip_name']}",
                    "category_tag": "Run-Rate Forecast",
                    "severity": "warning",
                    "metric_highlight": f"Est. Total {format_currency(proj['estimated_total'], currency_code)}",
                    "summary": (
                        f"Your current pace of {format_currency(proj['actual_daily_rate'], currency_code)}/day "
                        f"exceeds the planned {format_currency(proj['expected_daily_budget'], currency_code)}/day, "
                        f"putting the trip on track to exceed budget by {format_currency(projected_over, currency_code)}."
                    ),
                    "recommendation": (
                        f"Cap remaining daily spending to {format_currency(max(0.0, proj['safe_daily_allowance']), currency_code)}/day "
                        f"over the next {proj['remaining_days']} day(s) so your remaining budget remains sufficient."
                    ),
                }
            )
        else:
            cards.append(
                {
                    "title": f"High Budget Utilization: {proj['trip_name']}",
                    "category_tag": "Budget Watch",
                    "severity": "warning",
                    "metric_highlight": f"{proj['utilization_pct']:.1f}% used",
                    "summary": (
                        f"Only {format_currency(proj['remaining_budget'], currency_code)} remains "
                        f"out of {format_currency(proj['budget'], currency_code)}."
                    ),
                    "recommendation": (
                        "Prioritize essential transit and meals for the remainder of this trip "
                        "to avoid crossing the 100% budget ceiling."
                    ),
                }
            )

    if not exceeded_trips and not at_risk_trips and trip_projections:
        total_budget = sum(p["budget"] for p in trip_projections)
        total_rem = total_budget - total_spent
        cards.append(
            {
                "title": "Portfolio Budgets Are Healthy",
                "category_tag": "Budget Health",
                "severity": "success",
                "metric_highlight": f"{format_currency(total_rem, currency_code)} remaining",
                "summary": (
                    f"All {len(trip_projections)} tracked trip(s) are currently operating within planned budget ceilings."
                ),
                "recommendation": (
                    "Maintain your current daily spend discipline and consider earmarking surplus "
                    "budget as an emergency reserve."
                ),
            }
        )

    # 2. Dominant Category Concentration Insight
    top_share = summary_metrics["highest_category_pct"]
    if top_share >= 40.0:
        suggested_trim = round(summary_metrics["highest_category_amount"] * 0.15, 2)
        cards.append(
            {
                "title": f"High Concentration in {summary_metrics['highest_category']}",
                "category_tag": "Category Driver",
                "severity": "warning",
                "metric_highlight": f"{top_share:.1f}% of total spend",
                "summary": (
                    f"{summary_metrics['highest_category']} accounts for "
                    f"{format_currency(summary_metrics['highest_category_amount'], currency_code)}, "
                    f"significantly outweighing {summary_metrics['lowest_category']} ({summary_metrics['lowest_category_pct']:.1f}%)."
                ),
                "recommendation": (
                    f"Reducing {summary_metrics['highest_category']} costs by 15% on upcoming trips "
                    f"(booking earlier or comparing options) would save ~{format_currency(suggested_trim, currency_code)}."
                ),
            }
        )
    else:
        cards.append(
            {
                "title": f"Top Spending Category: {summary_metrics['highest_category']}",
                "category_tag": "Category Breakdown",
                "severity": "info",
                "metric_highlight": f"{format_currency(summary_metrics['highest_category_amount'], currency_code)} ({top_share:.1f}%)",
                "summary": (
                    f"Spending is moderately balanced across categories, led by {summary_metrics['highest_category']} "
                    f"and lowest in {summary_metrics['lowest_category']} ({summary_metrics['lowest_category_pct']:.1f}%)."
                ),
                "recommendation": (
                    "Continue tracking receipts across all categories to preserve balanced trip allocations."
                ),
            }
        )

    # 3. IQR Statistical Anomaly Detection Card
    if anomalies["sufficient_data"] and anomalies["outliers"]:
        top_outlier = anomalies["outliers"][0]
        count = len(anomalies["outliers"])
        cards.append(
            {
                "title": f"{count} Statistical Spending Outlier(s) Detected (IQR)",
                "category_tag": "Anomaly Detection",
                "severity": "critical" if count >= 2 else "warning",
                "metric_highlight": f"Threshold > {format_currency(anomalies['upper_bound'], currency_code)}",
                "summary": (
                    f"Using IQR bounds (Q1={format_currency(anomalies['q1'], currency_code)}, "
                    f"Q3={format_currency(anomalies['q3'], currency_code)}), the largest outlier is "
                    f"'{top_outlier['expense_title']}' at {format_currency(top_outlier['amount'], currency_code)} "
                    f"in {top_outlier['category']}."
                ),
                "recommendation": (
                    "Verify whether these high-ticket transactions are one-off anchor bookings (e.g., flights/hotels) "
                    "or discretionary spikes that warrant stricter approval thresholds."
                ),
            }
        )
    elif anomalies["sufficient_data"]:
        cards.append(
            {
                "title": "No Statistical Expense Anomalies Detected",
                "category_tag": "Anomaly Detection",
                "severity": "success",
                "metric_highlight": f"IQR Upper Fence: {format_currency(anomalies['upper_bound'], currency_code)}",
                "summary": (
                    f"All transactions fall within normal IQR bounds around your median transaction of "
                    f"{format_currency(anomalies['median'], currency_code)}."
                ),
                "recommendation": (
                    "Transaction sizes are consistent without unexpected high-value spikes."
                ),
            }
        )

    # 4. Spending Pattern & Payment Behavior Card
    cards.append(
        {
            "title": "Spending Cadence & Payment Behavior",
            "category_tag": "Pattern Analysis",
            "severity": "info",
            "metric_highlight": f"{format_currency(avg_daily_spending, currency_code)} / active day",
            "summary": (
                f"Average transaction is {format_currency(avg_expense_amount, currency_code)} "
                f"(median {format_currency(median_expense_amount, currency_code)}). "
                f"{weekday_share_pct:.1f}% of spend occurs on weekdays vs {weekend_share_pct:.1f}% on weekends, "
                f"with {summary_metrics['top_payment_method']} handling {summary_metrics['top_payment_pct']:.1f}% of total volume."
            ),
            "recommendation": (
                "If weekend spend share climbs above 40%, pre-booking weekend dining and tours "
                "can smooth out peak-day surcharges."
            ),
        }
    )

    return {
        "has_data": True,
        "summary_metrics": summary_metrics,
        "anomalies": anomalies,
        "trip_projections": trip_projections,
        "insight_cards": cards,
    }
