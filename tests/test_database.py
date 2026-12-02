"""Automated unit and integration tests for SQLite database operations."""

from __future__ import annotations

from pathlib import Path

import pytest

import database as db


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    """Create and initialize a temporary isolated SQLite database."""
    db_file = tmp_path / "test_travel.db"
    db.init_db(db_file)
    return db_file


def test_init_db_creates_tables_and_defaults(temp_db: Path) -> None:
    """Verify tables, default settings, and initial counts exist after init_db."""
    settings = db.get_settings(temp_db)
    assert settings["currency"] == "INR"
    assert settings["date_format"] == "%d %b %Y"
    info = db.get_database_info(temp_db)
    assert info["trip_count"] == 0
    assert info["expense_count"] == 0


def test_trip_crud_and_persistence(temp_db: Path) -> None:
    """Verify trip creation, reading, updating, searching, filtering, and persistence."""
    trip_id = db.create_trip(
        trip_name="Kerala Backwaters",
        destination="Alleppey & Kochi",
        start_date="2026-09-01",
        end_date="2026-09-06",
        budget=35000.0,
        description="Houseboat and spice plantations",
        status="Planned",
        db_path=temp_db,
    )
    assert trip_id > 0

    fetched = db.get_trip_by_id(trip_id, db_path=temp_db)
    assert fetched is not None
    assert fetched["trip_name"] == "Kerala Backwaters"
    assert fetched["budget"] == 35000.0
    assert fetched["remaining_budget"] == 35000.0
    assert fetched["total_expenses"] == 0.0

    updated = db.update_trip(
        trip_id=trip_id,
        trip_name="Kerala Backwaters Express",
        destination="Kochi & Munnar",
        start_date="2026-09-01",
        end_date="2026-09-07",
        budget=40000.0,
        description="Updated itinerary",
        status="Ongoing",
        db_path=temp_db,
    )
    assert updated is True

    ongoing_trips = db.get_all_trips(
        search_query="Munnar", status_filter="Ongoing", db_path=temp_db
    )
    assert len(ongoing_trips) == 1
    assert ongoing_trips[0]["trip_name"] == "Kerala Backwaters Express"


def test_trip_validation_rejects_invalid_dates_and_negative_budget(temp_db: Path) -> None:
    """Verify invalid date ranges, negative budgets, and invalid statuses raise ValueError."""
    with pytest.raises(ValueError, match="Return date cannot be earlier"):
        db.create_trip(
            trip_name="Bad Dates",
            destination="Delhi",
            start_date="2026-10-10",
            end_date="2026-10-05",
            budget=10000.0,
            status="Planned",
            db_path=temp_db,
        )

    with pytest.raises(ValueError, match="cannot be negative"):
        db.create_trip(
            trip_name="Negative Budget",
            destination="Pune",
            start_date="2026-10-05",
            end_date="2026-10-08",
            budget=-500.0,
            status="Planned",
            db_path=temp_db,
        )

    with pytest.raises(ValueError, match="Trip status"):
        db.create_trip(
            trip_name="Invalid Status",
            destination="Pune",
            start_date="2026-10-05",
            end_date="2026-10-08",
            budget=5000.0,
            status="Cancelled",
            db_path=temp_db,
        )


def test_expense_crud_fk_cascade_and_filtering(temp_db: Path) -> None:
    """Verify expense CRUD, foreign key enforcement, filtering, sorting, and cascade delete."""
    with pytest.raises(ValueError, match="does not exist"):
        db.create_expense(
            trip_id=999,
            expense_date="2026-09-02",
            expense_title="Orphan Expense",
            amount=500.0,
            category="Food and Dining",
            payment_method="UPI",
            db_path=temp_db,
        )

    trip_id = db.create_trip(
        trip_name="Ladakh Ride",
        destination="Leh",
        start_date="2026-07-01",
        end_date="2026-07-10",
        budget=50000.0,
        status="Completed",
        db_path=temp_db,
    )

    exp1 = db.create_expense(
        trip_id=trip_id,
        expense_date="2026-07-01",
        expense_title="Flight to Leh",
        amount=12000.0,
        category="Transportation",
        payment_method="Credit Card",
        description="Morning flight",
        db_path=temp_db,
    )
    exp2 = db.create_expense(
        trip_id=trip_id,
        expense_date="2026-07-03",
        expense_title="Leh Homestay",
        amount=4500.0,
        category="Accommodation",
        payment_method="UPI",
        db_path=temp_db,
    )
    assert exp1 > 0 and exp2 > 0

    with pytest.raises(ValueError, match="greater than zero"):
        db.create_expense(
            trip_id=trip_id,
            expense_date="2026-07-03",
            expense_title="Zero Expense",
            amount=0.0,
            category="Other",
            payment_method="Cash",
            db_path=temp_db,
        )

    # Check trip enrichment
    trip = db.get_trip_by_id(trip_id, db_path=temp_db)
    assert trip is not None
    assert trip["total_expenses"] == 16500.0
    assert trip["remaining_budget"] == 33500.0
    assert trip["utilization_pct"] == 33.0

    # Update expense
    assert db.update_expense(
        expense_id=exp2,
        trip_id=trip_id,
        expense_date="2026-07-04",
        expense_title="Leh Eco Resort",
        amount=6000.0,
        category="Accommodation",
        payment_method="Debit Card",
        description="Upgraded room",
        db_path=temp_db,
    )

    # Filter & sort
    sorted_exps = db.get_all_expenses(
        trip_id=trip_id,
        sort_by="amount",
        sort_order="ASC",
        db_path=temp_db,
    )
    assert [e["expense_title"] for e in sorted_exps] == ["Leh Eco Resort", "Flight to Leh"]

    filtered_cat = db.get_all_expenses(
        category="Transportation",
        search_query="Leh",
        db_path=temp_db,
    )
    assert len(filtered_cat) == 1
    assert filtered_cat[0]["expense_id"] == exp1

    # Delete trip cascades to expenses
    assert db.delete_trip(trip_id, db_path=temp_db) is True
    assert db.get_all_expenses(db_path=temp_db) == []


def test_sample_data_settings_and_reset(temp_db: Path) -> None:
    """Verify sample data generator, persisted settings, and explicit reset."""
    res = db.load_sample_data(db_path=temp_db)
    assert res["trips_added"] >= 3
    assert res["expenses_added"] >= 20

    trips = db.get_all_trips(db_path=temp_db)
    expenses = db.get_all_expenses(db_path=temp_db)
    assert len(trips) == res["trips_added"]
    assert len(expenses) == res["expenses_added"]

    db.update_settings({"currency": "USD", "date_format": "%Y-%m-%d"}, db_path=temp_db)
    settings = db.get_settings(db_path=temp_db)
    assert settings["currency"] == "USD"
    assert settings["date_format"] == "%Y-%m-%d"

    db.reset_database(reset_settings=True, db_path=temp_db)
    assert db.get_all_trips(db_path=temp_db) == []
    assert db.get_all_expenses(db_path=temp_db) == []
    assert db.get_settings(db_path=temp_db)["currency"] == "INR"
