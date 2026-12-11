# Finsight

**Smart Finance. Better Decisions.**

Finsight is a modern personal finance analytics web application built with **Python**, **Flask**, **SQLite**, **Bootstrap 5**, and **Chart.js**. It enables users to securely track income and expenses, monitor monthly total and category-wise budgets, inspect interactive financial charts, and export monthly financial reports as CSV files.

---

## Features

- **User Authentication**: Registration, login, logout, session-based access control, and secure password hashing with Werkzeug. Each user's financial data is strictly isolated.
- **Interactive Dashboard**:
  - Live KPIs for **Total Income**, **Total Expenses**, **Current Balance**, **Monthly Savings**, and **Budget Utilization**.
  - **Income vs Expense** grouped bar chart (last 6 months).
  - **Monthly Financial Trend** line chart (income, expenses, and net savings).
  - **Expense Categories** doughnut chart (toggleable between current month and all-time).
  - Monthly financial summary and recent transaction feed.
- **Transaction Management**: Add, edit, and delete income/expense transactions with search, date range filtering, type filtering, category filtering, form validation, and confirmation modals.
- **Budget Tracking**: Set total monthly budgets and category-wise limits, track real-time utilization progress bars, view remaining balances, receive exceeded/near-limit alerts, and compare planned vs actual spending via charts.
- **Financial Reports & CSV Export**: Generate monthly income, expense, savings, and category breakdown reports for any month and year, with one-click CSV download.
- **Notifications & Profile**: Real-time budget alerts, goal deadline alerts, and recent activity notifications in the top bar, plus a profile page to update personal details, currency preference (`USD`, `INR`, `EUR`, `GBP`), and password.
- **Investment Portfolio Overview (Milestone 2)**: Dynamic KPI cards for **Total Investment Value**, **Total Invested Amount**, **Overall Returns**, and **Today's Change** (based on manual/prior recorded market prices), plus Top Holdings sorted by value.
- **Investment Holdings**: Full CRUD (`Add`, `Edit`, `Delete`, `Search`, `Filter`, and quick manual price update) across **Equity**, **Mutual Funds**, **Debt**, **Gold**, and **Cash** with automatic Invested Amount, Market Value, P&L, and Return % calculations.
- **Investment Transactions (Buy & Sell)**: Record, edit, delete, search, and filter Buy/Sell orders. Buying automatically increases holdings (weighted average cost); selling decreases holdings while preventing overselling beyond owned quantity.
- **Asset Allocation & Portfolio Performance**: Chart.js doughnut chart displaying Total Portfolio Value in the center with a 5-category allocation table, plus a 6-month Portfolio Performance line chart featuring an optional **NIFTY 50 (Sample Benchmark)** toggle (clearly separated static sample reference data).
- **Financial Goals & Contributions**: Create, edit, and delete goals (*Retirement*, *Home Purchase*, *Education*, *Travel*, *Emergency Fund*, *Custom Goal*), add savings contributions with history tracking, monitor progress bars, and view approaching/overdue deadline warnings.
- **Accounts & Combined Analytics**: Unified Net Worth view combining cash ledger balance, investment holdings, and goal savings, alongside cross-module savings vs portfolio analytics.

---

## Project Structure

```text
finsight/
├── app.py                  # Flask routes, auth, analytics, investments, goals & CSV export
├── database.py             # SQLite schema initialization & CRUD/transaction helpers
├── requirements.txt        # Python dependencies
├── README.md               # Setup and usage documentation
├── static/
│   ├── css/
│   │   └── style.css       # Dark navy, blue, purple & cyan SaaS styling
│   └── js/
│       └── script.js       # Interactive UI & Chart.js visualizations
└── templates/
    ├── base.html           # Shared sidebar, topbar, notifications & modals
    ├── login.html
    ├── register.html
    ├── dashboard.html
    ├── transactions.html
    ├── add_transaction.html
    ├── edit_transaction.html
    ├── budgets.html
    ├── reports.html
    ├── profile.html
    ├── investments_overview.html
    ├── investments_holdings.html
    ├── holding_form.html
    ├── investment_transactions.html
    ├── investment_tx_form.html
    ├── investment_allocation.html
    ├── investment_performance.html
    ├── goals.html
    ├── goal_form.html
    ├── accounts.html
    └── analytics.html
```

---

## Setup Instructions (Windows)

Make sure **Python 3.10+** is installed on your machine.

### 1. Open the Project Folder

```powershell
cd C:\path\to\finsight
```

### 2. Create a Virtual Environment

```powershell
python -m venv .venv
```

### 3. Activate the Virtual Environment

In **PowerShell**:

```powershell
.venv\Scripts\Activate.ps1
```

In **Command Prompt (CMD)**:

```cmd
.venv\Scripts\activate.bat
```

### 4. Install Python Dependencies

```powershell
pip install -r requirements.txt
```

### 5. Run the Flask Application

```powershell
python app.py
```

The SQLite database (`finsight.db`) is created automatically on first startup.

### 6. Open in Browser

Navigate to:

```text
http://127.0.0.1:5000
```

Create a new account on the **Register** page to start tracking your finances.
