"""Trip Management pages: My Trips & Add New Trip."""

from __future__ import annotations

import html
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import database as db
from ui_components import (
    render_empty_state,
    render_page_header,
    render_progress_bar_html,
    render_status_badge,
)
from utils import format_currency, format_date_display


def render_add_trip(settings: dict[str, str]) -> None:
    """Render the dedicated Add New Trip page."""
    currency = settings.get("currency", "INR")
    render_page_header(
        eyebrow="Trip Planning",
        title="Add New Trip",
        subtitle="Define your travel itinerary, timeframe, status, and estimated budget ceiling.",
    )

    col_form, col_guide = st.columns([1.45, 1.0], gap="large")

    with col_form:
        with st.form("add_trip_form", clear_on_submit=True):
            trip_name = st.text_input(
                "Trip Name *",
                placeholder="e.g., Himachal Autumn Expedition",
                max_chars=120,
            )
            destination = st.text_input(
                "Destination *",
                placeholder="e.g., Manali & Spiti Valley, India",
                max_chars=120,
            )

            d_col1, d_col2 = st.columns(2)
            with d_col1:
                start_date = st.date_input("Departure Date *", value=date.today())
            with d_col2:
                end_date = st.date_input(
                    "Return Date *", value=date.today() + timedelta(days=5)
                )

            b_col1, b_col2 = st.columns(2)
            with b_col1:
                budget = st.number_input(
                    f"Estimated Travel Budget ({currency}) *",
                    min_value=0.0,
                    value=25000.0,
                    step=1000.0,
                    format="%.2f",
                )
            with b_col2:
                status = st.selectbox("Trip Status *", options=list(db.TRIP_STATUSES))

            description = st.text_area(
                "Trip Description",
                placeholder="Notes on itinerary highlights, travelers, or budget priorities...",
                height=110,
            )

            submitted = st.form_submit_button(
                "Create Trip", type="primary", use_container_width=True
            )

        if submitted:
            try:
                new_id = db.create_trip(
                    trip_name=trip_name,
                    destination=destination,
                    start_date=start_date,
                    end_date=end_date,
                    budget=budget,
                    description=description,
                    status=status,
                )
                st.success(
                    f"Trip '{trip_name.strip()}' created successfully (Trip ID #{new_id})."
                )
                st.session_state["last_created_trip_id"] = new_id
            except ValueError as exc:
                st.error(str(exc))
            except db.DatabaseError as exc:
                st.error(f"Could not save trip: {exc}")

    with col_guide:
        st.markdown(
            """
            <div class="vl-card">
                <div class="vl-card-title">Planning Best Practices</div>
                <div class="vl-card-sub">Keep your travel ledger structured from day one</div>
                <ul style="color:#cbd5e1; font-size:0.86rem; line-height:1.65; padding-left:1.15rem; margin-top:0.8rem;">
                    <li><strong>Realistic Budget Caps:</strong> Include transit, stays, dining, and a 10-15% contingency buffer.</li>
                    <li><strong>Accurate Dates:</strong> Return date must be on or after departure date so daily burn-rate insights stay accurate.</li>
                    <li><strong>Lifecycle Status:</strong> Use <em>Planned</em> for upcoming bookings, <em>Ongoing</em> while traveling, and <em>Completed</em> post-trip.</li>
                    <li><strong>Expense Linking:</strong> Once saved, immediately log advance bookings under <em>Expense Manager</em>.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("View All My Trips", type="secondary", use_container_width=True):
            st.session_state["current_page"] = "My Trips"
            st.rerun()


def render_my_trips(settings: dict[str, str]) -> None:
    """Render the My Trips management, search, inspection, edit, and delete page."""
    currency = settings.get("currency", "INR")
    date_fmt = settings.get("date_format", "%d %b %Y")

    render_page_header(
        eyebrow="Trip Portfolio",
        title="My Trips",
        subtitle="Browse, search, inspect, update, or remove trips with live budget utilization tracking.",
    )

    # Filter & Action bar
    f_col1, f_col2, f_col3 = st.columns([1.8, 1.0, 0.85])
    with f_col1:
        search_query = st.text_input(
            "Search trips",
            placeholder="Search by trip name, destination, or notes...",
            label_visibility="collapsed",
        )
    with f_col2:
        status_filter = st.selectbox(
            "Filter by status",
            options=["All", *db.TRIP_STATUSES],
            label_visibility="collapsed",
        )
    with f_col3:
        if st.button("+ Add New Trip", type="primary", use_container_width=True):
            st.session_state["current_page"] = "Add New Trip"
            st.rerun()

    trips = db.get_all_trips(search_query=search_query, status_filter=status_filter)

    if not trips:
        render_empty_state(
            "No Matching Trips Found",
            "Adjust your search filters or create a new trip to begin organizing your travel budget.",
        )
        return

    # Portfolio Trip Cards
    for trip in trips:
        tid = trip["trip_id"]
        util = float(trip["utilization_pct"])
        rem = float(trip["remaining_budget"])
        rem_color = "#fb7185" if rem < 0 else "#34d399"
        date_span = (
            f"{format_date_display(trip['start_date'], date_fmt)} → "
            f"{format_date_display(trip['end_date'], date_fmt)}"
        )

        st.markdown(
            f"""
            <div class="vl-card">
                <div class="vl-card-header">
                    <div>
                        <div class="vl-card-title">{html.escape(trip['trip_name'])}</div>
                        <div class="vl-card-sub">{html.escape(trip['destination'])} &nbsp;·&nbsp; {html.escape(date_span)}</div>
                    </div>
                    {render_status_badge(trip['status'])}
                </div>
                {render_progress_bar_html(util)}
                <div style="display:flex; flex-wrap:wrap; justify-content:space-between; gap:0.75rem; margin-top:0.55rem; font-size:0.84rem;">
                    <span><strong style="color:#94a3b8;">Budget:</strong> {html.escape(format_currency(trip['budget'], currency))}</span>
                    <span><strong style="color:#94a3b8;">Total Expenses:</strong> {html.escape(format_currency(trip['total_expenses'], currency))} ({trip['expense_count']} txns)</span>
                    <span><strong style="color:#94a3b8;">Remaining:</strong> <span style="color:{rem_color}; font-weight:700;">{html.escape(format_currency(rem, currency))}</span></span>
                    <span><strong style="color:#94a3b8;">Utilization:</strong> {util:.1f}%</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="vl-section-title">Inspect, Edit, or Delete a Trip</div>',
        unsafe_allow_html=True,
    )

    trip_options = {
        f"#{t['trip_id']} · {t['trip_name']} ({t['destination']})": t for t in trips
    }
    selected_label = st.selectbox("Select trip to manage", options=list(trip_options.keys()))
    selected_trip = trip_options[selected_label]
    sel_id = selected_trip["trip_id"]

    tab_details, tab_edit, tab_delete = st.tabs(
        ["Trip Details & Expenses", "Edit Trip", "Delete Trip"]
    )

    with tab_details:
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("Estimated Budget", format_currency(selected_trip["budget"], currency))
        d2.metric("Total Expenses", format_currency(selected_trip["total_expenses"], currency))
        d3.metric("Remaining Budget", format_currency(selected_trip["remaining_budget"], currency))
        d4.metric("Transactions", str(selected_trip["expense_count"]))

        if selected_trip["description"]:
            st.info(selected_trip["description"])

        trip_expenses = db.get_all_expenses(trip_id=sel_id)
        if not trip_expenses:
            st.caption("No expenses have been logged for this trip yet.")
        else:
            exp_rows = [
                {
                    "Date": format_date_display(e["expense_date"], date_fmt),
                    "Title": e["expense_title"],
                    "Category": e["category"],
                    "Payment": e["payment_method"],
                    "Amount": format_currency(e["amount"], currency),
                    "Notes": e["description"],
                }
                for e in trip_expenses
            ]
            st.dataframe(pd.DataFrame(exp_rows), use_container_width=True, hide_index=True)

    with tab_edit:
        with st.form(f"edit_trip_form_{sel_id}"):
            e_name = st.text_input("Trip Name *", value=selected_trip["trip_name"], max_chars=120)
            e_dest = st.text_input("Destination *", value=selected_trip["destination"], max_chars=120)
            ec1, ec2 = st.columns(2)
            with ec1:
                e_start = st.date_input(
                    "Departure Date *",
                    value=date.fromisoformat(selected_trip["start_date"]),
                )
            with ec2:
                e_end = st.date_input(
                    "Return Date *",
                    value=date.fromisoformat(selected_trip["end_date"]),
                )
            eb1, eb2 = st.columns(2)
            with eb1:
                e_budget = st.number_input(
                    f"Estimated Budget ({currency}) *",
                    min_value=0.0,
                    value=float(selected_trip["budget"]),
                    step=500.0,
                    format="%.2f",
                )
            with eb2:
                status_idx = list(db.TRIP_STATUSES).index(selected_trip["status"])
                e_status = st.selectbox(
                    "Trip Status *", options=list(db.TRIP_STATUSES), index=status_idx
                )
            e_desc = st.text_area(
                "Description", value=selected_trip.get("description", ""), height=95
            )
            save_clicked = st.form_submit_button(
                "Save Changes", type="primary", use_container_width=True
            )

        if save_clicked:
            try:
                db.update_trip(
                    trip_id=sel_id,
                    trip_name=e_name,
                    destination=e_dest,
                    start_date=e_start,
                    end_date=e_end,
                    budget=e_budget,
                    description=e_desc,
                    status=e_status,
                )
                st.success(f"Updated trip '{e_name.strip()}' successfully.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
            except db.DatabaseError as exc:
                st.error(f"Update failed: {exc}")

    with tab_delete:
        linked_count = selected_trip["expense_count"]
        st.warning(
            f"Deleting **{selected_trip['trip_name']}** will permanently remove this trip "
            f"and **{linked_count}** linked expense record(s). This action cannot be undone."
        )
        confirm_delete = st.checkbox(
            f"I confirm permanent deletion of trip #{sel_id}",
            key=f"confirm_del_trip_{sel_id}",
        )
        if st.button(
            "Delete Trip Permanently",
            type="primary",
            disabled=not confirm_delete,
            key=f"btn_del_trip_{sel_id}",
        ):
            if db.delete_trip(sel_id):
                st.success(f"Trip '{selected_trip['trip_name']}' deleted.")
                st.rerun()
            else:
                st.error("Trip could not be deleted or was already removed.")
