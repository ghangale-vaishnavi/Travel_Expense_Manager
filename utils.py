"""Formatting, currency conversion display, and export utilities."""

from __future__ import annotations

import io
from datetime import date, datetime
from typing import Any

import pandas as pd

APP_VERSION = "1.0.0"
APP_NAME = "VoyageLedger"
APP_SUBTITLE = "Smart Travel Expense Manager"

CURRENCY_CONFIG: dict[str, dict[str, str]] = {
    "INR": {"symbol": "₹", "name": "Indian Rupee (INR)", "code": "INR"},
    "USD": {"symbol": "$", "name": "US Dollar (USD)", "code": "USD"},
    "EUR": {"symbol": "€", "name": "Euro (EUR)", "code": "EUR"},
    "GBP": {"symbol": "£", "name": "British Pound (GBP)", "code": "GBP"},
    "JPY": {"symbol": "¥", "name": "Japanese Yen (JPY)", "code": "JPY"},
    "AUD": {"symbol": "A$", "name": "Australian Dollar (AUD)", "code": "AUD"},
    "CAD": {"symbol": "C$", "name": "Canadian Dollar (CAD)", "code": "CAD"},
    "SGD": {"symbol": "S$", "name": "Singapore Dollar (SGD)", "code": "SGD"},
}

DATE_FORMAT_OPTIONS: dict[str, str] = {
    "%d %b %Y": "30 Nov 2026 (DD MMM YYYY)",
    "%Y-%m-%d": "2026-11-30 (YYYY-MM-DD)",
    "%d/%m/%Y": "30/11/2026 (DD/MM/YYYY)",
    "%m/%d/%Y": "11/30/2026 (MM/DD/YYYY)",
}


def get_currency_symbol(currency_code: str = "INR") -> str:
    """Return the display symbol for a currency code."""
    return CURRENCY_CONFIG.get(currency_code, CURRENCY_CONFIG["INR"])["symbol"]


def _format_indian_number(value: float, decimals: int = 2) -> str:
    """Format a positive number using the Indian numbering system (12,34,567.89)."""
    formatted = f"{value:.{decimals}f}"
    if "." in formatted:
        int_part, dec_part = formatted.split(".")
        dec_suffix = f".{dec_part}"
    else:
        int_part, dec_suffix = formatted, ""

    if len(int_part) <= 3:
        return f"{int_part}{dec_suffix}"

    last_three = int_part[-3:]
    remaining = int_part[:-3]
    groups = []
    while len(remaining) > 2:
        groups.append(remaining[-2:])
        remaining = remaining[:-2]
    if remaining:
        groups.append(remaining)
    groups.reverse()
    return f"{','.join(groups)},{last_three}{dec_suffix}"


def format_currency(
    amount: float | int,
    currency_code: str = "INR",
    decimals: int = 2,
    compact: bool = False,
) -> str:
    """Format numeric amounts with currency symbol and locale-aware grouping."""
    try:
        numeric = float(amount)
    except (TypeError, ValueError):
        numeric = 0.0

    sign = "-" if numeric < 0 else ""
    abs_val = abs(numeric)
    symbol = get_currency_symbol(currency_code)

    if currency_code == "JPY" and decimals == 2:
        decimals = 0

    if compact:
        if currency_code == "INR":
            if abs_val >= 10_000_000:
                return f"{sign}{symbol}{abs_val / 10_000_000:.2f} Cr"
            if abs_val >= 100_000:
                return f"{sign}{symbol}{abs_val / 100_000:.2f} L"
        else:
            if abs_val >= 1_000_000:
                return f"{sign}{symbol}{abs_val / 1_000_000:.2f}M"
            if abs_val >= 10_000:
                return f"{sign}{symbol}{abs_val / 1_000:.1f}K"

    if currency_code == "INR":
        grouped = _format_indian_number(abs_val, decimals=decimals)
    else:
        grouped = f"{abs_val:,.{decimals}f}"

    return f"{sign}{symbol}{grouped}"


def format_date_display(
    value: str | date | datetime | None, date_format: str = "%d %b %Y"
) -> str:
    """Format an ISO date string or date object using the user's preferred format."""
    if value is None or value == "":
        return "—"
    if isinstance(value, datetime):
        dt = value.date()
    elif isinstance(value, date):
        dt = value
    else:
        try:
            dt = date.fromisoformat(str(value).strip()[:10])
        except ValueError:
            return str(value)
    fmt = date_format if date_format in DATE_FORMAT_OPTIONS else "%d %b %Y"
    return dt.strftime(fmt)


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes with BOM for clean Excel opening."""
    return df.to_csv(index=False).encode("utf-8-sig")


def build_excel_report_bytes(
    summary_rows: list[dict[str, Any]],
    report_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
    category_df: pd.DataFrame,
    report_title: str = "Travel Expense Report",
) -> bytes:
    """Create a multi-sheet styled Excel workbook in memory and return bytes."""
    from openpyxl.styles import Alignment, Font, PatternFill

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_df = pd.DataFrame(summary_rows)
        summary_df.to_excel(writer, sheet_name="Executive Summary", index=False, startrow=2)
        report_df.to_excel(writer, sheet_name="Report View", index=False)
        category_df.to_excel(writer, sheet_name="Category Totals", index=False)
        transactions_df.to_excel(writer, sheet_name="Transactions", index=False)

        workbook = writer.book
        header_fill = PatternFill(start_color="1E1B4B", end_color="1E1B4B", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        title_font = Font(name="Calibri", size=14, bold=True, color="312E81")

        summary_ws = writer.sheets["Executive Summary"]
        summary_ws["A1"] = report_title
        summary_ws["A1"].font = title_font

        for sheet_name in writer.sheets:
            ws = writer.sheets[sheet_name]
            header_row_idx = 3 if sheet_name == "Executive Summary" else 1
            for cell in ws[header_row_idx]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="left", vertical="center")

            for column_cells in ws.columns:
                max_len = 0
                col_letter = column_cells[0].column_letter
                for cell in column_cells:
                    val = str(cell.value or "")
                    if len(val) > max_len:
                        max_len = len(val)
                ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 42)

    buffer.seek(0)
    return buffer.getvalue()
