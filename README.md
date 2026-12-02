# VoyageLedger — Smart Travel Expense Manager

A full-stack Python web application for organizing travel itineraries, tracking trip expenditures, monitoring budgets in real time, analyzing spending patterns with interactive Plotly visualizations, and generating statistical insights and exportable financial reports.

Built with **Python 3**, **Streamlit**, **SQLite**, **Pandas**, **NumPy**, **Plotly**, and **OpenPyXL** — completely free, local-first, and requiring no paid APIs or external cloud services.

---

## Project Objectives

- Centralize trip budgets and travel expenses in a persistent local SQLite database.
- Prevent overspending through real-time budget utilization tracking, burn-rate forecasting, and statistical anomaly detection.
- Deliver an intuitive, commercial SaaS-grade dark navy and deep purple interface with interactive charts and responsive layouts.
- Enable structured financial reporting with one-click CSV and multi-sheet Excel (`.xlsx`) downloads.

---

## Key Features

1. **Overview Dashboard**
   - 6 executive KPI cards: Total Travel Expenses, Total Travel Budget, Remaining Budget, Total Trips, Average Expense Per Trip, and Budget Utilization Percentage.
   - Spending Overview tabs: Daily Spending, Cumulative Spend, and Monthly Trends.
   - Interactive Category Expense Distribution donut chart with percentage shares.
   - Recent Transactions feed and per-trip Budget Monitoring progress bars.
   - Actionable empty states when starting from a clean database.

2. **Trip Management (`My Trips` & `Add New Trip`)**
   - Create trips with name, destination, departure/return dates, estimated budget, status (`Planned`, `Ongoing`, `Completed`), and description.
   - Input validation preventing invalid date ranges (`end_date < start_date`) and negative budgets.
   - Live search by trip name/destination/notes and status filtering.
   - Detailed trip inspection view, inline editing, and two-step confirmed deletion (with cascade cleanup of linked expenses).

3. **Expense Management (`Expense Manager`)**
   - Record expenses linked to a valid trip across 7 categories (`Transportation`, `Accommodation`, `Food and Dining`, `Shopping`, `Entertainment`, `Medical`, `Other`) and 5 payment methods (`Cash`, `UPI`, `Debit Card`, `Credit Card`, `Online Payment`).
   - Search transactions, filter by trip, category, payment method, and date range, and sort by date or amount.
   - Edit existing records or delete with confirmation.

4. **Advanced Analytics (`Analytics`)**
   - 6 synchronized interactive Plotly charts:
     1. Category-wise Spending Donut Chart
     2. Monthly Spending Analysis Bar Chart
     3. Daily Spending Trend Line/Area Chart (with cumulative toggle)
     4. Trip Comparison Horizontal Bar Chart
     5. Planned Budget vs Actual Spending Grouped Bar Chart
     6. Payment Method Analysis Chart
   - Dynamic filters for Trips, Categories, and Date Range.

5. **Smart Expense Insights (`Smart Insights`)**
   - Statistical metrics calculated directly from SQLite records via Pandas and NumPy: highest/lowest categories, average daily spend, mean/median/standard deviation, peak transaction, and weekday vs. weekend split.
   - **IQR Anomaly Detection**: Flags high-value spending outliers exceeding $Q_3 + 1.5 \times \text{IQR}$.
   - **Run-Rate Budget Projections**: Estimates total expenditure for ongoing trips and computes safe remaining daily spending allowances.
   - Categorized diagnostic and cost-control recommendation cards.

6. **Reports & Exports (`Reports`)**
   - Generate Trip-wise, Category-wise, Monthly, or Detailed Transaction reports over custom date ranges and trip scopes.
   - Export filtered datasets as **CSV** or formatted multi-sheet **Excel (`.xlsx`)** workbooks (`Executive Summary`, `Report View`, `Category Totals`, `Transactions`).

7. **Settings & Sample Data (`Settings`)**
   - Persisted currency formatting (`INR ₹` default, plus `USD`, `EUR`, `GBP`, `JPY`, `AUD`, `CAD`, `SGD`) and date format preferences.
   - SQLite storage diagnostics (path, file size, record counts).
   - Optional one-click Sample Data Generator (4 realistic trips, 28 transactions).
   - Safeguarded database reset requiring explicit checkbox and `RESET` phrase confirmation.

---

## Technologies Used

| Layer | Technology |
| :--- | :--- |
| **Language** | Python 3.13 |
| **Frontend & Routing** | Streamlit + Custom CSS (`assets/styles.css`) |
| **Database** | SQLite 3 (with Foreign Key enforcement & parameterized queries) |
| **Data & Statistics** | Pandas, NumPy |
| **Visualizations** | Plotly |
| **Exports & Assets** | OpenPyXL (Excel), Pillow (Logo & Image handling) |
| **Testing** | Pytest, Streamlit `AppTest` |

---

## Folder Structure

```text
Travel_Expense_Manager/
├── app.py                     # Main Streamlit entry point & sidebar navigation
├── database.py                # SQLite schema, validation, CRUD, settings & sample data
├── analytics.py               # Pandas aggregations & Plotly chart builders
├── insights.py                # Statistical engine, IQR anomaly detection & recommendations
├── utils.py                   # Currency/date formatters & CSV/Excel export builders
├── ui_components.py           # Shared SaaS UI components (KPI cards, badges, headers)
├── requirements.txt           # Project Python dependencies
├── README.md                  # Documentation
├── .gitignore
├── .streamlit/
│   └── config.toml            # Dark theme & custom navigation configuration
├── assets/
│   ├── styles.css             # Dark navy & deep purple SaaS theme stylesheet
│   └── logo.png               # Application brand icon
├── pages/
│   ├── __init__.py
│   ├── dashboard.py           # Overview Dashboard
│   ├── trips.py               # My Trips & Add New Trip
│   ├── expenses.py            # Expense Manager
│   ├── analytics_page.py      # Interactive Analytics
│   ├── insights_page.py       # Smart Insights
│   ├── reports.py             # Reports & Downloads
│   └── settings.py            # Settings & Maintenance
├── data/
│   ├── .gitkeep
│   └── travel_expenses.db     # Local SQLite database (created automatically on launch)
└── tests/
    ├── test_database.py       # Database CRUD, validation & FK cascade tests
    ├── test_analytics.py      # KPI, Plotly, IQR insights & export tests
    └── test_app_ui.py         # End-to-end Streamlit AppTest rendering across all 8 pages
```

---

## Database Architecture

The local SQLite database (`data/travel_expenses.db`) enforces referential integrity (`PRAGMA foreign_keys = ON`) across three tables:

1. **`trips`**: `trip_id` (PK), `trip_name`, `destination`, `start_date`, `end_date`, `budget` (`>= 0`), `description`, `status` (`Planned | Ongoing | Completed`), `created_at`.
2. **`expenses`**: `expense_id` (PK), `trip_id` (FK -> `trips.trip_id` `ON DELETE CASCADE`), `expense_date`, `expense_title`, `amount` (`> 0`), `category`, `payment_method`, `description`, `created_at`.
3. **`app_settings`**: `key` (PK), `value` — persists currency (`INR`), date format, and profile display preferences across restarts.

---

## Installation & Setup (Windows PowerShell)

1. **Navigate to the project directory:**
   ```powershell
   cd C:\Users\Admin\Downloads\Travel_Expense_Manager
   ```

2. **Create and activate a Python virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   python -m pip install -r requirements.txt
   ```

---

## How to Run the Application

From the project root in Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Or if your virtual environment is activated:

```powershell
streamlit run app.py
```

The application will initialize `data/travel_expenses.db` automatically and open in your browser at `http://localhost:8501`.

---

## Running Automated Tests

Run the full Pytest suite (database CRUD, analytics, IQR insights, CSV/Excel exports, and end-to-end Streamlit UI rendering):

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Application Screenshots

*(Add captures from your live demo session in this section for portfolio presentation)*

- **Overview Dashboard**: KPI summary cards, spending trajectories, category donut chart, and budget progress bars.
- **Analytics & Smart Insights**: Interactive 6-chart grid, IQR outlier ledger, and budget burn-rate recommendations.
- **Trip & Expense Management**: Searchable trip cards, transaction filtering, and multi-sheet Excel reporting.

---

## Future Improvements

- Multi-currency trip conversion using configurable exchange rates per trip.
- Receipt image attachment storage and preview inside the Expense Manager.
- Recurring itinerary templates and collaborative shared trip budgets.
- Automated PDF executive summary report generation alongside CSV and Excel.
