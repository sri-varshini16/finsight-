"""
Finsight – Finance Analytics Platform for Financial Reporting and Budget Tracking.

Main Flask application containing routes, authentication, validation,
analytics computations, budget tracking, and CSV report exporting.
"""

import calendar
import csv
from datetime import date, datetime, timedelta
from functools import wraps
import hashlib
import io
import os
import re
import secrets

from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

import database

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY", "finsight-dev-secret-key-change-in-production"
)
app.config["DATABASE"] = os.environ.get("FINSIGHT_DB", database.DEFAULT_DB_PATH)

# Supported transaction categories
INCOME_CATEGORIES = [
    "Salary",
    "Freelance",
    "Business",
    "Investments",
    "Bonus",
    "Rental Income",
    "Gift",
    "Other Income",
]

EXPENSE_CATEGORIES = [
    "Housing & Rent",
    "Food & Dining",
    "Transportation",
    "Utilities & Bills",
    "Entertainment",
    "Shopping",
    "Healthcare",
    "Education",
    "Travel",
    "Insurance",
    "Subscriptions",
    "Other Expense",
]

ALL_CATEGORIES = INCOME_CATEGORIES + EXPENSE_CATEGORIES

# Milestone 2: Investment & Goal categories
ASSET_CATEGORIES = [
    "Equity",
    "Mutual Funds",
    "Debt",
    "Gold",
    "Cash",
]

GOAL_CATEGORIES = [
    "Retirement",
    "Home Purchase",
    "Education",
    "Travel",
    "Emergency Fund",
    "Custom Goal",
]

# Clearly separated static sample benchmark series (NOT live market data).
# Represents illustrative 6-month NIFTY 50 monthly index movement (base 100).
SAMPLE_NIFTY50_INDEX_SERIES = [100.0, 101.6, 100.8, 103.2, 104.9, 106.5]

CURRENCIES = {
    "USD": "$",
    "INR": "₹",
    "EUR": "€",
    "GBP": "£",
}

MONTH_NAMES = [(m, calendar.month_name[m]) for m in range(1, 13)]


def get_db_path():
    """Return the configured SQLite database path."""
    return app.config["DATABASE"]


# Automatically create tables when the application starts
database.init_db(get_db_path())


# ---------------------------------------------------------------------------
# Template filters, decorators, and global context
# ---------------------------------------------------------------------------

@app.template_filter("currency")
def currency_filter(value, currency_code="USD"):
    """Format a numeric amount with the user's selected currency symbol."""
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        amount = 0.0
    symbol = CURRENCIES.get(currency_code, "$")
    if amount < 0:
        return f"-{symbol}{abs(amount):,.2f}"
    return f"{symbol}{amount:,.2f}"


def login_required(view):
    """Protect routes so only authenticated users can access them."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        user_id = session.get("user_id")
        if not user_id:
            flash("Please log in to access your financial workspace.", "warning")
            return redirect(url_for("login"))

        user = database.get_user_by_id(user_id, db_path=get_db_path())
        if user is None:
            session.clear()
            flash("Your session has expired. Please log in again.", "warning")
            return redirect(url_for("login"))

        return view(*args, **kwargs)

    return wrapped_view


def get_recent_months(count=6, ref_date=None):
    """Return a chronological list of (year, month) tuples ending at ref_date."""
    ref = ref_date or date.today()
    year = ref.year
    month = ref.month
    months = []
    for _ in range(count):
        months.append((year, month))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    months.reverse()
    return months


def parse_period_args(source):
    """Parse and clamp month and year values from query or form data."""
    today = date.today()
    try:
        month = int(source.get("month", today.month))
        if month < 1 or month > 12:
            month = today.month
    except (TypeError, ValueError):
        month = today.month

    try:
        year = int(source.get("year", today.year))
        if year < 2000 or year > 2100:
            year = today.year
    except (TypeError, ValueError):
        year = today.year

    return month, year


def build_budget_overview(user_id, month, year):
    """Compute budget progress, remaining amounts, and warnings for a period."""
    db_path = get_db_path()
    budgets = database.get_budgets_for_period(user_id, month, year, db_path=db_path)
    expense_rows = database.get_category_breakdown(
        user_id, tx_type="Expense", month=month, year=year, db_path=db_path
    )
    period_totals = database.get_transaction_totals(
        user_id, month=month, year=year, db_path=db_path
    )

    spent_by_category = {row["category"]: float(row["total"]) for row in expense_rows}
    total_spent = period_totals["total_expense"]

    total_budget = None
    category_budgets = []
    budgeted_categories = set()

    for b in budgets:
        planned = float(b["amount"])
        if b["category"] == "Total":
            spent = total_spent
        else:
            spent = spent_by_category.get(b["category"], 0.0)
            budgeted_categories.add(b["category"])

        remaining = planned - spent
        raw_percent = (spent / planned * 100) if planned > 0 else 0.0
        bar_percent = min(raw_percent, 100.0)

        if spent > planned:
            status = "exceeded"
        elif raw_percent >= 80:
            status = "warning"
        else:
            status = "healthy"

        item = {
            "id": b["id"],
            "category": b["category"],
            "planned": planned,
            "spent": spent,
            "remaining": remaining,
            "raw_percent": round(raw_percent, 1),
            "bar_percent": round(bar_percent, 1),
            "status": status,
        }

        if b["category"] == "Total":
            total_budget = item
        else:
            category_budgets.append(item)

    # Identify categories with spending that do not have a dedicated budget yet
    unbudgeted_spending = [
        {"category": row["category"], "spent": float(row["total"])}
        for row in expense_rows
        if row["category"] not in budgeted_categories
    ]

    # Effective overall budget for utilization metrics:
    # Use explicit 'Total' budget if set, otherwise sum of category budgets.
    if total_budget is not None:
        effective_planned = total_budget["planned"]
        effective_percent = total_budget["raw_percent"]
        effective_remaining = total_budget["remaining"]
        effective_status = total_budget["status"]
    elif category_budgets:
        effective_planned = sum(item["planned"] for item in category_budgets)
        effective_percent = round(
            (total_spent / effective_planned * 100) if effective_planned > 0 else 0.0,
            1,
        )
        effective_remaining = effective_planned - total_spent
        if total_spent > effective_planned:
            effective_status = "exceeded"
        elif effective_percent >= 80:
            effective_status = "warning"
        else:
            effective_status = "healthy"
    else:
        effective_planned = 0.0
        effective_percent = 0.0
        effective_remaining = 0.0
        effective_status = "none"

    return {
        "total_budget": total_budget,
        "category_budgets": category_budgets,
        "unbudgeted_spending": unbudgeted_spending,
        "total_spent": total_spent,
        "effective_planned": effective_planned,
        "effective_percent": effective_percent,
        "effective_remaining": effective_remaining,
        "effective_status": effective_status,
    }


def build_notifications(user_id):
    """Build budget threshold alerts and recent transaction notifications."""
    today = date.today()
    db_path = get_db_path()
    notifications = []

    budget_info = build_budget_overview(user_id, today.month, today.year)
    if budget_info["total_budget"]:
        tb = budget_info["total_budget"]
        if tb["status"] == "exceeded":
            notifications.append(
                {
                    "level": "danger",
                    "icon": "fa-triangle-exclamation",
                    "title": "Monthly Budget Exceeded",
                    "message": (
                        f"Total spending reached {tb['raw_percent']}% of your "
                        f"{calendar.month_name[today.month]} budget."
                    ),
                }
            )
        elif tb["status"] == "warning":
            notifications.append(
                {
                    "level": "warning",
                    "icon": "fa-bell",
                    "title": "Approaching Monthly Limit",
                    "message": f"You have used {tb['raw_percent']}% of your monthly budget.",
                }
            )

    for cb in budget_info["category_budgets"]:
        if cb["status"] == "exceeded":
            notifications.append(
                {
                    "level": "danger",
                    "icon": "fa-circle-exclamation",
                    "title": f"{cb['category']} Over Budget",
                    "message": f"Used {cb['raw_percent']}% of planned category limit.",
                }
            )
        elif cb["status"] == "warning":
            notifications.append(
                {
                    "level": "warning",
                    "icon": "fa-gauge-high",
                    "title": f"{cb['category']} Near Limit",
                    "message": f"Used {cb['raw_percent']}% of planned category limit.",
                }
            )

    recent = database.get_transactions(user_id, limit=3, db_path=db_path)
    user = database.get_user_by_id(user_id, db_path=db_path)
    curr = user["currency"] if user else "USD"

    # Approaching / overdue financial goal notifications
    goals_summary = build_goals_summary(user_id)
    for g in goals_summary["goals"]:
        if g["is_overdue"]:
            notifications.append(
                {
                    "level": "danger",
                    "icon": "fa-flag-checkered",
                    "title": f"Goal Target Passed: {g['goal_name']}",
                    "message": f"{g['progress_pct']}% funded. {currency_filter(g['remaining'], curr)} remaining.",
                }
            )
        elif g["is_approaching"]:
            notifications.append(
                {
                    "level": "warning",
                    "icon": "fa-hourglass-half",
                    "title": f"Goal Deadline Soon: {g['goal_name']}",
                    "message": f"{g['days_remaining']} day(s) left ({g['progress_pct']}% funded).",
                }
            )

    for tx in recent:
        sign = "+" if tx["type"] == "Income" else "-"
        notifications.append(
            {
                "level": "info" if tx["type"] == "Income" else "primary",
                "icon": "fa-arrow-trend-up" if tx["type"] == "Income" else "fa-receipt",
                "title": f"Recent {tx['type']}: {tx['title']}",
                "message": f"{sign}{currency_filter(tx['amount'], curr)} on {tx['date']} ({tx['category']})",
            }
        )

    return notifications


@app.context_processor
def inject_global_context():
    """Inject current user, currency, and notifications into all Jinja2 templates."""
    today = date.today()
    user_id = session.get("user_id")
    current_user = None
    notifications = []

    if user_id:
        current_user = database.get_user_by_id(user_id, db_path=get_db_path())
        if current_user:
            notifications = build_notifications(user_id)

    alert_count = sum(1 for n in notifications if n["level"] in ("danger", "warning"))
    badge_count = len(notifications) if alert_count == 0 else alert_count

    return {
        "current_user": current_user,
        "currency_code": current_user["currency"] if current_user else "USD",
        "currency_symbol": CURRENCIES.get(
            current_user["currency"] if current_user else "USD", "$"
        ),
        "currencies": CURRENCIES,
        "notifications": notifications,
        "alert_count": alert_count,
        "notification_badge": badge_count,
        "current_year": today.year,
        "current_month": today.month,
        "month_names": MONTH_NAMES,
        "income_categories": INCOME_CATEGORIES,
        "expense_categories": EXPENSE_CATEGORIES,
        "all_categories": ALL_CATEGORIES,
        "asset_categories": ASSET_CATEGORIES,
        "goal_categories": GOAL_CATEGORIES,
    }


def validate_transaction_form(form_data):
    """Validate transaction form inputs and return (cleaned_data, errors)."""
    title = (form_data.get("title") or "").strip()
    amount_raw = (form_data.get("amount") or "").strip()
    tx_type = (form_data.get("type") or "").strip()
    category = (form_data.get("category") or "").strip()
    tx_date = (form_data.get("date") or "").strip()
    description = (form_data.get("description") or "").strip()

    errors = {}

    if not title:
        errors["title"] = "Transaction title is required."
    elif len(title) > 100:
        errors["title"] = "Title must be 100 characters or fewer."

    amount = 0.0
    if not amount_raw:
        errors["amount"] = "Amount is required."
    else:
        try:
            amount = float(amount_raw)
            if amount <= 0:
                errors["amount"] = "Amount must be greater than zero."
        except ValueError:
            errors["amount"] = "Please enter a valid numeric amount."

    if tx_type not in ("Income", "Expense"):
        errors["type"] = "Please select Income or Expense."

    valid_cats = INCOME_CATEGORIES if tx_type == "Income" else EXPENSE_CATEGORIES
    if not category:
        errors["category"] = "Please select a category."
    elif tx_type in ("Income", "Expense") and category not in valid_cats:
        errors["category"] = f"Please select a valid {tx_type.lower()} category."

    if not tx_date:
        errors["date"] = "Transaction date is required."
    else:
        try:
            datetime.strptime(tx_date, "%Y-%m-%d")
        except ValueError:
            errors["date"] = "Please enter a valid date (YYYY-MM-DD)."

    if len(description) > 500:
        errors["description"] = "Description must be 500 characters or fewer."

    cleaned = {
        "title": title,
        "amount": amount_raw if "amount" in errors else round(amount, 2),
        "type": tx_type,
        "category": category,
        "date": tx_date,
        "description": description,
    }
    return cleaned, errors


# ---------------------------------------------------------------------------
# Milestone 2: Investment & Goal Analytics Helpers
# ---------------------------------------------------------------------------

def compute_holding_metrics(row):
    """Compute invested amount, market value, profit/loss, return %, and today's change."""
    qty = float(row["quantity"])
    purchase_price = float(row["purchase_price"])
    current_price = float(row["current_price"])
    previous_close = float(row["previous_close"] or current_price)

    invested_amount = qty * purchase_price
    current_value = qty * current_price
    profit_loss = current_value - invested_amount
    return_pct = (profit_loss / invested_amount * 100) if invested_amount > 0 else 0.0

    prev_value = qty * previous_close
    todays_change = current_value - prev_value
    todays_change_pct = (todays_change / prev_value * 100) if prev_value > 0 else 0.0

    return {
        "id": row["id"],
        "name": row["name"],
        "asset_type": row["asset_type"],
        "quantity": round(qty, 4),
        "purchase_price": round(purchase_price, 2),
        "current_price": round(current_price, 2),
        "previous_close": round(previous_close, 2),
        "purchase_date": row["purchase_date"],
        "notes": row["notes"] or "",
        "invested_amount": round(invested_amount, 2),
        "current_value": round(current_value, 2),
        "profit_loss": round(profit_loss, 2),
        "return_pct": round(return_pct, 2),
        "todays_change": round(todays_change, 2),
        "todays_change_pct": round(todays_change_pct, 2),
    }


def build_portfolio_summary(user_id, search="", asset_type=""):
    """Calculate dynamic portfolio summary, top holdings, and 5-category allocation."""
    db_path = get_db_path()
    all_rows = database.get_investments(user_id, include_zero=True, db_path=db_path)
    all_holdings = [compute_holding_metrics(r) for r in all_rows]

    # Overall metrics across all holdings
    total_invested = sum(h["invested_amount"] for h in all_holdings)
    total_value = sum(h["current_value"] for h in all_holdings)
    overall_returns = total_value - total_invested
    overall_return_pct = (
        (overall_returns / total_invested * 100) if total_invested > 0 else 0.0
    )

    prev_total_value = sum(h["quantity"] * h["previous_close"] for h in all_holdings)
    todays_change = total_value - prev_total_value
    todays_change_pct = (
        (todays_change / prev_total_value * 100) if prev_total_value > 0 else 0.0
    )

    # Filtered holdings for Holdings view if search/asset_type supplied
    if search or asset_type:
        filtered_rows = database.get_investments(
            user_id, search=search, asset_type=asset_type, include_zero=True, db_path=db_path
        )
        filtered_holdings = [compute_holding_metrics(r) for r in filtered_rows]
    else:
        filtered_holdings = all_holdings

    active_holdings = [h for h in all_holdings if h["quantity"] > 0]
    top_holdings = sorted(
        active_holdings, key=lambda h: h["current_value"], reverse=True
    )

    # Asset allocation across the 5 required categories
    alloc_map = {
        cat: {"category": cat, "count": 0, "invested": 0.0, "current_value": 0.0}
        for cat in ASSET_CATEGORIES
    }
    for h in active_holdings:
        bucket = alloc_map[h["asset_type"]]
        bucket["count"] += 1
        bucket["invested"] += h["invested_amount"]
        bucket["current_value"] += h["current_value"]

    asset_allocation = []
    for cat in ASSET_CATEGORIES:
        item = alloc_map[cat]
        inv = round(item["invested"], 2)
        val = round(item["current_value"], 2)
        pl = round(val - inv, 2)
        ret_pct = round((pl / inv * 100) if inv > 0 else 0.0, 2)
        alloc_pct = round((val / total_value * 100) if total_value > 0 else 0.0, 1)
        asset_allocation.append(
            {
                "category": cat,
                "count": item["count"],
                "invested": inv,
                "current_value": val,
                "profit_loss": pl,
                "return_pct": ret_pct,
                "allocation_pct": alloc_pct,
            }
        )

    return {
        "holdings": filtered_holdings,
        "all_holdings": all_holdings,
        "active_holdings": active_holdings,
        "top_holdings": top_holdings,
        "active_count": len(active_holdings),
        "total_invested": round(total_invested, 2),
        "total_value": round(total_value, 2),
        "overall_returns": round(overall_returns, 2),
        "overall_return_pct": round(overall_return_pct, 2),
        "todays_change": round(todays_change, 2),
        "todays_change_pct": round(todays_change_pct, 2),
        "asset_allocation": asset_allocation,
    }


def build_portfolio_performance(user_id):
    """
    Build 6-month portfolio performance timeline from user holdings, snapshots,
    and investment transactions, plus a clearly separated sample NIFTY 50 benchmark.
    """
    db_path = get_db_path()
    today = date.today()
    recent_months = get_recent_months(6, ref_date=today)
    portfolio = build_portfolio_summary(user_id)
    snapshots = database.get_portfolio_snapshots(user_id, db_path=db_path)
    inv_txs = database.get_investment_transactions(user_id, db_path=db_path)

    # Index latest snapshot per YYYY-MM
    snapshot_by_month = {}
    for s in snapshots:
        period = s["snapshot_date"][:7]
        snapshot_by_month[period] = {
            "invested": float(s["total_invested"]),
            "value": float(s["total_value"]),
        }

    # Build monthly net cash invested timeline from holdings + transactions
    months_data = []
    labels = []
    values_series = []
    invested_series = []
    return_pct_series = []

    current_period = f"{today.year:04d}-{today.month:02d}"

    for idx, (y, m) in enumerate(recent_months):
        period = f"{y:04d}-{m:02d}"
        label = f"{calendar.month_abbr[m]} {y}"
        labels.append(label)

        if period == current_period:
            inv_amt = portfolio["total_invested"]
            val_amt = portfolio["total_value"]
        elif period in snapshot_by_month:
            inv_amt = snapshot_by_month[period]["invested"]
            val_amt = snapshot_by_month[period]["value"]
        else:
            # Reconstruct historical cost basis up to end of this month from holdings/txs
            days_in_m = calendar.monthrange(y, m)[1]
            cutoff = f"{y:04d}-{m:02d}-{days_in_m:02d}"
            if inv_txs:
                net_buy = sum(
                    float(t["total_amount"])
                    for t in inv_txs
                    if t["tx_date"] <= cutoff and t["tx_type"] == "Buy"
                )
                net_sell = sum(
                    float(t["total_amount"])
                    for t in inv_txs
                    if t["tx_date"] <= cutoff and t["tx_type"] == "Sell"
                )
                inv_amt = max(0.0, net_buy - net_sell)
            else:
                inv_amt = sum(
                    h["invested_amount"]
                    for h in portfolio["active_holdings"]
                    if h["purchase_date"] <= cutoff
                )
            val_amt = inv_amt

        gain = round(val_amt - inv_amt, 2)
        ret_pct = round((gain / inv_amt * 100) if inv_amt > 0 else 0.0, 2)

        prev_val = values_series[-1] if values_series else val_amt
        monthly_change = round(val_amt - prev_val, 2) if idx > 0 else 0.0
        monthly_change_pct = (
            round((monthly_change / prev_val * 100), 2) if idx > 0 and prev_val > 0 else 0.0
        )

        values_series.append(round(val_amt, 2))
        invested_series.append(round(inv_amt, 2))
        return_pct_series.append(ret_pct)

        months_data.append(
            {
                "label": label,
                "period": period,
                "invested": round(inv_amt, 2),
                "value": round(val_amt, 2),
                "gain": gain,
                "return_pct": ret_pct,
                "monthly_change": monthly_change,
                "monthly_change_pct": monthly_change_pct,
            }
        )

    # Separately compute NIFTY 50 Sample Benchmark curve scaled to user's invested base
    non_zero_invested = [v for v in invested_series if v > 0]
    benchmark_base = non_zero_invested[0] if non_zero_invested else 10000.0
    nifty_sample_values = [
        round(benchmark_base * (idx_val / 100.0), 2)
        for idx_val in SAMPLE_NIFTY50_INDEX_SERIES
    ]
    nifty_sample_returns = [
        round(idx_val - 100.0, 2) for idx_val in SAMPLE_NIFTY50_INDEX_SERIES
    ]

    return {
        "labels": labels,
        "values": values_series,
        "invested": invested_series,
        "return_pct": return_pct_series,
        "nifty_sample_values": nifty_sample_values,
        "nifty_sample_returns": nifty_sample_returns,
        "monthly_rows": months_data,
        "portfolio": portfolio,
    }


def build_goals_summary(user_id):
    """Compute progress, remaining amounts, and approaching-deadline warnings for goals."""
    db_path = get_db_path()
    rows = database.get_goals(user_id, db_path=db_path)
    today = date.today()
    goals = []

    for r in rows:
        target = float(r["target_amount"])
        saved = float(r["current_savings"])
        monthly_contrib = float(r["monthly_contribution"])
        progress_pct = round((saved / target * 100) if target > 0 else 0.0, 1)
        bar_pct = min(progress_pct, 100.0)
        remaining = round(max(target - saved, 0.0), 2)
        is_completed = saved >= target

        try:
            target_dt = datetime.strptime(r["target_date"], "%Y-%m-%d").date()
            days_remaining = (target_dt - today).days
        except ValueError:
            days_remaining = 999

        is_approaching = (not is_completed) and (0 <= days_remaining <= 30)
        is_overdue = (not is_completed) and (days_remaining < 0)

        goals.append(
            {
                "id": r["id"],
                "goal_name": r["goal_name"],
                "goal_category": r["goal_category"],
                "target_amount": round(target, 2),
                "current_savings": round(saved, 2),
                "monthly_contribution": round(monthly_contrib, 2),
                "target_date": r["target_date"],
                "description": r["description"] or "",
                "progress_pct": progress_pct,
                "bar_pct": round(bar_pct, 1),
                "remaining": remaining,
                "is_completed": is_completed,
                "days_remaining": days_remaining,
                "is_approaching": is_approaching,
                "is_overdue": is_overdue,
            }
        )

    total_target = sum(g["target_amount"] for g in goals)
    total_saved = sum(g["current_savings"] for g in goals)
    overall_pct = round((total_saved / total_target * 100) if total_target > 0 else 0.0, 1)
    approaching_count = sum(1 for g in goals if g["is_approaching"] or g["is_overdue"])
    completed_count = sum(1 for g in goals if g["is_completed"])

    return {
        "goals": goals,
        "total_target": round(total_target, 2),
        "total_saved": round(total_saved, 2),
        "overall_progress_pct": overall_pct,
        "approaching_count": approaching_count,
        "completed_count": completed_count,
        "goal_count": len(goals),
    }


def validate_holding_form(form_data):
    """Validate add/edit investment holding form data."""
    name = (form_data.get("name") or "").strip()
    asset_type = (form_data.get("asset_type") or "").strip()
    qty_raw = (form_data.get("quantity") or "").strip()
    purchase_raw = (form_data.get("purchase_price") or "").strip()
    current_raw = (form_data.get("current_price") or "").strip()
    purchase_date = (form_data.get("purchase_date") or "").strip()
    notes = (form_data.get("notes") or "").strip()

    errors = {}
    if not name or len(name) > 100:
        errors["name"] = "Investment name is required (max 100 characters)."

    if asset_type not in ASSET_CATEGORIES:
        errors["asset_type"] = "Please select a valid asset category."

    qty = 0.0
    try:
        qty = float(qty_raw)
        if qty < 0:
            errors["quantity"] = "Quantity cannot be negative."
    except ValueError:
        errors["quantity"] = "Please enter a valid numeric quantity."

    purchase_price = 0.0
    try:
        purchase_price = float(purchase_raw)
        if purchase_price < 0:
            errors["purchase_price"] = "Purchase price cannot be negative."
    except ValueError:
        errors["purchase_price"] = "Please enter a valid purchase price."

    current_price = 0.0
    try:
        current_price = float(current_raw)
        if current_price < 0:
            errors["current_price"] = "Current price cannot be negative."
    except ValueError:
        errors["current_price"] = "Please enter a valid current price."

    if not purchase_date:
        errors["purchase_date"] = "Purchase date is required."
    else:
        try:
            datetime.strptime(purchase_date, "%Y-%m-%d")
        except ValueError:
            errors["purchase_date"] = "Please enter a valid date (YYYY-MM-DD)."

    if len(notes) > 400:
        errors["notes"] = "Notes must be 400 characters or fewer."

    cleaned = {
        "name": name,
        "asset_type": asset_type,
        "quantity": qty_raw if "quantity" in errors else qty,
        "purchase_price": purchase_raw if "purchase_price" in errors else purchase_price,
        "current_price": current_raw if "current_price" in errors else current_price,
        "purchase_date": purchase_date,
        "notes": notes,
    }
    return cleaned, errors


def validate_investment_tx_form(form_data, is_edit=False):
    """Validate buy/sell investment transaction inputs."""
    tx_type = (form_data.get("tx_type") or "").strip()
    investment_id = (form_data.get("investment_id") or "").strip()
    investment_name = (form_data.get("investment_name") or "").strip()
    asset_type = (form_data.get("asset_type") or "").strip()
    qty_raw = (form_data.get("quantity") or "").strip()
    price_raw = (form_data.get("price") or "").strip()
    tx_date = (form_data.get("tx_date") or "").strip()
    notes = (form_data.get("notes") or "").strip()

    errors = {}

    if tx_type not in ("Buy", "Sell"):
        errors["tx_type"] = "Please select Buy or Sell."

    if not is_edit:
        if not investment_id and not investment_name:
            errors["investment_name"] = "Select an existing holding or enter an investment name."
        if not investment_id and asset_type not in ASSET_CATEGORIES:
            errors["asset_type"] = "Please select a valid asset category."

    qty = 0.0
    try:
        qty = float(qty_raw)
        if qty <= 0:
            errors["quantity"] = "Quantity must be greater than zero."
    except ValueError:
        errors["quantity"] = "Please enter a valid numeric quantity."

    price = 0.0
    try:
        price = float(price_raw)
        if price < 0:
            errors["price"] = "Price cannot be negative."
    except ValueError:
        errors["price"] = "Please enter a valid unit price."

    if not tx_date:
        errors["tx_date"] = "Transaction date is required."
    else:
        try:
            datetime.strptime(tx_date, "%Y-%m-%d")
        except ValueError:
            errors["tx_date"] = "Please enter a valid date (YYYY-MM-DD)."

    cleaned = {
        "tx_type": tx_type,
        "investment_id": investment_id,
        "investment_name": investment_name,
        "asset_type": asset_type,
        "quantity": qty_raw if "quantity" in errors else qty,
        "price": price_raw if "price" in errors else price,
        "tx_date": tx_date,
        "notes": notes,
    }
    return cleaned, errors


def validate_goal_form(form_data):
    """Validate financial goal creation/editing form inputs."""
    goal_name = (form_data.get("goal_name") or "").strip()
    goal_category = (form_data.get("goal_category") or "").strip()
    target_raw = (form_data.get("target_amount") or "").strip()
    saved_raw = (form_data.get("current_savings") or "0").strip()
    monthly_raw = (form_data.get("monthly_contribution") or "0").strip()
    target_date = (form_data.get("target_date") or "").strip()
    description = (form_data.get("description") or "").strip()

    errors = {}
    if not goal_name or len(goal_name) > 100:
        errors["goal_name"] = "Goal name is required (max 100 characters)."

    if goal_category not in GOAL_CATEGORIES:
        errors["goal_category"] = "Please select a valid goal category."

    target_amount = 0.0
    try:
        target_amount = float(target_raw)
        if target_amount <= 0:
            errors["target_amount"] = "Target amount must be greater than zero."
    except ValueError:
        errors["target_amount"] = "Please enter a valid target amount."

    current_savings = 0.0
    try:
        current_savings = float(saved_raw or 0)
        if current_savings < 0:
            errors["current_savings"] = "Current savings cannot be negative."
    except ValueError:
        errors["current_savings"] = "Please enter a valid savings amount."

    monthly_contribution = 0.0
    try:
        monthly_contribution = float(monthly_raw or 0)
        if monthly_contribution < 0:
            errors["monthly_contribution"] = "Monthly contribution cannot be negative."
    except ValueError:
        errors["monthly_contribution"] = "Please enter a valid monthly contribution."

    if not target_date:
        errors["target_date"] = "Target date is required."
    else:
        try:
            datetime.strptime(target_date, "%Y-%m-%d")
        except ValueError:
            errors["target_date"] = "Please enter a valid date (YYYY-MM-DD)."

    if len(description) > 500:
        errors["description"] = "Description must be 500 characters or fewer."

    cleaned = {
        "goal_name": goal_name,
        "goal_category": goal_category,
        "target_amount": target_raw if "target_amount" in errors else round(target_amount, 2),
        "current_savings": saved_raw if "current_savings" in errors else round(current_savings, 2),
        "monthly_contribution": monthly_raw if "monthly_contribution" in errors else round(monthly_contribution, 2),
        "target_date": target_date,
        "description": description,
    }
    return cleaned, errors


# ---------------------------------------------------------------------------
# Authentication routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Redirect authenticated users to the dashboard, otherwise to login."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user account."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    form_data = {"full_name": "", "email": "", "currency": "USD"}
    errors = {}

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        currency = (request.form.get("currency") or "USD").strip().upper()
        if currency not in CURRENCIES:
            currency = "USD"

        form_data = {"full_name": full_name, "email": email, "currency": currency}

        if len(full_name) < 2:
            errors["full_name"] = "Full name must be at least 2 characters."

        if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errors["email"] = "Please enter a valid email address."
        elif database.get_user_by_email(email, db_path=get_db_path()):
            errors["email"] = "An account with this email already exists."

        if len(password) < 6:
            errors["password"] = "Password must be at least 6 characters long."

        if password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        if not errors:
            password_hash = generate_password_hash(password)
            user_id = database.create_user(
                full_name, email, password_hash, currency=currency, db_path=get_db_path()
            )
            session.clear()
            session["user_id"] = user_id
            flash(f"Welcome to Finsight, {full_name}! Your account is ready.", "success")
            return redirect(url_for("dashboard"))

    return render_template("register.html", form_data=form_data, errors=errors)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user using email and password."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    email_value = ""
    errors = {}

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        email_value = email

        if not email:
            errors["email"] = "Email is required."
        if not password:
            errors["password"] = "Password is required."

        if not errors:
            user = database.get_user_by_email(email, db_path=get_db_path())
            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session["user_id"] = user["id"]
                flash(f"Welcome back, {user['full_name']}!", "success")
                return redirect(url_for("dashboard"))
            flash("Invalid email or password. Please try again.", "danger")

    return render_template("login.html", email=email_value, errors=errors)


@app.route("/logout")
def logout():
    """Log out the current user and clear session data."""
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("login"))


def _hash_reset_token(raw_token):
    """Return the SHA-256 hex digest for a password reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Generate a single-use, time-limited password reset link for a registered email."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    email_value = ""
    errors = {}
    reset_url = None

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        email_value = email

        if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errors["email"] = "Please enter a valid email address."
        else:
            user = database.get_user_by_email(email, db_path=get_db_path())
            if user is None:
                errors["email"] = "No account found with that email address."
            else:
                raw_token = secrets.token_urlsafe(32)
                token_hash = _hash_reset_token(raw_token)
                expires_at = (datetime.now() + timedelta(minutes=15)).isoformat()
                database.create_password_reset_token(
                    user["id"], token_hash, expires_at, db_path=get_db_path()
                )
                reset_url = url_for("reset_password", token=raw_token, _external=True)
                flash(
                    "Password reset link generated. It expires in 15 minutes.",
                    "success",
                )

    return render_template(
        "forgot_password.html",
        email=email_value,
        errors=errors,
        reset_url=reset_url,
    )


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """Verify a password reset token and allow the user to set a new password."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    db_path = get_db_path()
    token_hash = _hash_reset_token(token)
    reset_record = database.get_valid_password_reset(
        token_hash, datetime.now().isoformat(), db_path=db_path
    )

    if reset_record is None:
        flash(
            "This password reset link is invalid or has expired. Please request a new one.",
            "danger",
        )
        return redirect(url_for("forgot_password"))

    errors = {}
    if request.method == "POST":
        new_password = request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if len(new_password) < 6:
            errors["new_password"] = "New password must be at least 6 characters long."

        if new_password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        if not errors:
            new_hash = generate_password_hash(new_password)
            database.consume_password_reset(
                reset_record["id"],
                reset_record["user_id"],
                new_hash,
                db_path=db_path,
            )
            flash(
                "Your password has been reset successfully. You can now sign in.",
                "success",
            )
            return redirect(url_for("login"))

    return render_template(
        "reset_password.html",
        token=token,
        user_email=reset_record["email"],
        errors=errors,
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    """Render the main financial analytics dashboard."""
    user_id = session["user_id"]
    db_path = get_db_path()
    today = date.today()

    # Overall financial totals
    overall_totals = database.get_transaction_totals(user_id, db_path=db_path)
    total_income = overall_totals["total_income"]
    total_expenses = overall_totals["total_expense"]
    current_balance = total_income - total_expenses

    # Current month totals & savings
    monthly_totals = database.get_transaction_totals(
        user_id, month=today.month, year=today.year, db_path=db_path
    )
    monthly_income = monthly_totals["total_income"]
    monthly_expenses = monthly_totals["total_expense"]
    monthly_savings = monthly_income - monthly_expenses
    savings_rate = (
        round((monthly_savings / monthly_income) * 100, 1) if monthly_income > 0 else 0.0
    )

    # Budget utilization for the current month
    budget_overview = build_budget_overview(user_id, today.month, today.year)

    # Recent transactions
    recent_transactions = database.get_transactions(user_id, limit=6, db_path=db_path)

    # 6-month trend & Income vs Expense data
    recent_months = get_recent_months(6, ref_date=today)
    monthly_map = database.get_monthly_series(user_id, recent_months, db_path=db_path)

    month_labels = []
    income_series = []
    expense_series = []
    savings_series = []
    for y, m in recent_months:
        key = f"{y:04d}-{m:02d}"
        month_labels.append(f"{calendar.month_abbr[m]} {y}")
        inc = monthly_map.get(key, {}).get("income", 0.0)
        exp = monthly_map.get(key, {}).get("expense", 0.0)
        income_series.append(round(inc, 2))
        expense_series.append(round(exp, 2))
        savings_series.append(round(inc - exp, 2))

    # Expense category doughnut chart (both all-time & current month for live toggle)
    all_expense_cats = database.get_category_breakdown(
        user_id, tx_type="Expense", db_path=db_path
    )
    month_expense_cats = database.get_category_breakdown(
        user_id, tx_type="Expense", month=today.month, year=today.year, db_path=db_path
    )

    top_expense_category = (
        month_expense_cats[0]
        if month_expense_cats
        else (all_expense_cats[0] if all_expense_cats else None)
    )

    chart_payload = {
        "months": month_labels,
        "income": income_series,
        "expenses": expense_series,
        "savings": savings_series,
        "categoriesAll": {
            "labels": [row["category"] for row in all_expense_cats],
            "values": [round(float(row["total"]), 2) for row in all_expense_cats],
        },
        "categoriesMonth": {
            "labels": [row["category"] for row in month_expense_cats],
            "values": [round(float(row["total"]), 2) for row in month_expense_cats],
        },
    }

    # Investment & Financial Goals summary for integrated Dashboard
    portfolio_summary = build_portfolio_summary(user_id)
    goals_summary = build_goals_summary(user_id)

    return render_template(
        "dashboard.html",
        total_income=total_income,
        total_expenses=total_expenses,
        current_balance=current_balance,
        monthly_income=monthly_income,
        monthly_expenses=monthly_expenses,
        monthly_savings=monthly_savings,
        savings_rate=savings_rate,
        monthly_tx_count=monthly_totals["transaction_count"],
        total_tx_count=overall_totals["transaction_count"],
        budget_overview=budget_overview,
        recent_transactions=recent_transactions,
        top_expense_category=top_expense_category,
        chart_payload=chart_payload,
        current_month_name=calendar.month_name[today.month],
        portfolio_summary=portfolio_summary,
        goals_summary=goals_summary,
    )


# ---------------------------------------------------------------------------
# Transaction management
# ---------------------------------------------------------------------------

@app.route("/transactions")
@login_required
def transactions():
    """Display searchable and filterable transaction history."""
    user_id = session["user_id"]
    search = (request.args.get("search") or "").strip()
    tx_type = (request.args.get("type") or "").strip()
    category = (request.args.get("category") or "").strip()
    start_date = (request.args.get("start_date") or "").strip()
    end_date = (request.args.get("end_date") or "").strip()

    rows = database.get_transactions(
        user_id,
        search=search,
        tx_type=tx_type,
        category=category,
        start_date=start_date,
        end_date=end_date,
        db_path=get_db_path(),
    )

    filtered_income = sum(float(r["amount"]) for r in rows if r["type"] == "Income")
    filtered_expense = sum(float(r["amount"]) for r in rows if r["type"] == "Expense")

    filters = {
        "search": search,
        "type": tx_type,
        "category": category,
        "start_date": start_date,
        "end_date": end_date,
    }
    has_filters = any(filters.values())

    return render_template(
        "transactions.html",
        transactions=rows,
        filters=filters,
        has_filters=has_filters,
        filtered_income=filtered_income,
        filtered_expense=filtered_expense,
        filtered_net=filtered_income - filtered_expense,
    )


@app.route("/transactions/add", methods=["GET", "POST"])
@login_required
def add_transaction():
    """Create a new income or expense transaction."""
    user_id = session["user_id"]
    default_type = request.args.get("type", "Expense")
    if default_type not in ("Income", "Expense"):
        default_type = "Expense"

    form_data = {
        "title": "",
        "amount": "",
        "type": default_type,
        "category": "",
        "date": date.today().isoformat(),
        "description": "",
    }
    errors = {}

    if request.method == "POST":
        form_data, errors = validate_transaction_form(request.form)
        if not errors:
            database.add_transaction(
                user_id=user_id,
                title=form_data["title"],
                amount=form_data["amount"],
                tx_type=form_data["type"],
                category=form_data["category"],
                date=form_data["date"],
                description=form_data["description"],
                db_path=get_db_path(),
            )
            flash(f"{form_data['type']} '{form_data['title']}' added successfully.", "success")

            # Notify immediately if an expense pushes a monthly budget over limit
            if form_data["type"] == "Expense":
                tx_dt = datetime.strptime(form_data["date"], "%Y-%m-%d")
                b_info = build_budget_overview(user_id, tx_dt.month, tx_dt.year)
                for cb in b_info["category_budgets"]:
                    if cb["category"] == form_data["category"] and cb["status"] == "exceeded":
                        flash(
                            f"Budget alert: {cb['category']} spending is now at {cb['raw_percent']}% of your {calendar.month_name[tx_dt.month]} budget.",
                            "warning",
                        )
                        break

            return redirect(url_for("transactions"))

    return render_template("add_transaction.html", form_data=form_data, errors=errors)


@app.route("/transactions/edit/<int:transaction_id>", methods=["GET", "POST"])
@login_required
def edit_transaction(transaction_id):
    """Edit an existing transaction owned by the current user."""
    user_id = session["user_id"]
    tx = database.get_transaction_by_id(transaction_id, user_id, db_path=get_db_path())
    if tx is None:
        flash("Transaction not found or you do not have permission to edit it.", "danger")
        return redirect(url_for("transactions"))

    form_data = {
        "title": tx["title"],
        "amount": f"{float(tx['amount']):.2f}",
        "type": tx["type"],
        "category": tx["category"],
        "date": tx["date"],
        "description": tx["description"] or "",
    }
    errors = {}

    if request.method == "POST":
        form_data, errors = validate_transaction_form(request.form)
        if not errors:
            database.update_transaction(
                transaction_id=transaction_id,
                user_id=user_id,
                title=form_data["title"],
                amount=form_data["amount"],
                tx_type=form_data["type"],
                category=form_data["category"],
                date=form_data["date"],
                description=form_data["description"],
                db_path=get_db_path(),
            )
            flash(f"Transaction '{form_data['title']}' updated successfully.", "success")
            return redirect(url_for("transactions"))

    return render_template(
        "edit_transaction.html",
        transaction_id=transaction_id,
        form_data=form_data,
        errors=errors,
    )


@app.route("/transactions/delete/<int:transaction_id>", methods=["POST"])
@login_required
def delete_transaction(transaction_id):
    """Delete a transaction owned by the current user."""
    user_id = session["user_id"]
    deleted = database.delete_transaction(
        transaction_id, user_id, db_path=get_db_path()
    )
    if deleted:
        flash("Transaction deleted successfully.", "success")
    else:
        flash("Transaction not found or could not be deleted.", "danger")
    return redirect(url_for("transactions"))


# ---------------------------------------------------------------------------
# Budget management
# ---------------------------------------------------------------------------

@app.route("/budgets", methods=["GET", "POST"])
@login_required
def budgets():
    """Manage monthly total and category-wise budgets."""
    user_id = session["user_id"]
    month, year = parse_period_args(request.values)
    errors = {}

    if request.method == "POST":
        category = (request.form.get("category") or "").strip()
        amount_raw = (request.form.get("amount") or "").strip()

        if category != "Total" and category not in EXPENSE_CATEGORIES:
            errors["category"] = "Please select Total Budget or a valid expense category."

        amount = 0.0
        if not amount_raw:
            errors["amount"] = "Budget amount is required."
        else:
            try:
                amount = float(amount_raw)
                if amount <= 0:
                    errors["amount"] = "Budget amount must be greater than zero."
            except ValueError:
                errors["amount"] = "Please enter a valid numeric amount."

        if not errors:
            database.upsert_budget(
                user_id=user_id,
                category=category,
                amount=round(amount, 2),
                month=month,
                year=year,
                db_path=get_db_path(),
            )
            label = "Total Monthly Budget" if category == "Total" else f"{category} budget"
            flash(
                f"{label} for {calendar.month_name[month]} {year} saved successfully.",
                "success",
            )
            return redirect(url_for("budgets", month=month, year=year))

    overview = build_budget_overview(user_id, month, year)

    # Chart data comparing Planned vs Actual for categories with budgets
    budget_chart_data = {
        "labels": [cb["category"] for cb in overview["category_budgets"]],
        "planned": [round(cb["planned"], 2) for cb in overview["category_budgets"]],
        "actual": [round(cb["spent"], 2) for cb in overview["category_budgets"]],
    }

    year_options = list(range(date.today().year - 3, date.today().year + 3))

    return render_template(
        "budgets.html",
        selected_month=month,
        selected_year=year,
        selected_month_name=calendar.month_name[month],
        year_options=year_options,
        overview=overview,
        budget_chart_data=budget_chart_data,
        errors=errors,
    )


@app.route("/budgets/delete/<int:budget_id>", methods=["POST"])
@login_required
def delete_budget(budget_id):
    """Delete a budget entry owned by the current user."""
    user_id = session["user_id"]
    month, year = parse_period_args(request.form)
    deleted = database.delete_budget(budget_id, user_id, db_path=get_db_path())
    if deleted:
        flash("Budget removed successfully.", "success")
    else:
        flash("Budget entry not found.", "danger")
    return redirect(url_for("budgets", month=month, year=year))


# ---------------------------------------------------------------------------
# Financial reports & CSV export
# ---------------------------------------------------------------------------

def build_report_data(user_id, month, year):
    """Compile monthly income, expense, savings, and category report metrics."""
    db_path = get_db_path()
    period_totals = database.get_transaction_totals(
        user_id, month=month, year=year, db_path=db_path
    )
    monthly_income = period_totals["total_income"]
    monthly_expense = period_totals["total_expense"]
    monthly_savings = monthly_income - monthly_expense
    savings_rate = (
        round((monthly_savings / monthly_income) * 100, 1) if monthly_income > 0 else 0.0
    )

    # Previous month comparison
    prev_month = month - 1 if month > 1 else 12
    prev_year = year if month > 1 else year - 1
    prev_totals = database.get_transaction_totals(
        user_id, month=prev_month, year=prev_year, db_path=db_path
    )

    income_rows = database.get_category_breakdown(
        user_id, tx_type="Income", month=month, year=year, db_path=db_path
    )
    expense_rows = database.get_category_breakdown(
        user_id, tx_type="Expense", month=month, year=year, db_path=db_path
    )

    income_breakdown = [
        {
            "category": r["category"],
            "total": float(r["total"]),
            "count": int(r["count"]),
            "share": round((float(r["total"]) / monthly_income) * 100, 1)
            if monthly_income > 0
            else 0.0,
        }
        for r in income_rows
    ]

    expense_breakdown = [
        {
            "category": r["category"],
            "total": float(r["total"]),
            "count": int(r["count"]),
            "share": round((float(r["total"]) / monthly_expense) * 100, 1)
            if monthly_expense > 0
            else 0.0,
        }
        for r in expense_rows
    ]

    period_prefix = f"{year:04d}-{month:02d}"
    days_in_month = calendar.monthrange(year, month)[1]
    period_transactions = database.get_transactions(
        user_id,
        start_date=f"{period_prefix}-01",
        end_date=f"{period_prefix}-{days_in_month:02d}",
        db_path=db_path,
    )

    budget_overview = build_budget_overview(user_id, month, year)

    return {
        "month": month,
        "year": year,
        "month_name": calendar.month_name[month],
        "monthly_income": monthly_income,
        "monthly_expense": monthly_expense,
        "monthly_savings": monthly_savings,
        "savings_rate": savings_rate,
        "transaction_count": period_totals["transaction_count"],
        "prev_month_name": calendar.month_name[prev_month],
        "prev_year": prev_year,
        "prev_income": prev_totals["total_income"],
        "prev_expense": prev_totals["total_expense"],
        "income_breakdown": income_breakdown,
        "expense_breakdown": expense_breakdown,
        "transactions": period_transactions,
        "budget_overview": budget_overview,
    }


@app.route("/reports")
@login_required
def reports():
    """Render monthly financial reports and visual comparisons."""
    user_id = session["user_id"]
    month, year = parse_period_args(request.args)
    report = build_report_data(user_id, month, year)

    report_chart_data = {
        "comparison": {
            "labels": [
                f"{report['prev_month_name']} {report['prev_year']}",
                f"{report['month_name']} {year}",
            ],
            "income": [round(report["prev_income"], 2), round(report["monthly_income"], 2)],
            "expenses": [round(report["prev_expense"], 2), round(report["monthly_expense"], 2)],
        },
        "expenseCategories": {
            "labels": [item["category"] for item in report["expense_breakdown"]],
            "values": [round(item["total"], 2) for item in report["expense_breakdown"]],
        },
    }

    year_options = list(range(date.today().year - 4, date.today().year + 2))

    return render_template(
        "reports.html",
        report=report,
        report_chart_data=report_chart_data,
        selected_month=month,
        selected_year=year,
        year_options=year_options,
    )


@app.route("/reports/export")
@login_required
def export_report_csv():
    """Export the selected month's financial report as a downloadable CSV file."""
    user_id = session["user_id"]
    month, year = parse_period_args(request.args)
    report = build_report_data(user_id, month, year)
    user = database.get_user_by_id(user_id, db_path=get_db_path())
    currency_code = user["currency"] if user else "USD"

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["Finsight Financial Report"])
    writer.writerow(["Period", f"{report['month_name']} {year}"])
    writer.writerow(["Account Holder", user["full_name"] if user else ""])
    writer.writerow(["Currency", currency_code])
    writer.writerow([])

    writer.writerow(["Monthly Summary", "Amount"])
    writer.writerow(["Total Income", f"{report['monthly_income']:.2f}"])
    writer.writerow(["Total Expenses", f"{report['monthly_expense']:.2f}"])
    writer.writerow(["Net Savings", f"{report['monthly_savings']:.2f}"])
    writer.writerow(["Savings Rate (%)", f"{report['savings_rate']:.1f}%"])
    writer.writerow([])

    writer.writerow(["Category-wise Expense Breakdown", "Transactions", "Amount", "Share (%)"])
    if report["expense_breakdown"]:
        for item in report["expense_breakdown"]:
            writer.writerow(
                [item["category"], item["count"], f"{item['total']:.2f}", f"{item['share']:.1f}%"]
            )
    else:
        writer.writerow(["No expenses recorded for this period", 0, "0.00", "0.0%"])
    writer.writerow([])

    writer.writerow(["Transaction ID", "Date", "Title", "Type", "Category", "Amount", "Description"])
    if report["transactions"]:
        for tx in report["transactions"]:
            writer.writerow(
                [
                    tx["id"],
                    tx["date"],
                    tx["title"],
                    tx["type"],
                    tx["category"],
                    f"{float(tx['amount']):.2f}",
                    tx["description"] or "",
                ]
            )
    else:
        writer.writerow(["-", "-", "No transactions in this period", "-", "-", "0.00", ""])

    csv_content = output.getvalue()
    filename = f"finsight_report_{year:04d}_{month:02d}.csv"

    return Response(
        csv_content,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Profile management
# ---------------------------------------------------------------------------

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update user profile details or change password."""
    user_id = session["user_id"]
    db_path = get_db_path()
    user = database.get_user_by_id(user_id, db_path=db_path)
    errors = {}

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_profile":
            full_name = (request.form.get("full_name") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            currency = (request.form.get("currency") or "USD").strip().upper()
            if currency not in CURRENCIES:
                currency = "USD"

            if len(full_name) < 2:
                errors["full_name"] = "Full name must be at least 2 characters."

            if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                errors["email"] = "Please enter a valid email address."
            else:
                existing = database.get_user_by_email(email, db_path=db_path)
                if existing and existing["id"] != user_id:
                    errors["email"] = "That email address is already in use."

            if not errors:
                database.update_user_profile(
                    user_id, full_name, email, currency, db_path=db_path
                )
                flash("Profile updated successfully.", "success")
                return redirect(url_for("profile"))

        elif action == "change_password":
            current_password = request.form.get("current_password") or ""
            new_password = request.form.get("new_password") or ""
            confirm_password = request.form.get("confirm_password") or ""

            if not check_password_hash(user["password_hash"], current_password):
                errors["current_password"] = "Current password is incorrect."

            if len(new_password) < 6:
                errors["new_password"] = "New password must be at least 6 characters long."

            if new_password != confirm_password:
                errors["confirm_password"] = "New passwords do not match."

            if not errors:
                database.update_user_password(
                    user_id, generate_password_hash(new_password), db_path=db_path
                )
                flash("Password changed successfully.", "success")
                return redirect(url_for("profile"))

    stats = database.get_transaction_totals(user_id, db_path=db_path)
    budget_count = database.count_user_budgets(user_id, db_path=db_path)
    investment_count = database.count_user_investments(user_id, db_path=db_path)
    goal_count = database.count_user_goals(user_id, db_path=db_path)

    return render_template(
        "profile.html",
        user=user,
        stats=stats,
        budget_count=budget_count,
        investment_count=investment_count,
        goal_count=goal_count,
        errors=errors,
    )


# ---------------------------------------------------------------------------
# Milestone 2: Investment Portfolio Routes
# ---------------------------------------------------------------------------

@app.route("/investments")
@login_required
def investments_overview():
    """Render Investment Portfolio Overview with KPIs, charts, top holdings, and goals."""
    user_id = session["user_id"]
    perf = build_portfolio_performance(user_id)
    portfolio = perf["portfolio"]
    goals_summary = build_goals_summary(user_id)

    allocation_chart_data = {
        "labels": [a["category"] for a in portfolio["asset_allocation"] if a["current_value"] > 0],
        "values": [a["current_value"] for a in portfolio["asset_allocation"] if a["current_value"] > 0],
        "totalValue": portfolio["total_value"],
    }

    performance_chart_data = {
        "labels": perf["labels"],
        "values": perf["values"],
        "invested": perf["invested"],
        "niftySample": perf["nifty_sample_values"],
    }

    return render_template(
        "investments_overview.html",
        portfolio=portfolio,
        allocation_chart_data=allocation_chart_data,
        performance_chart_data=performance_chart_data,
        goals_summary=goals_summary,
    )


@app.route("/investments/holdings")
@login_required
def investment_holdings():
    """Display searchable and filterable investment holdings."""
    user_id = session["user_id"]
    search = (request.args.get("search") or "").strip()
    asset_type = (request.args.get("asset_type") or "").strip()

    portfolio = build_portfolio_summary(user_id, search=search, asset_type=asset_type)
    filters = {"search": search, "asset_type": asset_type}

    return render_template(
        "investments_holdings.html",
        portfolio=portfolio,
        holdings=portfolio["holdings"],
        filters=filters,
        has_filters=bool(search or asset_type),
    )


@app.route("/investments/holdings/add", methods=["GET", "POST"])
@login_required
def add_holding():
    """Add a new investment holding."""
    user_id = session["user_id"]
    form_data = {
        "name": "",
        "asset_type": "Equity",
        "quantity": "",
        "purchase_price": "",
        "current_price": "",
        "purchase_date": date.today().isoformat(),
        "notes": "",
    }
    errors = {}

    if request.method == "POST":
        form_data, errors = validate_holding_form(request.form)
        if not errors:
            database.create_investment(
                user_id=user_id,
                name=form_data["name"],
                asset_type=form_data["asset_type"],
                quantity=form_data["quantity"],
                purchase_price=form_data["purchase_price"],
                current_price=form_data["current_price"],
                purchase_date=form_data["purchase_date"],
                notes=form_data["notes"],
                db_path=get_db_path(),
            )
            flash(f"Holding '{form_data['name']}' added to your portfolio.", "success")
            return redirect(url_for("investment_holdings"))

    return render_template(
        "holding_form.html",
        mode="add",
        form_data=form_data,
        errors=errors,
    )


@app.route("/investments/holdings/edit/<int:investment_id>", methods=["GET", "POST"])
@login_required
def edit_holding(investment_id):
    """Edit an existing investment holding owned by the current user."""
    user_id = session["user_id"]
    holding = database.get_investment_by_id(investment_id, user_id, db_path=get_db_path())
    if holding is None:
        flash("Investment holding not found.", "danger")
        return redirect(url_for("investment_holdings"))

    form_data = {
        "name": holding["name"],
        "asset_type": holding["asset_type"],
        "quantity": f"{float(holding['quantity']):g}",
        "purchase_price": f"{float(holding['purchase_price']):.2f}",
        "current_price": f"{float(holding['current_price']):.2f}",
        "purchase_date": holding["purchase_date"],
        "notes": holding["notes"] or "",
    }
    errors = {}

    if request.method == "POST":
        form_data, errors = validate_holding_form(request.form)
        if not errors:
            database.update_investment(
                investment_id=investment_id,
                user_id=user_id,
                name=form_data["name"],
                asset_type=form_data["asset_type"],
                quantity=form_data["quantity"],
                purchase_price=form_data["purchase_price"],
                current_price=form_data["current_price"],
                purchase_date=form_data["purchase_date"],
                notes=form_data["notes"],
                db_path=get_db_path(),
            )
            flash(f"Holding '{form_data['name']}' updated successfully.", "success")
            return redirect(url_for("investment_holdings"))

    return render_template(
        "holding_form.html",
        mode="edit",
        investment_id=investment_id,
        form_data=form_data,
        errors=errors,
    )


@app.route("/investments/holdings/price/<int:investment_id>", methods=["POST"])
@login_required
def update_holding_price(investment_id):
    """Manually update current market price for a holding."""
    user_id = session["user_id"]
    raw_price = (request.form.get("current_price") or "").strip()
    try:
        new_price = float(raw_price)
        if new_price < 0:
            raise ValueError("Negative price")
    except ValueError:
        flash("Please enter a valid non-negative market price.", "danger")
        return redirect(url_for("investment_holdings"))

    updated = database.update_investment_price(
        investment_id, user_id, round(new_price, 2), db_path=get_db_path()
    )
    if updated:
        flash("Market price updated and portfolio metrics recalculated.", "success")
    else:
        flash("Investment holding not found.", "danger")
    return redirect(url_for("investment_holdings"))


@app.route("/investments/holdings/delete/<int:investment_id>", methods=["POST"])
@login_required
def delete_holding(investment_id):
    """Delete an investment holding owned by the current user."""
    user_id = session["user_id"]
    deleted = database.delete_investment(investment_id, user_id, db_path=get_db_path())
    if deleted:
        flash("Investment holding deleted successfully.", "success")
    else:
        flash("Investment holding not found.", "danger")
    return redirect(url_for("investment_holdings"))


# ---------------------------------------------------------------------------
# Milestone 2: Investment Transactions (Buy / Sell) Routes
# ---------------------------------------------------------------------------

@app.route("/investments/transactions")
@login_required
def investment_transactions():
    """Display searchable and filterable investment buy/sell transaction history."""
    user_id = session["user_id"]
    search = (request.args.get("search") or "").strip()
    asset_type = (request.args.get("asset_type") or "").strip()
    tx_type = (request.args.get("tx_type") or "").strip()
    start_date = (request.args.get("start_date") or "").strip()
    end_date = (request.args.get("end_date") or "").strip()

    rows = database.get_investment_transactions(
        user_id,
        search=search,
        asset_type=asset_type,
        tx_type=tx_type,
        start_date=start_date,
        end_date=end_date,
        db_path=get_db_path(),
    )

    total_bought = sum(float(r["total_amount"]) for r in rows if r["tx_type"] == "Buy")
    total_sold = sum(float(r["total_amount"]) for r in rows if r["tx_type"] == "Sell")

    filters = {
        "search": search,
        "asset_type": asset_type,
        "tx_type": tx_type,
        "start_date": start_date,
        "end_date": end_date,
    }

    return render_template(
        "investment_transactions.html",
        transactions=rows,
        filters=filters,
        has_filters=any(filters.values()),
        total_bought=total_bought,
        total_sold=total_sold,
    )


@app.route("/investments/transactions/add", methods=["GET", "POST"])
@login_required
def add_investment_transaction():
    """Record a Buy or Sell investment transaction and update holdings."""
    user_id = session["user_id"]
    db_path = get_db_path()
    holdings = database.get_investments(user_id, include_zero=True, db_path=db_path)

    default_tx_type = request.args.get("tx_type", "Buy")
    if default_tx_type not in ("Buy", "Sell"):
        default_tx_type = "Buy"

    form_data = {
        "tx_type": default_tx_type,
        "investment_id": "",
        "investment_name": "",
        "asset_type": "Equity",
        "quantity": "",
        "price": "",
        "tx_date": date.today().isoformat(),
        "notes": "",
    }
    errors = {}

    if request.method == "POST":
        form_data, errors = validate_investment_tx_form(request.form, is_edit=False)
        if not errors:
            inv_id = int(form_data["investment_id"]) if form_data["investment_id"] else None
            success, message, _ = database.execute_investment_transaction(
                user_id=user_id,
                tx_type=form_data["tx_type"],
                investment_name=form_data["investment_name"],
                asset_type=form_data["asset_type"],
                quantity=form_data["quantity"],
                price=form_data["price"],
                tx_date=form_data["tx_date"],
                investment_id=inv_id,
                notes=form_data["notes"],
                db_path=db_path,
            )
            if success:
                flash(message, "success")
                return redirect(url_for("investment_transactions"))
            flash(message, "danger")

    return render_template(
        "investment_tx_form.html",
        mode="add",
        holdings=holdings,
        form_data=form_data,
        errors=errors,
    )


@app.route("/investments/transactions/edit/<int:tx_id>", methods=["GET", "POST"])
@login_required
def edit_investment_transaction(tx_id):
    """Edit an existing investment transaction and reconcile holdings."""
    user_id = session["user_id"]
    db_path = get_db_path()
    tx = database.get_investment_transaction_by_id(tx_id, user_id, db_path=db_path)
    if tx is None:
        flash("Investment transaction not found.", "danger")
        return redirect(url_for("investment_transactions"))

    form_data = {
        "tx_type": tx["tx_type"],
        "investment_id": str(tx["investment_id"] or ""),
        "investment_name": tx["investment_name"],
        "asset_type": tx["asset_type"],
        "quantity": f"{float(tx['quantity']):g}",
        "price": f"{float(tx['price']):.2f}",
        "tx_date": tx["tx_date"],
        "notes": tx["notes"] or "",
    }
    errors = {}

    if request.method == "POST":
        form_data_post, errors = validate_investment_tx_form(request.form, is_edit=True)
        form_data.update(
            {
                "tx_type": form_data_post["tx_type"],
                "quantity": form_data_post["quantity"],
                "price": form_data_post["price"],
                "tx_date": form_data_post["tx_date"],
                "notes": form_data_post["notes"],
            }
        )
        if not errors:
            success, message = database.update_investment_transaction_record(
                tx_id=tx_id,
                user_id=user_id,
                tx_type=form_data_post["tx_type"],
                quantity=form_data_post["quantity"],
                price=form_data_post["price"],
                tx_date=form_data_post["tx_date"],
                notes=form_data_post["notes"],
                db_path=db_path,
            )
            if success:
                flash(message, "success")
                return redirect(url_for("investment_transactions"))
            flash(message, "danger")

    return render_template(
        "investment_tx_form.html",
        mode="edit",
        tx_id=tx_id,
        holdings=[],
        form_data=form_data,
        errors=errors,
    )


@app.route("/investments/transactions/delete/<int:tx_id>", methods=["POST"])
@login_required
def delete_investment_transaction(tx_id):
    """Delete an investment transaction and reverse its holding impact."""
    user_id = session["user_id"]
    success, message = database.delete_investment_transaction_record(
        tx_id, user_id, db_path=get_db_path()
    )
    flash(message, "success" if success else "danger")
    return redirect(url_for("investment_transactions"))


# ---------------------------------------------------------------------------
# Milestone 2: Asset Allocation & Portfolio Performance Routes
# ---------------------------------------------------------------------------

@app.route("/investments/allocation")
@login_required
def investment_allocation():
    """Display Asset Allocation doughnut chart and detailed breakdown table."""
    user_id = session["user_id"]
    portfolio = build_portfolio_summary(user_id)

    allocation_chart_data = {
        "labels": [a["category"] for a in portfolio["asset_allocation"] if a["current_value"] > 0],
        "values": [a["current_value"] for a in portfolio["asset_allocation"] if a["current_value"] > 0],
        "totalValue": portfolio["total_value"],
    }

    return render_template(
        "investment_allocation.html",
        portfolio=portfolio,
        allocation_chart_data=allocation_chart_data,
    )


@app.route("/investments/performance")
@login_required
def investment_performance():
    """Display Portfolio Performance over time with NIFTY 50 sample benchmark."""
    user_id = session["user_id"]
    perf = build_portfolio_performance(user_id)

    performance_chart_data = {
        "labels": perf["labels"],
        "values": perf["values"],
        "invested": perf["invested"],
        "returnPct": perf["return_pct"],
        "niftySample": perf["nifty_sample_values"],
        "niftySampleReturns": perf["nifty_sample_returns"],
    }

    return render_template(
        "investment_performance.html",
        perf=perf,
        portfolio=perf["portfolio"],
        performance_chart_data=performance_chart_data,
    )


# ---------------------------------------------------------------------------
# Milestone 2: Financial Goals Routes
# ---------------------------------------------------------------------------

@app.route("/goals")
@login_required
def goals():
    """Display Financial Goals progress cards, warnings, and contribution history."""
    user_id = session["user_id"]
    goals_summary = build_goals_summary(user_id)
    contributions = database.get_goal_contributions(user_id, limit=10, db_path=get_db_path())

    return render_template(
        "goals.html",
        goals_summary=goals_summary,
        contributions=contributions,
        today_str=date.today().isoformat(),
    )


@app.route("/goals/add", methods=["GET", "POST"])
@login_required
def add_goal():
    """Create a new financial goal."""
    user_id = session["user_id"]
    form_data = {
        "goal_name": "",
        "goal_category": "Emergency Fund",
        "target_amount": "",
        "current_savings": "0",
        "monthly_contribution": "0",
        "target_date": date.today().isoformat(),
        "description": "",
    }
    errors = {}

    if request.method == "POST":
        form_data, errors = validate_goal_form(request.form)
        if not errors:
            database.create_goal(
                user_id=user_id,
                goal_name=form_data["goal_name"],
                goal_category=form_data["goal_category"],
                target_amount=form_data["target_amount"],
                current_savings=form_data["current_savings"],
                monthly_contribution=form_data["monthly_contribution"],
                target_date=form_data["target_date"],
                description=form_data["description"],
                db_path=get_db_path(),
            )
            flash(f"Financial goal '{form_data['goal_name']}' created successfully.", "success")
            return redirect(url_for("goals"))

    return render_template(
        "goal_form.html",
        mode="add",
        form_data=form_data,
        errors=errors,
    )


@app.route("/goals/edit/<int:goal_id>", methods=["GET", "POST"])
@login_required
def edit_goal(goal_id):
    """Edit an existing financial goal owned by the current user."""
    user_id = session["user_id"]
    goal = database.get_goal_by_id(goal_id, user_id, db_path=get_db_path())
    if goal is None:
        flash("Financial goal not found.", "danger")
        return redirect(url_for("goals"))

    form_data = {
        "goal_name": goal["goal_name"],
        "goal_category": goal["goal_category"],
        "target_amount": f"{float(goal['target_amount']):.2f}",
        "current_savings": f"{float(goal['current_savings']):.2f}",
        "monthly_contribution": f"{float(goal['monthly_contribution']):.2f}",
        "target_date": goal["target_date"],
        "description": goal["description"] or "",
    }
    errors = {}

    if request.method == "POST":
        form_data, errors = validate_goal_form(request.form)
        if not errors:
            database.update_goal(
                goal_id=goal_id,
                user_id=user_id,
                goal_name=form_data["goal_name"],
                goal_category=form_data["goal_category"],
                target_amount=form_data["target_amount"],
                current_savings=form_data["current_savings"],
                monthly_contribution=form_data["monthly_contribution"],
                target_date=form_data["target_date"],
                description=form_data["description"],
                db_path=get_db_path(),
            )
            flash(f"Financial goal '{form_data['goal_name']}' updated successfully.", "success")
            return redirect(url_for("goals"))

    return render_template(
        "goal_form.html",
        mode="edit",
        goal_id=goal_id,
        form_data=form_data,
        errors=errors,
    )


@app.route("/goals/contribute/<int:goal_id>", methods=["POST"])
@login_required
def contribute_goal(goal_id):
    """Add savings money to a financial goal."""
    user_id = session["user_id"]
    amount_raw = (request.form.get("amount") or "").strip()
    contrib_date = (request.form.get("contribution_date") or date.today().isoformat()).strip()
    notes = (request.form.get("notes") or "").strip()

    try:
        amount = float(amount_raw)
        if amount <= 0:
            raise ValueError("Non-positive contribution")
    except ValueError:
        flash("Please enter a contribution amount greater than zero.", "danger")
        return redirect(url_for("goals"))

    try:
        datetime.strptime(contrib_date, "%Y-%m-%d")
    except ValueError:
        contrib_date = date.today().isoformat()

    ok = database.add_goal_contribution(
        goal_id=goal_id,
        user_id=user_id,
        amount=round(amount, 2),
        contribution_date=contrib_date,
        notes=notes,
        db_path=get_db_path(),
    )
    if ok:
        flash("Contribution added to your financial goal!", "success")
    else:
        flash("Financial goal not found.", "danger")
    return redirect(url_for("goals"))


@app.route("/goals/delete/<int:goal_id>", methods=["POST"])
@login_required
def delete_goal(goal_id):
    """Delete a financial goal owned by the current user."""
    user_id = session["user_id"]
    deleted = database.delete_goal(goal_id, user_id, db_path=get_db_path())
    if deleted:
        flash("Financial goal deleted successfully.", "success")
    else:
        flash("Financial goal not found.", "danger")
    return redirect(url_for("goals"))


# ---------------------------------------------------------------------------
# Milestone 2: Accounts & Combined Analytics Routes
# ---------------------------------------------------------------------------

@app.route("/accounts")
@login_required
def accounts():
    """Unified Net Worth & Accounts summary combining cash, investments, and goal savings."""
    user_id = session["user_id"]
    db_path = get_db_path()
    totals = database.get_transaction_totals(user_id, db_path=db_path)
    cash_balance = totals["total_income"] - totals["total_expense"]
    portfolio = build_portfolio_summary(user_id)
    goals_summary = build_goals_summary(user_id)

    net_worth = cash_balance + portfolio["total_value"]

    return render_template(
        "accounts.html",
        cash_balance=cash_balance,
        total_income=totals["total_income"],
        total_expenses=totals["total_expense"],
        portfolio=portfolio,
        goals_summary=goals_summary,
        net_worth=net_worth,
    )


@app.route("/analytics")
@login_required
def analytics():
    """Combined Financial Analytics across cash flow, investments, and goals."""
    user_id = session["user_id"]
    db_path = get_db_path()
    today = date.today()
    recent_months = get_recent_months(6, ref_date=today)
    monthly_map = database.get_monthly_series(user_id, recent_months, db_path=db_path)
    perf = build_portfolio_performance(user_id)
    goals_summary = build_goals_summary(user_id)
    totals = database.get_transaction_totals(user_id, db_path=db_path)

    labels = []
    cash_savings_series = []
    for y, m in recent_months:
        key = f"{y:04d}-{m:02d}"
        labels.append(f"{calendar.month_abbr[m]} {y}")
        inc = monthly_map.get(key, {}).get("income", 0.0)
        exp = monthly_map.get(key, {}).get("expense", 0.0)
        cash_savings_series.append(round(inc - exp, 2))

    analytics_chart_data = {
        "labels": labels,
        "cashSavings": cash_savings_series,
        "portfolioValue": perf["values"],
    }

    return render_template(
        "analytics.html",
        totals=totals,
        cash_balance=totals["total_income"] - totals["total_expense"],
        portfolio=perf["portfolio"],
        goals_summary=goals_summary,
        analytics_chart_data=analytics_chart_data,
    )


if __name__ == "__main__":
    database.init_db(get_db_path())
    app.run(debug=True, host="127.0.0.1", port=5000)
