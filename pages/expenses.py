"""Expense Management page: Add, search, filter, sort, edit, and delete expenses."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

import database as db
from ui_components import render_empty_state, render_page_header
from utils import format_currency, format_date_display


def render_expenses(settings: dict[str, str]) -> None:
    """Render the Expense Manager page."""
    currency = settings.get("currency", "INR")
    date_fmt = settings.get("date_format", "%d %b %Y")

    render_page_header(
        eyebrow="Transaction Ledger",
        title="Expense Manager",
        subtitle="Record trip expenses, filter transaction history, edit entries, and maintain clean budget records.",
    )

    trips = db.get_all_trips()
    if not trips:
        render_empty_state(
            "Create a Trip First",
            "Every expense must be linked to a valid trip. Create your first trip before adding transactions.",
        )
        if st.button("Go to Add New Trip", type="primary"):
            st.session_state["current_page"] = "Add New Trip"
            st.rerun()
        return

    trip_label_to_id = {
        f"{t['trip_name']} ({t['destination']}) [#{t['trip_id']}]": t["trip_id"]
        for t in trips
    }
    trip_id_to_label = {v: k for k, v in trip_label_to_id.items()}

    # Add Expense Expander / Form
    with st.expander("Record New Travel Expense", expanded=True):
        with st.form("add_expense_form", clear_on_submit=True):
            c1, c2, c3 = st.columns([1.4, 1.0, 1.0])
            with c1:
                selected_trip_label = st.selectbox(
                    "Associated Trip *", options=list(trip_label_to_id.keys())
                )
            with c2:
                expense_date = st.date_input("Expense Date *", value=date.today())
            with c3:
                amount = st.number_input(
                    f"Expense Amount ({currency}) *",
                    min_value=0.01,
                    value=500.0,
                    step=100.0,
                    format="%.2f",
                )

            c4, c5, c6 = st.columns([1.4, 1.0, 1.0])
            with c4:
                expense_title = st.text_input(
                    "Expense Title *",
                    placeholder="e.g., Airport Express Train or Hotel Deposit",
                    max_chars=140,
                )
            with c5:
                category = st.selectbox(
                    "Expense Category *", options=list(db.EXPENSE_CATEGORIES)
                )
            with c6:
                payment_method = st.selectbox(
                    "Payment Method *", options=list(db.PAYMENT_METHODS)
                )

            description = st.text_area(
                "Description / Notes",
                placeholder="Optional vendor details, invoice reference, or split notes...",
                height=75,
            )

            add_submitted = st.form_submit_button(
                "Add Expense", type="primary", use_container_width=True
            )

        if add_submitted:
            try:
                trip_id = trip_label_to_id[selected_trip_label]
                exp_id = db.create_expense(
                    trip_id=trip_id,
                    expense_date=expense_date,
                    expense_title=expense_title,
                    amount=amount,
                    category=category,
                    payment_method=payment_method,
                    description=description,
                )
                st.success(
                    f"Recorded '{expense_title.strip()}' ({format_currency(amount, currency)}) as Expense #{exp_id}."
                )
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
            except db.DatabaseError as exc:
                st.error(f"Database error: {exc}")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="vl-section-title">Expense History & Filters</div>',
        unsafe_allow_html=True,
    )

    # Search, Filter, and Sort Controls
    fc1, fc2, fc3, fc4 = st.columns([1.5, 1.1, 1.0, 1.0])
    with fc1:
        search_q = st.text_input(
            "Search transactions",
            placeholder="Search title, notes, trip, or destination...",
        )
    with fc2:
        filter_trip_opt = st.selectbox(
            "Filter by Trip",
            options=["All Trips", *list(trip_label_to_id.keys())],
        )
    with fc3:
        filter_category = st.selectbox(
            "Filter by Category", options=["All", *db.EXPENSE_CATEGORIES]
        )
    with fc4:
        filter_payment = st.selectbox(
            "Filter by Payment", options=["All", *db.PAYMENT_METHODS]
        )

    fc5, fc6, fc7, fc8 = st.columns([1.0, 1.0, 1.0, 1.0])
    with fc5:
        use_date_filter = st.checkbox("Filter by Date Range", value=False)
    with fc6:
        filter_start = st.date_input(
            "From Date",
            value=date.today().replace(day=1),
            disabled=not use_date_filter,
        )
    with fc7:
        filter_end = st.date_input(
            "To Date", value=date.today(), disabled=not use_date_filter
        )
    with fc8:
        sort_choice = st.selectbox(
            "Sort By",
            options=[
                "Date (Newest First)",
                "Date (Oldest First)",
                "Amount (Highest First)",
                "Amount (Lowest First)",
            ],
        )

    sort_map = {
        "Date (Newest First)": ("expense_date", "DESC"),
        "Date (Oldest First)": ("expense_date", "ASC"),
        "Amount (Highest First)": ("amount", "DESC"),
        "Amount (Lowest First)": ("amount", "ASC"),
    }
    sort_by, sort_order = sort_map[sort_choice]

    selected_trip_id = (
        None if filter_trip_opt == "All Trips" else trip_label_to_id[filter_trip_opt]
    )

    if use_date_filter and filter_end < filter_start:
        st.error("Filter 'To Date' cannot be earlier than 'From Date'.")
        return

    expenses = db.get_all_expenses(
        trip_id=selected_trip_id,
        category=filter_category,
        payment_method=filter_payment,
        start_date=filter_start if use_date_filter else None,
        end_date=filter_end if use_date_filter else None,
        search_query=search_q,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    if not expenses:
        render_empty_state(
            "No Expenses Match Your Filters",
            "Try clearing one or more filters, or add a new expense above.",
        )
        return

    filtered_total = sum(e["amount"] for e in expenses)
    st.caption(
        f"Showing **{len(expenses)}** transaction(s) · Filtered Total: **{format_currency(filtered_total, currency)}**"
    )

    table_rows = [
        {
            "ID": e["expense_id"],
            "Date": format_date_display(e["expense_date"], date_fmt),
            "Title": e["expense_title"],
            "Trip": e["trip_name"],
            "Category": e["category"],
            "Payment Method": e["payment_method"],
            "Amount": format_currency(e["amount"], currency),
            "Notes": e["description"],
        }
        for e in expenses
    ]
    st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)

    # Edit or Delete an Existing Expense
    st.markdown("<div style='height:0.4rem'></div>", unsafe_allow_html=True)
    st.markdown(
        '<div class="vl-section-title">Edit or Delete Expense</div>',
        unsafe_allow_html=True,
    )

    expense_options = {
        f"#{e['expense_id']} · {e['expense_title']} ({format_currency(e['amount'], currency)} on {e['expense_date']})": e
        for e in expenses
    }
    selected_exp_label = st.selectbox(
        "Select transaction", options=list(expense_options.keys())
    )
    selected_exp = expense_options[selected_exp_label]
    exp_id = selected_exp["expense_id"]

    tab_edit, tab_delete = st.tabs(["Edit Transaction", "Delete Transaction"])

    with tab_edit:
        with st.form(f"edit_expense_form_{exp_id}"):
            trip_keys = list(trip_label_to_id.keys())
            default_trip_label = trip_id_to_label.get(
                selected_exp["trip_id"], trip_keys[0]
            )
            e1, e2, e3 = st.columns([1.4, 1.0, 1.0])
            with e1:
                u_trip_label = st.selectbox(
                    "Associated Trip *",
                    options=trip_keys,
                    index=trip_keys.index(default_trip_label),
                )
            with e2:
                u_date = st.date_input(
                    "Expense Date *",
                    value=date.fromisoformat(selected_exp["expense_date"]),
                )
            with e3:
                u_amount = st.number_input(
                    f"Amount ({currency}) *",
                    min_value=0.01,
                    value=float(selected_exp["amount"]),
                    step=50.0,
                    format="%.2f",
                )

            e4, e5, e6 = st.columns([1.4, 1.0, 1.0])
            with e4:
                u_title = st.text_input(
                    "Expense Title *", value=selected_exp["expense_title"], max_chars=140
                )
            with e5:
                u_cat = st.selectbox(
                    "Category *",
                    options=list(db.EXPENSE_CATEGORIES),
                    index=list(db.EXPENSE_CATEGORIES).index(selected_exp["category"]),
                )
            with e6:
                u_pay = st.selectbox(
                    "Payment Method *",
                    options=list(db.PAYMENT_METHODS),
                    index=list(db.PAYMENT_METHODS).index(
                        selected_exp["payment_method"]
                    ),
                )

            u_desc = st.text_area(
                "Description", value=selected_exp.get("description", ""), height=75
            )
            save_exp = st.form_submit_button(
                "Update Expense", type="primary", use_container_width=True
            )

        if save_exp:
            try:
                db.update_expense(
                    expense_id=exp_id,
                    trip_id=trip_label_to_id[u_trip_label],
                    expense_date=u_date,
                    expense_title=u_title,
                    amount=u_amount,
                    category=u_cat,
                    payment_method=u_pay,
                    description=u_desc,
                )
                st.success(f"Expense #{exp_id} updated successfully.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
            except db.DatabaseError as exc:
                st.error(f"Could not update expense: {exc}")

    with tab_delete:
        st.warning(
            f"You are about to permanently delete **{selected_exp['expense_title']}** "
            f"({format_currency(selected_exp['amount'], currency)})."
        )
        confirm_exp_del = st.checkbox(
            f"Confirm deletion of expense #{exp_id}",
            key=f"confirm_del_exp_{exp_id}",
        )
        if st.button(
            "Delete Expense",
            type="primary",
            disabled=not confirm_exp_del,
            key=f"btn_del_exp_{exp_id}",
        ):
            if db.delete_expense(exp_id):
                st.success(f"Expense #{exp_id} deleted.")
                st.rerun()
            else:
                st.error("Expense could not be deleted or was already removed.")
