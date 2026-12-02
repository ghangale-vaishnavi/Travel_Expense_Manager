"""End-to-end Streamlit AppTest verification across all 8 pages and interactive flows."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import database as db

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def test_all_pages_render_without_exceptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify every page in the sidebar renders cleanly with empty DB and sample data."""
    test_db_path = tmp_path / "apptest_travel.db"
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", test_db_path)

    # Empty state rendering across all 8 pages
    at = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at.run()
    assert not at.exception

    pages = [
        "Overview Dashboard",
        "My Trips",
        "Add New Trip",
        "Expense Manager",
        "Analytics",
        "Smart Insights",
        "Reports",
        "Settings",
    ]
    for page_name in pages:
        at.session_state["current_page"] = page_name
        at.run()
        assert not at.exception, f"Empty-state exception on page {page_name}: {at.exception}"

    # Populated state rendering across all 8 pages
    db.load_sample_data(test_db_path)
    for page_name in pages:
        at.session_state["current_page"] = page_name
        at.run()
        assert not at.exception, f"Populated exception on page {page_name}: {at.exception}"


def test_interactive_trip_and_expense_persistence_across_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify creating a trip and expense via UI persists across a fresh AppTest restart."""
    test_db_path = tmp_path / "apptest_persist.db"
    monkeypatch.setattr(db, "DEFAULT_DB_PATH", test_db_path)

    at = AppTest.from_file(str(APP_PATH), default_timeout=25)
    at.run()
    assert not at.exception

    # Navigate to Add New Trip and submit a trip
    at.session_state["current_page"] = "Add New Trip"
    at.run()
    at.text_input[0].set_value("Coorg Coffee Retreat")
    at.text_input[1].set_value("Madikeri, Karnataka")
    at.number_input[0].set_value(22000.0)
    create_btns = [b for b in at.button if b.label == "Create Trip"]
    assert len(create_btns) == 1
    create_btns[0].click()
    at.run()
    assert not at.exception
    assert len(at.success) >= 1

    # Navigate to Expense Manager and add an expense
    at.session_state["current_page"] = "Expense Manager"
    at.run()
    at.text_input[0].set_value("Estate Homestay Booking")
    at.number_input[0].set_value(8500.0)
    # Submit form (find submit button)
    submit_btns = [b for b in at.button if b.label == "Add Expense"]
    assert len(submit_btns) == 1
    submit_btns[0].click()
    at.run()
    assert not at.exception

    # Simulate application restart with a brand new AppTest instance
    restarted = AppTest.from_file(str(APP_PATH), default_timeout=25)
    restarted.run()
    assert not restarted.exception
    trips = db.get_all_trips(db_path=test_db_path)
    expenses = db.get_all_expenses(db_path=test_db_path)
    assert len(trips) == 1
    assert trips[0]["trip_name"] == "Coorg Coffee Retreat"
    assert len(expenses) == 1
    assert expenses[0]["expense_title"] == "Estate Homestay Booking"
