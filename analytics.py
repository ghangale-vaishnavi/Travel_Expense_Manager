"""Data processing and interactive Plotly visualization builders."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from utils import format_currency, get_currency_symbol

CHART_PALETTE: list[str] = [
    "#8B5CF6",  # Vibrant Purple
    "#38BDF8",  # Sky Cyan
    "#6366F1",  # Indigo
    "#2DD4BF",  # Teal
    "#F472B6",  # Rose Pink
    "#FBBF24",  # Amber Gold
    "#FB7185",  # Coral Red
]

CATEGORY_COLORS: dict[str, str] = {
    "Transportation": "#38BDF8",
    "Accommodation": "#8B5CF6",
    "Food and Dining": "#F472B6",
    "Shopping": "#FBBF24",
    "Entertainment": "#2DD4BF",
    "Medical": "#FB7185",
    "Other": "#94A3B8",
}

PLOT_BG = "rgba(0,0,0,0)"
PAPER_BG = "rgba(0,0,0,0)"
GRID_COLOR = "rgba(148, 163, 184, 0.12)"
TEXT_COLOR = "#CBD5E1"
TITLE_COLOR = "#F8FAFC"


def trips_to_dataframe(trips: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert a list of trip dictionaries into a typed Pandas DataFrame."""
    columns = [
        "trip_id",
        "trip_name",
        "destination",
        "start_date",
        "end_date",
        "budget",
        "description",
        "status",
        "created_at",
        "total_expenses",
        "expense_count",
        "remaining_budget",
        "utilization_pct",
    ]
    if not trips:
        return pd.DataFrame(columns=columns)
    df = pd.DataFrame(trips)
    for col in ("budget", "total_expenses", "remaining_budget", "utilization_pct"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return df


def expenses_to_dataframe(expenses: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert a list of expense dictionaries into a typed Pandas DataFrame."""
    columns = [
        "expense_id",
        "trip_id",
        "expense_date",
        "expense_title",
        "amount",
        "category",
        "payment_method",
        "description",
        "created_at",
        "trip_name",
        "destination",
        "trip_status",
        "trip_budget",
    ]
    if not expenses:
        return pd.DataFrame(columns=columns)
    df = pd.DataFrame(expenses)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["expense_dt"] = pd.to_datetime(df["expense_date"], errors="coerce")
    return df


def compute_overview_kpis(
    trips: list[dict[str, Any]], expenses: list[dict[str, Any]]
) -> dict[str, Any]:
    """Calculate core dashboard KPI metrics from trip and expense records."""
    total_trips = len(trips)
    total_budget = float(sum(float(t.get("budget", 0.0)) for t in trips))
    total_expenses = float(sum(float(e.get("amount", 0.0)) for e in expenses))
    remaining_budget = round(total_budget - total_expenses, 2)
    avg_expense_per_trip = (
        round(total_expenses / total_trips, 2) if total_trips > 0 else 0.0
    )
    budget_utilization_pct = (
        round((total_expenses / total_budget) * 100.0, 1) if total_budget > 0 else 0.0
    )
    total_transactions = len(expenses)
    avg_transaction = (
        round(total_expenses / total_transactions, 2)
        if total_transactions > 0
        else 0.0
    )
    return {
        "total_expenses": round(total_expenses, 2),
        "total_budget": round(total_budget, 2),
        "remaining_budget": remaining_budget,
        "total_trips": total_trips,
        "avg_expense_per_trip": avg_expense_per_trip,
        "budget_utilization_pct": budget_utilization_pct,
        "total_transactions": total_transactions,
        "avg_transaction": avg_transaction,
    }


def aggregate_by_category(expenses_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate expense amounts, counts, and percentage share by category."""
    if expenses_df.empty:
        return pd.DataFrame(columns=["category", "amount", "count", "percentage"])
    grouped = (
        expenses_df.groupby("category", as_index=False)
        .agg(amount=("amount", "sum"), count=("amount", "count"))
        .sort_values("amount", ascending=False)
    )
    total = float(grouped["amount"].sum())
    grouped["percentage"] = (
        np.round((grouped["amount"] / total) * 100.0, 2) if total > 0 else 0.0
    )
    grouped["amount"] = grouped["amount"].round(2)
    return grouped.reset_index(drop=True)


def aggregate_by_month(expenses_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate expenses chronologically by year-month."""
    if expenses_df.empty:
        return pd.DataFrame(columns=["month_key", "month_label", "amount", "count"])
    df = expenses_df.dropna(subset=["expense_dt"]).copy()
    if df.empty:
        return pd.DataFrame(columns=["month_key", "month_label", "amount", "count"])
    df["month_key"] = df["expense_dt"].dt.strftime("%Y-%m")
    df["month_label"] = df["expense_dt"].dt.strftime("%b %Y")
    grouped = (
        df.groupby(["month_key", "month_label"], as_index=False)
        .agg(amount=("amount", "sum"), count=("amount", "count"))
        .sort_values("month_key")
    )
    grouped["amount"] = grouped["amount"].round(2)
    return grouped.reset_index(drop=True)


def aggregate_by_day(expenses_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily and cumulative spending over time."""
    if expenses_df.empty:
        return pd.DataFrame(
            columns=["expense_date", "amount", "cumulative_amount", "count"]
        )
    df = expenses_df.dropna(subset=["expense_dt"]).copy()
    if df.empty:
        return pd.DataFrame(
            columns=["expense_date", "amount", "cumulative_amount", "count"]
        )
    grouped = (
        df.groupby("expense_date", as_index=False)
        .agg(amount=("amount", "sum"), count=("amount", "count"))
        .sort_values("expense_date")
    )
    grouped["amount"] = grouped["amount"].round(2)
    grouped["cumulative_amount"] = grouped["amount"].cumsum().round(2)
    return grouped.reset_index(drop=True)


def aggregate_by_payment_method(expenses_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate spending totals and transaction counts by payment method."""
    if expenses_df.empty:
        return pd.DataFrame(
            columns=["payment_method", "amount", "count", "percentage"]
        )
    grouped = (
        expenses_df.groupby("payment_method", as_index=False)
        .agg(amount=("amount", "sum"), count=("amount", "count"))
        .sort_values("amount", ascending=False)
    )
    total = float(grouped["amount"].sum())
    grouped["percentage"] = (
        np.round((grouped["amount"] / total) * 100.0, 2) if total > 0 else 0.0
    )
    grouped["amount"] = grouped["amount"].round(2)
    return grouped.reset_index(drop=True)


def aggregate_trip_comparison(
    trips: list[dict[str, Any]], expenses_df: pd.DataFrame
) -> pd.DataFrame:
    """Build per-trip comparison of planned budget vs filtered actual expenses."""
    if not trips:
        return pd.DataFrame(
            columns=[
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
        )
    spent_map: dict[int, tuple[float, int]] = {}
    if not expenses_df.empty:
        grouped = expenses_df.groupby("trip_id", as_index=False).agg(
            actual_spent=("amount", "sum"), tx_count=("amount", "count")
        )
        for _, row in grouped.iterrows():
            spent_map[int(row["trip_id"])] = (
                round(float(row["actual_spent"]), 2),
                int(row["tx_count"]),
            )

    rows = []
    for t in trips:
        tid = int(t["trip_id"])
        budget = round(float(t["budget"]), 2)
        actual_spent, tx_count = spent_map.get(tid, (0.0, 0))
        remaining = round(budget - actual_spent, 2)
        util_pct = round((actual_spent / budget) * 100.0, 1) if budget > 0 else 0.0
        rows.append(
            {
                "trip_id": tid,
                "trip_name": t["trip_name"],
                "destination": t["destination"],
                "status": t["status"],
                "budget": budget,
                "actual_spent": actual_spent,
                "remaining_budget": remaining,
                "utilization_pct": util_pct,
                "tx_count": tx_count,
            }
        )
    return pd.DataFrame(rows)


def _apply_base_layout(
    fig: go.Figure,
    title: str = "",
    height: int = 360,
    show_legend: bool = True,
) -> go.Figure:
    """Apply consistent dark navy & purple SaaS styling to a Plotly figure."""
    fig.update_layout(
        title={
            "text": title,
            "font": {"size": 15, "color": TITLE_COLOR, "family": "Inter, sans-serif"},
            "x": 0.0,
            "xanchor": "left",
        }
        if title
        else None,
        height=height,
        margin={"l": 18, "r": 18, "t": 44 if title else 20, "b": 22},
        paper_bgcolor=PAPER_BG,
        plot_bgcolor=PLOT_BG,
        font={"color": TEXT_COLOR, "family": "Inter, sans-serif", "size": 12},
        showlegend=show_legend,
        legend={
            "bgcolor": "rgba(17, 24, 45, 0.45)",
            "bordercolor": "rgba(139, 92, 246, 0.2)",
            "borderwidth": 1,
            "font": {"color": "#E2E8F0", "size": 11},
        },
        hoverlabel={
            "bgcolor": "#131B33",
            "bordercolor": "#8B5CF6",
            "font": {"color": "#F8FAFC", "size": 12},
        },
    )
    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        linecolor="rgba(148, 163, 184, 0.2)",
        tickfont={"color": "#94A3B8", "size": 11},
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=GRID_COLOR,
        zeroline=False,
        linecolor="rgba(148, 163, 184, 0.2)",
        tickfont={"color": "#94A3B8", "size": 11},
    )
    return fig


def build_category_donut_chart(
    category_df: pd.DataFrame, currency_code: str = "INR", height: int = 360
) -> go.Figure:
    """Build an interactive donut chart of expenses by category."""
    symbol = get_currency_symbol(currency_code)
    colors = [CATEGORY_COLORS.get(c, "#8B5CF6") for c in category_df["category"]]
    formatted_amounts = [
        format_currency(val, currency_code) for val in category_df["amount"]
    ]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=category_df["category"],
                values=category_df["amount"],
                hole=0.62,
                marker={
                    "colors": colors,
                    "line": {"color": "#0B1021", "width": 2},
                },
                textinfo="percent",
                textfont={"color": "#F8FAFC", "size": 12},
                customdata=list(zip(formatted_amounts, category_df["count"])),
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "Spent: %{customdata[0]}<br>"
                    "Share: %{percent}<br>"
                    "Transactions: %{customdata[1]}<extra></extra>"
                ),
            )
        ]
    )
    total_spent = float(category_df["amount"].sum()) if not category_df.empty else 0.0
    fig.add_annotation(
        text=f"<b>{format_currency(total_spent, currency_code, compact=True)}</b><br><span style='font-size:11px;color:#94A3B8'>Total</span>",
        x=0.5,
        y=0.5,
        font={"size": 15, "color": "#F8FAFC"},
        showarrow=False,
    )
    _apply_base_layout(fig, height=height, show_legend=True)
    fig.update_layout(
        legend={
            "orientation": "h",
            "yanchor": "top",
            "y": -0.06,
            "xanchor": "center",
            "x": 0.5,
        }
    )
    _ = symbol
    return fig


def build_monthly_bar_chart(
    monthly_df: pd.DataFrame, currency_code: str = "INR", height: int = 350
) -> go.Figure:
    """Build a monthly expense comparison bar chart."""
    formatted_vals = [
        format_currency(val, currency_code) for val in monthly_df["amount"]
    ]
    fig = go.Figure(
        data=[
            go.Bar(
                x=monthly_df["month_label"],
                y=monthly_df["amount"],
                marker={
                    "color": monthly_df["amount"],
                    "colorscale": [[0, "#4F46E5"], [0.5, "#7C3AED"], [1, "#38BDF8"]],
                    "line": {"color": "rgba(167, 139, 250, 0.5)", "width": 1},
                },
                customdata=list(zip(formatted_vals, monthly_df["count"])),
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "Total Spent: %{customdata[0]}<br>"
                    "Transactions: %{customdata[1]}<extra></extra>"
                ),
            )
        ]
    )
    symbol = get_currency_symbol(currency_code)
    _apply_base_layout(fig, height=height, show_legend=False)
    fig.update_yaxes(tickprefix=symbol)
    fig.update_layout(bargap=0.35)
    return fig


def build_daily_trend_chart(
    daily_df: pd.DataFrame,
    currency_code: str = "INR",
    show_cumulative: bool = False,
    height: int = 350,
) -> go.Figure:
    """Build an interactive daily or cumulative spending area-line chart."""
    y_col = "cumulative_amount" if show_cumulative else "amount"
    series_name = "Cumulative Spend" if show_cumulative else "Daily Spend"
    line_color = "#38BDF8" if show_cumulative else "#8B5CF6"
    fill_color = (
        "rgba(56, 189, 248, 0.16)"
        if show_cumulative
        else "rgba(139, 92, 246, 0.18)"
    )

    formatted_vals = [format_currency(val, currency_code) for val in daily_df[y_col]]
    fig = go.Figure(
        data=[
            go.Scatter(
                x=daily_df["expense_date"],
                y=daily_df[y_col],
                mode="lines+markers",
                name=series_name,
                line={"color": line_color, "width": 2.8, "shape": "spline"},
                marker={
                    "size": 7,
                    "color": "#F8FAFC",
                    "line": {"color": line_color, "width": 2},
                },
                fill="tozeroy",
                fillcolor=fill_color,
                customdata=list(zip(formatted_vals, daily_df["count"])),
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    f"{series_name}: " + "%{customdata[0]}<br>"
                    "Transactions that day: %{customdata[1]}<extra></extra>"
                ),
            )
        ]
    )
    symbol = get_currency_symbol(currency_code)
    _apply_base_layout(fig, height=height, show_legend=False)
    fig.update_yaxes(tickprefix=symbol)
    return fig


def build_trip_comparison_chart(
    trip_comp_df: pd.DataFrame, currency_code: str = "INR", height: int = 360
) -> go.Figure:
    """Build a horizontal bar chart comparing total expenses across trips."""
    df_sorted = trip_comp_df.sort_values("actual_spent", ascending=True)
    formatted_vals = [
        format_currency(val, currency_code) for val in df_sorted["actual_spent"]
    ]
    fig = go.Figure(
        data=[
            go.Bar(
                y=df_sorted["trip_name"],
                x=df_sorted["actual_spent"],
                orientation="h",
                marker={
                    "color": "#8B5CF6",
                    "line": {"color": "#C4B5FD", "width": 1},
                },
                customdata=list(
                    zip(formatted_vals, df_sorted["destination"], df_sorted["tx_count"])
                ),
                hovertemplate=(
                    "<b>%{y}</b> (%{customdata[1]})<br>"
                    "Total Spent: %{customdata[0]}<br>"
                    "Transactions: %{customdata[2]}<extra></extra>"
                ),
            )
        ]
    )
    symbol = get_currency_symbol(currency_code)
    _apply_base_layout(fig, height=height, show_legend=False)
    fig.update_xaxes(showgrid=True, gridcolor=GRID_COLOR, tickprefix=symbol)
    fig.update_yaxes(showgrid=False)
    return fig


def build_budget_vs_actual_chart(
    trip_comp_df: pd.DataFrame, currency_code: str = "INR", height: int = 360
) -> go.Figure:
    """Build a grouped bar chart comparing planned budget vs actual spending."""
    budget_fmt = [format_currency(v, currency_code) for v in trip_comp_df["budget"]]
    actual_fmt = [
        format_currency(v, currency_code) for v in trip_comp_df["actual_spent"]
    ]

    fig = go.Figure(
        data=[
            go.Bar(
                name="Planned Budget",
                x=trip_comp_df["trip_name"],
                y=trip_comp_df["budget"],
                marker={"color": "rgba(56, 189, 248, 0.78)"},
                customdata=budget_fmt,
                hovertemplate="<b>%{x}</b><br>Planned Budget: %{customdata}<extra></extra>",
            ),
            go.Bar(
                name="Actual Spent",
                x=trip_comp_df["trip_name"],
                y=trip_comp_df["actual_spent"],
                marker={"color": "#8B5CF6"},
                customdata=list(zip(actual_fmt, trip_comp_df["utilization_pct"])),
                hovertemplate=(
                    "<b>%{x}</b><br>"
                    "Actual Spent: %{customdata[0]}<br>"
                    "Utilization: %{customdata[1]}%<extra></extra>"
                ),
            ),
        ]
    )
    symbol = get_currency_symbol(currency_code)
    _apply_base_layout(fig, height=height, show_legend=True)
    fig.update_layout(
        barmode="group",
        bargap=0.28,
        legend={"orientation": "h", "y": 1.12, "x": 0.0},
    )
    fig.update_yaxes(tickprefix=symbol)
    return fig


def build_payment_method_chart(
    payment_df: pd.DataFrame, currency_code: str = "INR", height: int = 360
) -> go.Figure:
    """Build a horizontal bar chart showing travel expenses by payment method."""
    df_sorted = payment_df.sort_values("amount", ascending=True)
    formatted_vals = [
        format_currency(val, currency_code) for val in df_sorted["amount"]
    ]
    colors = [
        CHART_PALETTE[idx % len(CHART_PALETTE)] for idx in range(len(df_sorted))
    ]
    fig = go.Figure(
        data=[
            go.Bar(
                y=df_sorted["payment_method"],
                x=df_sorted["amount"],
                orientation="h",
                marker={"color": colors},
                customdata=list(
                    zip(formatted_vals, df_sorted["percentage"], df_sorted["count"])
                ),
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    "Amount: %{customdata[0]}<br>"
                    "Share: %{customdata[1]:.1f}%<br>"
                    "Transactions: %{customdata[2]}<extra></extra>"
                ),
            )
        ]
    )
    symbol = get_currency_symbol(currency_code)
    _apply_base_layout(fig, height=height, show_legend=False)
    fig.update_xaxes(showgrid=True, gridcolor=GRID_COLOR, tickprefix=symbol)
    fig.update_yaxes(showgrid=False)
    return fig
