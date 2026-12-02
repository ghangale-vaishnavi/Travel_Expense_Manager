"""SQLite database management, schema initialization, validation, and CRUD operations."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "travel_expenses.db"

TRIP_STATUSES: tuple[str, ...] = ("Planned", "Ongoing", "Completed")

EXPENSE_CATEGORIES: tuple[str, ...] = (
    "Transportation",
    "Accommodation",
    "Food and Dining",
    "Shopping",
    "Entertainment",
    "Medical",
    "Other",
)

PAYMENT_METHODS: tuple[str, ...] = (
    "Cash",
    "UPI",
    "Debit Card",
    "Credit Card",
    "Online Payment",
)

DEFAULT_SETTINGS: dict[str, str] = {
    "currency": "INR",
    "date_format": "%d %b %Y",
    "traveler_name": "Alex Mercer",
    "traveler_role": "Travel Finance Workspace",
}


class DatabaseError(Exception):
    """Raised when a database operation fails unexpectedly."""


def resolve_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve the SQLite database file path and ensure its parent exists."""
    path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_connection(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Provide a transactional SQLite connection with foreign keys enabled."""
    path = resolve_db_path(db_path)
    conn = sqlite3.connect(str(path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        raise DatabaseError(f"Database operation failed: {exc}") from exc
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str | None = None) -> None:
    """Create database tables, indexes, and default settings if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS trips (
                trip_id INTEGER PRIMARY KEY AUTOINCREMENT,
                trip_name TEXT NOT NULL,
                destination TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                budget REAL NOT NULL CHECK (budget >= 0),
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL CHECK (status IN ('Planned', 'Ongoing', 'Completed')),
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS expenses (
                expense_id INTEGER PRIMARY KEY AUTOINCREMENT,
                trip_id INTEGER NOT NULL,
                expense_date TEXT NOT NULL,
                expense_title TEXT NOT NULL,
                amount REAL NOT NULL CHECK (amount > 0),
                category TEXT NOT NULL CHECK (
                    category IN (
                        'Transportation',
                        'Accommodation',
                        'Food and Dining',
                        'Shopping',
                        'Entertainment',
                        'Medical',
                        'Other'
                    )
                ),
                payment_method TEXT NOT NULL CHECK (
                    payment_method IN (
                        'Cash',
                        'UPI',
                        'Debit Card',
                        'Credit Card',
                        'Online Payment'
                    )
                ),
                description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (trip_id) REFERENCES trips (trip_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_expenses_trip_id ON expenses (trip_id);
            CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses (expense_date);
            CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses (category);
            """
        )
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?);",
                (key, value),
            )


def _normalize_date(value: str | date | datetime, field_name: str) -> str:
    """Validate and normalize a date value to ISO YYYY-MM-DD format."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        cleaned = value.strip()
        try:
            return date.fromisoformat(cleaned).isoformat()
        except ValueError as exc:
            raise ValueError(f"{field_name} must be a valid YYYY-MM-DD date.") from exc
    raise ValueError(f"{field_name} must be a valid date.")


def _validate_non_empty_text(value: str, field_name: str, max_length: int = 150) -> str:
    """Ensure required text inputs are non-empty and within length bounds."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required and cannot be empty.")
    cleaned = value.strip()
    if len(cleaned) > max_length:
        raise ValueError(f"{field_name} cannot exceed {max_length} characters.")
    return cleaned


def _validate_trip_inputs(
    trip_name: str,
    destination: str,
    start_date: str | date | datetime,
    end_date: str | date | datetime,
    budget: float | int,
    description: str,
    status: str,
) -> tuple[str, str, str, str, float, str, str]:
    """Validate all trip fields prior to insert or update."""
    clean_name = _validate_non_empty_text(trip_name, "Trip name", max_length=120)
    clean_dest = _validate_non_empty_text(destination, "Destination", max_length=120)
    clean_start = _normalize_date(start_date, "Departure date")
    clean_end = _normalize_date(end_date, "Return date")

    if clean_end < clean_start:
        raise ValueError("Return date cannot be earlier than departure date.")

    try:
        clean_budget = round(float(budget), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Estimated budget must be a valid number.") from exc

    if clean_budget < 0:
        raise ValueError("Estimated budget cannot be negative.")

    if status not in TRIP_STATUSES:
        raise ValueError(f"Trip status must be one of: {', '.join(TRIP_STATUSES)}.")

    clean_desc = (description or "").strip()
    return (
        clean_name,
        clean_dest,
        clean_start,
        clean_end,
        clean_budget,
        clean_desc,
        status,
    )


def _validate_expense_inputs(
    conn: sqlite3.Connection,
    trip_id: int,
    expense_date: str | date | datetime,
    expense_title: str,
    amount: float | int,
    category: str,
    payment_method: str,
    description: str,
) -> tuple[int, str, str, float, str, str, str]:
    """Validate all expense fields and verify the referenced trip exists."""
    try:
        clean_trip_id = int(trip_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("A valid associated trip must be selected.") from exc

    trip_exists = conn.execute(
        "SELECT 1 FROM trips WHERE trip_id = ?;", (clean_trip_id,)
    ).fetchone()
    if trip_exists is None:
        raise ValueError(f"Selected trip (ID {clean_trip_id}) does not exist.")

    clean_date = _normalize_date(expense_date, "Expense date")
    clean_title = _validate_non_empty_text(expense_title, "Expense title", max_length=140)

    try:
        clean_amount = round(float(amount), 2)
    except (TypeError, ValueError) as exc:
        raise ValueError("Expense amount must be a valid number.") from exc

    if clean_amount <= 0:
        raise ValueError("Expense amount must be greater than zero.")

    if category not in EXPENSE_CATEGORIES:
        raise ValueError(f"Category must be one of: {', '.join(EXPENSE_CATEGORIES)}.")

    if payment_method not in PAYMENT_METHODS:
        raise ValueError(
            f"Payment method must be one of: {', '.join(PAYMENT_METHODS)}."
        )

    clean_desc = (description or "").strip()
    return (
        clean_trip_id,
        clean_date,
        clean_title,
        clean_amount,
        category,
        payment_method,
        clean_desc,
    )


# ---------------------------------------------------------------------------
# Trip CRUD Operations
# ---------------------------------------------------------------------------


def create_trip(
    trip_name: str,
    destination: str,
    start_date: str | date | datetime,
    end_date: str | date | datetime,
    budget: float | int,
    description: str = "",
    status: str = "Planned",
    db_path: Path | str | None = None,
) -> int:
    """Insert a new trip record and return its generated trip_id."""
    validated = _validate_trip_inputs(
        trip_name, destination, start_date, end_date, budget, description, status
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO trips (
                trip_name, destination, start_date, end_date, budget, description, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            validated,
        )
        return int(cursor.lastrowid)


def _enrich_trip_row(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a trip SQL row with aggregated expense metrics into a dictionary."""
    data = dict(row)
    budget = float(data["budget"])
    total_expenses = float(data.get("total_expenses") or 0.0)
    data["budget"] = round(budget, 2)
    data["total_expenses"] = round(total_expenses, 2)
    data["expense_count"] = int(data.get("expense_count") or 0)
    data["remaining_budget"] = round(budget - total_expenses, 2)
    data["utilization_pct"] = (
        round((total_expenses / budget) * 100.0, 2) if budget > 0 else 0.0
    )
    return data


def get_all_trips(
    search_query: str = "",
    status_filter: str | None = None,
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Return trips enriched with spending totals, filtered by search and status."""
    query = """
        SELECT
            t.trip_id,
            t.trip_name,
            t.destination,
            t.start_date,
            t.end_date,
            t.budget,
            t.description,
            t.status,
            t.created_at,
            COALESCE(SUM(e.amount), 0.0) AS total_expenses,
            COUNT(e.expense_id) AS expense_count
        FROM trips t
        LEFT JOIN expenses e ON t.trip_id = e.trip_id
        WHERE 1 = 1
    """
    params: list[Any] = []

    if status_filter and status_filter != "All":
        query += " AND t.status = ?"
        params.append(status_filter)

    if search_query and search_query.strip():
        like_term = f"%{search_query.strip()}%"
        query += (
            " AND (t.trip_name LIKE ? OR t.destination LIKE ? OR t.description LIKE ?)"
        )
        params.extend([like_term, like_term, like_term])

    query += """
        GROUP BY t.trip_id
        ORDER BY t.start_date DESC, t.trip_id DESC;
    """

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_enrich_trip_row(row) for row in rows]


def get_trip_by_id(
    trip_id: int, db_path: Path | str | None = None
) -> dict[str, Any] | None:
    """Return a single trip enriched with spending totals, or None if not found."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                t.trip_id,
                t.trip_name,
                t.destination,
                t.start_date,
                t.end_date,
                t.budget,
                t.description,
                t.status,
                t.created_at,
                COALESCE(SUM(e.amount), 0.0) AS total_expenses,
                COUNT(e.expense_id) AS expense_count
            FROM trips t
            LEFT JOIN expenses e ON t.trip_id = e.trip_id
            WHERE t.trip_id = ?
            GROUP BY t.trip_id;
            """,
            (int(trip_id),),
        ).fetchone()
    return _enrich_trip_row(row) if row is not None else None


def update_trip(
    trip_id: int,
    trip_name: str,
    destination: str,
    start_date: str | date | datetime,
    end_date: str | date | datetime,
    budget: float | int,
    description: str = "",
    status: str = "Planned",
    db_path: Path | str | None = None,
) -> bool:
    """Update an existing trip record. Returns True if a record was updated."""
    validated = _validate_trip_inputs(
        trip_name, destination, start_date, end_date, budget, description, status
    )
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            UPDATE trips
            SET
                trip_name = ?,
                destination = ?,
                start_date = ?,
                end_date = ?,
                budget = ?,
                description = ?,
                status = ?
            WHERE trip_id = ?;
            """,
            (*validated, int(trip_id)),
        )
        return cursor.rowcount > 0


def delete_trip(trip_id: int, db_path: Path | str | None = None) -> bool:
    """Delete a trip and cascade-delete its linked expenses."""
    with get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM trips WHERE trip_id = ?;", (int(trip_id),))
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Expense CRUD Operations
# ---------------------------------------------------------------------------


def create_expense(
    trip_id: int,
    expense_date: str | date | datetime,
    expense_title: str,
    amount: float | int,
    category: str,
    payment_method: str,
    description: str = "",
    db_path: Path | str | None = None,
) -> int:
    """Insert a new expense linked to an existing trip and return expense_id."""
    with get_connection(db_path) as conn:
        validated = _validate_expense_inputs(
            conn,
            trip_id,
            expense_date,
            expense_title,
            amount,
            category,
            payment_method,
            description,
        )
        cursor = conn.execute(
            """
            INSERT INTO expenses (
                trip_id, expense_date, expense_title, amount, category, payment_method, description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            validated,
        )
        return int(cursor.lastrowid)


def get_all_expenses(
    trip_id: int | None = None,
    category: str | list[str] | None = None,
    payment_method: str | list[str] | None = None,
    start_date: str | date | datetime | None = None,
    end_date: str | date | datetime | None = None,
    search_query: str = "",
    sort_by: str = "expense_date",
    sort_order: str = "DESC",
    db_path: Path | str | None = None,
) -> list[dict[str, Any]]:
    """Query expenses with joined trip info, filtering, searching, and sorting."""
    allowed_sort_cols = {
        "expense_date": "e.expense_date",
        "amount": "e.amount",
        "category": "e.category",
        "expense_title": "e.expense_title",
        "created_at": "e.created_at",
    }
    sort_column = allowed_sort_cols.get(sort_by, "e.expense_date")
    direction = "ASC" if str(sort_order).upper() == "ASC" else "DESC"

    query = """
        SELECT
            e.expense_id,
            e.trip_id,
            e.expense_date,
            e.expense_title,
            e.amount,
            e.category,
            e.payment_method,
            e.description,
            e.created_at,
            t.trip_name,
            t.destination,
            t.status AS trip_status,
            t.budget AS trip_budget
        FROM expenses e
        INNER JOIN trips t ON e.trip_id = t.trip_id
        WHERE 1 = 1
    """
    params: list[Any] = []

    if trip_id is not None:
        query += " AND e.trip_id = ?"
        params.append(int(trip_id))

    if category:
        if isinstance(category, (list, tuple, set)):
            cats = [c for c in category if c and c != "All"]
            if cats:
                placeholders = ", ".join(["?"] * len(cats))
                query += f" AND e.category IN ({placeholders})"
                params.extend(cats)
        elif category != "All":
            query += " AND e.category = ?"
            params.append(category)

    if payment_method:
        if isinstance(payment_method, (list, tuple, set)):
            methods = [m for m in payment_method if m and m != "All"]
            if methods:
                placeholders = ", ".join(["?"] * len(methods))
                query += f" AND e.payment_method IN ({placeholders})"
                params.extend(methods)
        elif payment_method != "All":
            query += " AND e.payment_method = ?"
            params.append(payment_method)

    if start_date is not None:
        query += " AND e.expense_date >= ?"
        params.append(_normalize_date(start_date, "Start date"))

    if end_date is not None:
        query += " AND e.expense_date <= ?"
        params.append(_normalize_date(end_date, "End date"))

    if search_query and search_query.strip():
        like_term = f"%{search_query.strip()}%"
        query += (
            " AND (e.expense_title LIKE ? OR e.description LIKE ? OR t.trip_name LIKE ? OR t.destination LIKE ?)"
        )
        params.extend([like_term, like_term, like_term, like_term])

    query += f" ORDER BY {sort_column} {direction}, e.expense_id DESC;"

    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["amount"] = round(float(item["amount"]), 2)
        item["trip_budget"] = round(float(item["trip_budget"]), 2)
        result.append(item)
    return result


def get_expense_by_id(
    expense_id: int, db_path: Path | str | None = None
) -> dict[str, Any] | None:
    """Return a single expense with joined trip metadata, or None if not found."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                e.expense_id,
                e.trip_id,
                e.expense_date,
                e.expense_title,
                e.amount,
                e.category,
                e.payment_method,
                e.description,
                e.created_at,
                t.trip_name,
                t.destination
            FROM expenses e
            INNER JOIN trips t ON e.trip_id = t.trip_id
            WHERE e.expense_id = ?;
            """,
            (int(expense_id),),
        ).fetchone()
    if row is None:
        return None
    item = dict(row)
    item["amount"] = round(float(item["amount"]), 2)
    return item


def update_expense(
    expense_id: int,
    trip_id: int,
    expense_date: str | date | datetime,
    expense_title: str,
    amount: float | int,
    category: str,
    payment_method: str,
    description: str = "",
    db_path: Path | str | None = None,
) -> bool:
    """Update an existing expense record. Returns True if a record was updated."""
    with get_connection(db_path) as conn:
        validated = _validate_expense_inputs(
            conn,
            trip_id,
            expense_date,
            expense_title,
            amount,
            category,
            payment_method,
            description,
        )
        cursor = conn.execute(
            """
            UPDATE expenses
            SET
                trip_id = ?,
                expense_date = ?,
                expense_title = ?,
                amount = ?,
                category = ?,
                payment_method = ?,
                description = ?
            WHERE expense_id = ?;
            """,
            (*validated, int(expense_id)),
        )
        return cursor.rowcount > 0


def delete_expense(expense_id: int, db_path: Path | str | None = None) -> bool:
    """Delete a single expense record by ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM expenses WHERE expense_id = ?;", (int(expense_id),)
        )
        return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Application Settings & Maintenance
# ---------------------------------------------------------------------------


def get_settings(db_path: Path | str | None = None) -> dict[str, str]:
    """Fetch persisted application settings merged with defaults."""
    settings = dict(DEFAULT_SETTINGS)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT key, value FROM app_settings;").fetchall()
    for row in rows:
        settings[row["key"]] = row["value"]
    return settings


def update_setting(
    key: str, value: str, db_path: Path | str | None = None
) -> None:
    """Persist a single application setting in SQLite."""
    clean_key = _validate_non_empty_text(key, "Setting key", max_length=60)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value;
            """,
            (clean_key, str(value).strip()),
        )


def update_settings(
    settings_dict: dict[str, str], db_path: Path | str | None = None
) -> None:
    """Persist multiple application settings atomically."""
    with get_connection(db_path) as conn:
        for key, value in settings_dict.items():
            clean_key = _validate_non_empty_text(key, "Setting key", max_length=60)
            conn.execute(
                """
                INSERT INTO app_settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value;
                """,
                (clean_key, str(value).strip()),
            )


def get_database_info(db_path: Path | str | None = None) -> dict[str, Any]:
    """Return metadata about the SQLite database file and record counts."""
    path = resolve_db_path(db_path)
    with get_connection(path) as conn:
        trip_count = conn.execute("SELECT COUNT(*) FROM trips;").fetchone()[0]
        expense_count = conn.execute("SELECT COUNT(*) FROM expenses;").fetchone()[0]
    size_bytes = path.stat().st_size if path.exists() else 0
    return {
        "db_path": str(path),
        "size_bytes": size_bytes,
        "size_kb": round(size_bytes / 1024.0, 2),
        "trip_count": int(trip_count),
        "expense_count": int(expense_count),
    }


def reset_database(
    reset_settings: bool = False, db_path: Path | str | None = None
) -> None:
    """Clear all trips and expenses (and optionally settings) inside a transaction."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM expenses;")
        conn.execute("DELETE FROM trips;")
        conn.execute(
            "DELETE FROM sqlite_sequence WHERE name IN ('trips', 'expenses');"
        )
        if reset_settings:
            conn.execute("DELETE FROM app_settings;")
            for key, value in DEFAULT_SETTINGS.items():
                conn.execute(
                    "INSERT INTO app_settings (key, value) VALUES (?, ?);",
                    (key, value),
                )


# ---------------------------------------------------------------------------
# Optional Sample Data Generator
# ---------------------------------------------------------------------------


def load_sample_data(db_path: Path | str | None = None) -> dict[str, int]:
    """Insert realistic sample trips and expenses only when explicitly invoked."""
    sample_trips = [
        {
            "trip_name": "Himalayan Circuit - Manali & Spiti",
            "destination": "Himachal Pradesh, India",
            "start_date": "2026-08-10",
            "end_date": "2026-08-17",
            "budget": 45000.0,
            "description": "High-altitude road expedition across Rohtang, Kaza, and Chandratal Lake.",
            "status": "Completed",
            "expenses": [
                ("2026-08-10", "Volvo Overnight Bus Tickets", 4200.0, "Transportation", "UPI", "Delhi to Manali round-trip booking"),
                ("2026-08-10", "Manali Boutique Homestay", 6800.0, "Accommodation", "Credit Card", "2 nights stay near Old Manali"),
                ("2026-08-11", "Cafe 1947 Riverside Dinner", 1850.0, "Food and Dining", "UPI", "Local trout platter and coffee"),
                ("2026-08-12", "4x4 SUV Rental & Driver", 14500.0, "Transportation", "Online Payment", "5-day Spiti Valley overland vehicle"),
                ("2026-08-13", "Kaza Eco Lodge Stay", 7400.0, "Accommodation", "Debit Card", "3 nights at solar-heated guesthouse"),
                ("2026-08-14", "Altitude Sickness Meds & First Aid", 680.0, "Medical", "Cash", "Diamox, ORS, and oxygen canister"),
                ("2026-08-15", "Handwoven Spiti Wool Shawls", 3200.0, "Shopping", "Cash", "Local artisan cooperative purchase"),
                ("2026-08-16", "Key Monastery Entry & Guide", 950.0, "Entertainment", "Cash", "Guided heritage tour and museum pass"),
                ("2026-08-17", "Highway Dhaba Meals", 1420.0, "Food and Dining", "UPI", "Breakfast and lunch on return leg"),
            ],
        },
        {
            "trip_name": "Goa Coastal Workation",
            "destination": "North & South Goa, India",
            "start_date": "2026-10-04",
            "end_date": "2026-10-10",
            "budget": 32000.0,
            "description": "One-week coastal retreat combining remote work with beach exploration.",
            "status": "Completed",
            "expenses": [
                ("2026-10-04", "Round-trip Domestic Flights", 9600.0, "Transportation", "Credit Card", "Economy flex fare with cabin bag"),
                ("2026-10-04", "Assagao Studio Villa", 12800.0, "Accommodation", "Online Payment", "6 nights high-speed Wi-Fi villa"),
                ("2026-10-05", "Scooter Rental (6 Days)", 2400.0, "Transportation", "Cash", "Activa rental plus fuel top-ups"),
                ("2026-10-06", "Thalassa Sunset Seafood Dinner", 3450.0, "Food and Dining", "Credit Card", "Mediterranean coastal dining"),
                ("2026-10-07", "Kayaking & Chapora Boat Tour", 2100.0, "Entertainment", "UPI", "Backwater sunrise kayaking session"),
                ("2026-10-08", "Anjuna Flea Market Apparel", 2750.0, "Shopping", "UPI", "Linen shirts and handcrafted souvenirs"),
                ("2026-10-09", "Specialty Coffee & Brunch", 1580.0, "Food and Dining", "Debit Card", "Artisan cafe visits in Panjim"),
                ("2026-10-10", "Airport Cab Transfer", 1350.0, "Transportation", "UPI", "Early morning Dabolim drop"),
            ],
        },
        {
            "trip_name": "Tokyo & Kyoto Autumn Discovery",
            "destination": "Tokyo & Kyoto, Japan",
            "start_date": "2026-11-22",
            "end_date": "2026-12-03",
            "budget": 145000.0,
            "description": "Cultural and culinary itinerary spanning Shinkansen rail, shrines, and modern districts.",
            "status": "Ongoing",
            "expenses": [
                ("2026-11-22", "International Flight Booking", 58500.0, "Transportation", "Credit Card", "Return airfare to Tokyo Haneda"),
                ("2026-11-23", "Shinjuku Design Hotel (5 Nights)", 34000.0, "Accommodation", "Credit Card", "Central Tokyo boutique hotel"),
                ("2026-11-24", "JR Pass & Suica Transit Card", 16200.0, "Transportation", "Online Payment", "7-day rail pass and metro balance"),
                ("2026-11-25", "Tsukiji & Ramen Tasting Tour", 4600.0, "Food and Dining", "Cash", "Street food and specialty ramen"),
                ("2026-11-26", "teamLab Planets & Sky Deck", 3800.0, "Entertainment", "Online Payment", "Digital museum and observation tickets"),
                ("2026-11-27", "Travel Pharmacy & Thermal Patches", 1150.0, "Medical", "Debit Card", "Foot relief and cold weather essentials"),
                ("2026-11-28", "Akihabara Electronics & Gifts", 8900.0, "Shopping", "Credit Card", "Camera accessories and matcha gift boxes"),
                ("2026-11-29", "Kyoto Ryokan Traditional Dinner", 6400.0, "Food and Dining", "Credit Card", "Kaiseki multi-course dinner"),
            ],
        },
        {
            "trip_name": "Jaipur Heritage Weekend",
            "destination": "Jaipur, Rajasthan, India",
            "start_date": "2026-12-18",
            "end_date": "2026-12-21",
            "budget": 18000.0,
            "description": "Winter architecture and palace tour across Amber Fort, Hawa Mahal, and Johari Bazaar.",
            "status": "Planned",
            "expenses": [
                ("2026-11-28", "Shatabdi Express Advance Rail", 2600.0, "Transportation", "UPI", "Executive chair car reservation"),
                ("2026-11-29", "Heritage Haveli Advance Deposit", 6500.0, "Accommodation", "Online Payment", "2 nights courtyard suite deposit"),
                ("2026-11-30", "Travel Insurance & Misc Prep", 950.0, "Other", "Debit Card", "Weekend trip coverage and bag tag"),
            ],
        },
    ]

    trips_added = 0
    expenses_added = 0

    with get_connection(db_path) as conn:
        for trip in sample_trips:
            validated_trip = _validate_trip_inputs(
                trip["trip_name"],
                trip["destination"],
                trip["start_date"],
                trip["end_date"],
                trip["budget"],
                trip["description"],
                trip["status"],
            )
            cursor = conn.execute(
                """
                INSERT INTO trips (
                    trip_name, destination, start_date, end_date, budget, description, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                validated_trip,
            )
            new_trip_id = int(cursor.lastrowid)
            trips_added += 1

            for exp_date, title, amount, category, method, desc in trip["expenses"]:
                validated_exp = _validate_expense_inputs(
                    conn, new_trip_id, exp_date, title, amount, category, method, desc
                )
                conn.execute(
                    """
                    INSERT INTO expenses (
                        trip_id, expense_date, expense_title, amount, category, payment_method, description
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    validated_exp,
                )
                expenses_added += 1

    return {"trips_added": trips_added, "expenses_added": expenses_added}
