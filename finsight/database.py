"""
Database setup and helper functions for Finsight.

Uses Python's built-in sqlite3 module to store users, transactions,
monthly budgets, investments, investment transactions, portfolio snapshots,
financial goals, and goal contributions with proper primary and foreign keys.
"""

from datetime import date as dt_date
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "finsight.db")


def get_db_connection(db_path=None):
    """Create and return a SQLite database connection with Row factory enabled."""
    target_path = db_path or DEFAULT_DB_PATH
    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    # Enforce foreign key constraints on every connection
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path=None):
    """Create the database tables automatically if they do not exist."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.cursor()

        # 1. Users table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                currency TEXT NOT NULL DEFAULT 'USD',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        # 2. Transactions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                type TEXT NOT NULL CHECK(type IN ('Income', 'Expense')),
                category TEXT NOT NULL,
                date TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )

        # 3. Budgets table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
                year INTEGER NOT NULL CHECK(year >= 2000),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                UNIQUE (user_id, category, month, year)
            );
            """
        )

        # Helpful indexes for common user queries
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_transactions_user_date
            ON transactions (user_id, date DESC);
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_budgets_user_period
            ON budgets (user_id, year, month);
            """
        )

        # 4. Investments (Holdings) table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS investments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                asset_type TEXT NOT NULL CHECK(asset_type IN ('Equity', 'Mutual Funds', 'Debt', 'Gold', 'Cash')),
                quantity REAL NOT NULL CHECK(quantity >= 0),
                purchase_price REAL NOT NULL CHECK(purchase_price >= 0),
                current_price REAL NOT NULL CHECK(current_price >= 0),
                previous_close REAL NOT NULL DEFAULT 0 CHECK(previous_close >= 0),
                purchase_date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )

        # 5. Investment Transactions table (Buy / Sell)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS investment_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                investment_id INTEGER,
                investment_name TEXT NOT NULL,
                asset_type TEXT NOT NULL CHECK(asset_type IN ('Equity', 'Mutual Funds', 'Debt', 'Gold', 'Cash')),
                tx_type TEXT NOT NULL CHECK(tx_type IN ('Buy', 'Sell')),
                quantity REAL NOT NULL CHECK(quantity > 0),
                price REAL NOT NULL CHECK(price >= 0),
                total_amount REAL NOT NULL CHECK(total_amount >= 0),
                tx_date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (investment_id) REFERENCES investments (id) ON DELETE SET NULL
            );
            """
        )

        # 6. Investment Snapshots table (Historical portfolio performance)
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS investment_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                snapshot_date TEXT NOT NULL,
                total_invested REAL NOT NULL DEFAULT 0,
                total_value REAL NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                UNIQUE (user_id, snapshot_date)
            );
            """
        )

        # 7. Financial Goals table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS financial_goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                goal_name TEXT NOT NULL,
                goal_category TEXT NOT NULL,
                target_amount REAL NOT NULL CHECK(target_amount > 0),
                current_savings REAL NOT NULL DEFAULT 0 CHECK(current_savings >= 0),
                monthly_contribution REAL NOT NULL DEFAULT 0 CHECK(monthly_contribution >= 0),
                target_date TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )

        # 8. Goal Contributions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS goal_contributions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                goal_id INTEGER NOT NULL,
                amount REAL NOT NULL CHECK(amount > 0),
                contribution_date TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (goal_id) REFERENCES financial_goals (id) ON DELETE CASCADE
            );
            """
        )

        # Indexes for Milestone 2 tables
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_investments_user
            ON investments (user_id, asset_type);
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_inv_tx_user_date
            ON investment_transactions (user_id, tx_date DESC);
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_inv_snapshots_user_date
            ON investment_snapshots (user_id, snapshot_date ASC);
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_goals_user_date
            ON financial_goals (user_id, target_date ASC);
            """
        )

        # 9. Password Resets table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS password_resets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
            """
        )

        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# User queries
# ---------------------------------------------------------------------------

def create_user(full_name, email, password_hash, currency="USD", db_path=None):
    """Insert a new user and return the created user ID."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO users (full_name, email, password_hash, currency)
            VALUES (?, ?, ?, ?)
            """,
            (full_name.strip(), email.strip().lower(), password_hash, currency),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_user_by_email(email, db_path=None):
    """Fetch a user record by email address."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id, db_path=None):
    """Fetch a user record by primary key ID."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def update_user_profile(user_id, full_name, email, currency, db_path=None):
    """Update a user's basic profile details."""
    conn = get_db_connection(db_path)
    try:
        conn.execute(
            """
            UPDATE users
            SET full_name = ?, email = ?, currency = ?
            WHERE id = ?
            """,
            (full_name.strip(), email.strip().lower(), currency, user_id),
        )
        conn.commit()
    finally:
        conn.close()


def update_user_password(user_id, new_password_hash, db_path=None):
    """Update a user's hashed password."""
    conn = get_db_connection(db_path)
    try:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (new_password_hash, user_id),
        )
        conn.commit()
    finally:
        conn.close()


def create_password_reset_token(user_id, token_hash, expires_at, db_path=None):
    """Store a single-use password reset token hash for a user."""
    conn = get_db_connection(db_path)
    try:
        # Invalidate any earlier unused reset tokens for this user
        conn.execute(
            "UPDATE password_resets SET used = 1 WHERE user_id = ? AND used = 0",
            (user_id,),
        )
        conn.execute(
            """
            INSERT INTO password_resets (user_id, token_hash, expires_at, used)
            VALUES (?, ?, ?, 0)
            """,
            (user_id, token_hash, expires_at),
        )
        conn.commit()
    finally:
        conn.close()


def get_valid_password_reset(token_hash, now_iso, db_path=None):
    """Fetch an unused, non-expired password reset record with user info."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            """
            SELECT pr.*, u.email, u.full_name
            FROM password_resets pr
            JOIN users u ON u.id = pr.user_id
            WHERE pr.token_hash = ? AND pr.used = 0 AND pr.expires_at > ?
            """,
            (token_hash, now_iso),
        ).fetchone()
    finally:
        conn.close()


def consume_password_reset(reset_id, user_id, new_password_hash, db_path=None):
    """Update the user's password and mark the reset token as used."""
    conn = get_db_connection(db_path)
    try:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (new_password_hash, user_id),
        )
        conn.execute(
            "UPDATE password_resets SET used = 1 WHERE id = ?",
            (reset_id,),
        )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Transaction queries
# ---------------------------------------------------------------------------

def add_transaction(user_id, title, amount, tx_type, category, date, description="", db_path=None):
    """Insert a new transaction for a user and return its ID."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO transactions (user_id, title, amount, type, category, date, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, title.strip(), float(amount), tx_type, category, date, description.strip()),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_transaction_by_id(transaction_id, user_id, db_path=None):
    """Fetch a single transaction owned by the specified user."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            "SELECT * FROM transactions WHERE id = ? AND user_id = ?",
            (transaction_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def update_transaction(transaction_id, user_id, title, amount, tx_type, category, date, description="", db_path=None):
    """Update an existing transaction owned by the user."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            """
            UPDATE transactions
            SET title = ?, amount = ?, type = ?, category = ?, date = ?, description = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                title.strip(),
                float(amount),
                tx_type,
                category,
                date,
                description.strip(),
                transaction_id,
                user_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def delete_transaction(transaction_id, user_id, db_path=None):
    """Delete a transaction owned by the user."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            "DELETE FROM transactions WHERE id = ? AND user_id = ?",
            (transaction_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def get_transactions(
    user_id,
    search="",
    tx_type="",
    category="",
    start_date="",
    end_date="",
    limit=None,
    db_path=None,
):
    """Fetch filtered transactions for a user ordered by newest date first."""
    conn = get_db_connection(db_path)
    try:
        query = "SELECT * FROM transactions WHERE user_id = ?"
        params = [user_id]

        if search:
            query += " AND (title LIKE ? OR description LIKE ? OR category LIKE ?)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern, pattern])

        if tx_type in ("Income", "Expense"):
            query += " AND type = ?"
            params.append(tx_type)

        if category:
            query += " AND category = ?"
            params.append(category)

        if start_date:
            query += " AND date >= ?"
            params.append(start_date)

        if end_date:
            query += " AND date <= ?"
            params.append(end_date)

        query += " ORDER BY date DESC, id DESC"

        if limit is not None:
            query += " LIMIT ?"
            params.append(int(limit))

        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def get_transaction_totals(user_id, month=None, year=None, db_path=None):
    """Calculate total income and total expenses for a user (all-time or specific month/year)."""
    conn = get_db_connection(db_path)
    try:
        query = """
            SELECT
                COALESCE(SUM(CASE WHEN type = 'Income' THEN amount ELSE 0 END), 0) AS total_income,
                COALESCE(SUM(CASE WHEN type = 'Expense' THEN amount ELSE 0 END), 0) AS total_expense,
                COUNT(*) AS transaction_count
            FROM transactions
            WHERE user_id = ?
        """
        params = [user_id]

        if month is not None and year is not None:
            period_prefix = f"{int(year):04d}-{int(month):02d}"
            query += " AND substr(date, 1, 7) = ?"
            params.append(period_prefix)

        row = conn.execute(query, params).fetchone()
        return {
            "total_income": float(row["total_income"]),
            "total_expense": float(row["total_expense"]),
            "transaction_count": int(row["transaction_count"]),
        }
    finally:
        conn.close()


def get_category_breakdown(user_id, tx_type="Expense", month=None, year=None, db_path=None):
    """Return category-wise totals sorted from highest to lowest."""
    conn = get_db_connection(db_path)
    try:
        query = """
            SELECT category, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count
            FROM transactions
            WHERE user_id = ? AND type = ?
        """
        params = [user_id, tx_type]

        if month is not None and year is not None:
            period_prefix = f"{int(year):04d}-{int(month):02d}"
            query += " AND substr(date, 1, 7) = ?"
            params.append(period_prefix)

        query += " GROUP BY category ORDER BY total DESC"
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def get_monthly_series(user_id, months_list, db_path=None):
    """
    Fetch income and expense totals for a list of (year, month) tuples.
    Returns a dictionary keyed by 'YYYY-MM'.
    """
    if not months_list:
        return {}

    conn = get_db_connection(db_path)
    try:
        prefixes = [f"{y:04d}-{m:02d}" for y, m in months_list]
        placeholders = ",".join("?" for _ in prefixes)
        query = f"""
            SELECT
                substr(date, 1, 7) AS period,
                COALESCE(SUM(CASE WHEN type = 'Income' THEN amount ELSE 0 END), 0) AS income,
                COALESCE(SUM(CASE WHEN type = 'Expense' THEN amount ELSE 0 END), 0) AS expense
            FROM transactions
            WHERE user_id = ? AND substr(date, 1, 7) IN ({placeholders})
            GROUP BY period
        """
        rows = conn.execute(query, [user_id] + prefixes).fetchall()
        return {
            row["period"]: {
                "income": float(row["income"]),
                "expense": float(row["expense"]),
            }
            for row in rows
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Budget queries
# ---------------------------------------------------------------------------

def upsert_budget(user_id, category, amount, month, year, db_path=None):
    """Create or update a monthly budget for a category (or 'Total')."""
    conn = get_db_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO budgets (user_id, category, amount, month, year)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, category, month, year)
            DO UPDATE SET amount = excluded.amount
            """,
            (user_id, category, float(amount), int(month), int(year)),
        )
        conn.commit()
    finally:
        conn.close()


def get_budgets_for_period(user_id, month, year, db_path=None):
    """Fetch all budgets for a user for a specific month and year."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            """
            SELECT * FROM budgets
            WHERE user_id = ? AND month = ? AND year = ?
            ORDER BY CASE WHEN category = 'Total' THEN 0 ELSE 1 END, category ASC
            """,
            (user_id, int(month), int(year)),
        ).fetchall()
    finally:
        conn.close()


def delete_budget(budget_id, user_id, db_path=None):
    """Delete a budget entry owned by the user."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            "DELETE FROM budgets WHERE id = ? AND user_id = ?",
            (budget_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def count_user_budgets(user_id, db_path=None):
    """Count total budget entries created by a user."""
    conn = get_db_connection(db_path)
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM budgets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return int(row["cnt"])
    finally:
        conn.close()



# ---------------------------------------------------------------------------
# Investment Holdings & Snapshots queries
# ---------------------------------------------------------------------------

def _record_snapshot_on_conn(conn, user_id, snapshot_date=None):
    """Recalculate and upsert today's portfolio snapshot inside an open connection."""
    target_date = snapshot_date or dt_date.today().isoformat()
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(quantity * purchase_price), 0) AS total_invested,
            COALESCE(SUM(quantity * current_price), 0) AS total_value
        FROM investments
        WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()

    conn.execute(
        """
        INSERT INTO investment_snapshots (user_id, snapshot_date, total_invested, total_value)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id, snapshot_date)
        DO UPDATE SET
            total_invested = excluded.total_invested,
            total_value = excluded.total_value
        """,
        (user_id, target_date, float(row["total_invested"]), float(row["total_value"])),
    )


def create_investment(
    user_id,
    name,
    asset_type,
    quantity,
    purchase_price,
    current_price,
    purchase_date,
    previous_close=None,
    notes="",
    db_path=None,
):
    """Add a new investment holding and update the portfolio snapshot."""
    prev = float(current_price) if previous_close is None else float(previous_close)
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO investments (
                user_id, name, asset_type, quantity, purchase_price,
                current_price, previous_close, purchase_date, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                name.strip(),
                asset_type,
                float(quantity),
                float(purchase_price),
                float(current_price),
                prev,
                purchase_date,
                notes.strip(),
            ),
        )
        _record_snapshot_on_conn(conn, user_id)
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_investments(user_id, search="", asset_type="", include_zero=True, db_path=None):
    """Fetch investment holdings for a user with optional search and asset type filter."""
    conn = get_db_connection(db_path)
    try:
        query = "SELECT * FROM investments WHERE user_id = ?"
        params = [user_id]

        if not include_zero:
            query += " AND quantity > 0"

        if search:
            query += " AND (name LIKE ? OR notes LIKE ?)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])

        if asset_type:
            query += " AND asset_type = ?"
            params.append(asset_type)

        query += " ORDER BY (quantity * current_price) DESC, id DESC"
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def get_investment_by_id(investment_id, user_id, db_path=None):
    """Fetch a single investment holding owned by the user."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            "SELECT * FROM investments WHERE id = ? AND user_id = ?",
            (investment_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def update_investment(
    investment_id,
    user_id,
    name,
    asset_type,
    quantity,
    purchase_price,
    current_price,
    purchase_date,
    previous_close=None,
    notes="",
    db_path=None,
):
    """Update an existing investment holding owned by the user."""
    conn = get_db_connection(db_path)
    try:
        existing = conn.execute(
            "SELECT current_price, previous_close FROM investments WHERE id = ? AND user_id = ?",
            (investment_id, user_id),
        ).fetchone()
        if existing is None:
            return False

        # Preserve previous market price as previous_close when current_price changes
        if previous_close is not None:
            new_prev = float(previous_close)
        elif abs(float(current_price) - float(existing["current_price"])) > 1e-9:
            new_prev = float(existing["current_price"])
        else:
            new_prev = float(existing["previous_close"])

        cursor = conn.execute(
            """
            UPDATE investments
            SET name = ?, asset_type = ?, quantity = ?, purchase_price = ?,
                current_price = ?, previous_close = ?, purchase_date = ?,
                notes = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
            """,
            (
                name.strip(),
                asset_type,
                float(quantity),
                float(purchase_price),
                float(current_price),
                new_prev,
                purchase_date,
                notes.strip(),
                investment_id,
                user_id,
            ),
        )
        _record_snapshot_on_conn(conn, user_id)
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def update_investment_price(investment_id, user_id, new_price, db_path=None):
    """Manually update current market price and shift the prior price to previous_close."""
    conn = get_db_connection(db_path)
    try:
        existing = conn.execute(
            "SELECT current_price FROM investments WHERE id = ? AND user_id = ?",
            (investment_id, user_id),
        ).fetchone()
        if existing is None:
            return False

        cursor = conn.execute(
            """
            UPDATE investments
            SET previous_close = current_price,
                current_price = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
            """,
            (float(new_price), investment_id, user_id),
        )
        _record_snapshot_on_conn(conn, user_id)
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def delete_investment(investment_id, user_id, db_path=None):
    """Delete an investment holding owned by the user and refresh snapshot."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            "DELETE FROM investments WHERE id = ? AND user_id = ?",
            (investment_id, user_id),
        )
        if cursor.rowcount > 0:
            _record_snapshot_on_conn(conn, user_id)
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def count_user_investments(user_id, db_path=None):
    """Count total active holdings for a user."""
    conn = get_db_connection(db_path)
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM investments WHERE user_id = ? AND quantity > 0",
            (user_id,),
        ).fetchone()
        return int(row["cnt"])
    finally:
        conn.close()


def get_portfolio_snapshots(user_id, db_path=None):
    """Fetch chronological portfolio value snapshots for a user."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            """
            SELECT * FROM investment_snapshots
            WHERE user_id = ?
            ORDER BY snapshot_date ASC
            """,
            (user_id,),
        ).fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Investment Transactions (Buy / Sell) queries
# ---------------------------------------------------------------------------

def execute_investment_transaction(
    user_id,
    tx_type,
    investment_name,
    asset_type,
    quantity,
    price,
    tx_date,
    investment_id=None,
    notes="",
    db_path=None,
):
    """
    Record a Buy or Sell investment transaction and automatically update holdings.
    Returns (success, message, transaction_id).
    """
    qty = float(quantity)
    unit_price = float(price)
    total_amount = round(qty * unit_price, 2)
    clean_name = investment_name.strip()

    conn = get_db_connection(db_path)
    try:
        holding = None
        if investment_id:
            holding = conn.execute(
                "SELECT * FROM investments WHERE id = ? AND user_id = ?",
                (int(investment_id), user_id),
            ).fetchone()
        if holding is None and clean_name:
            holding = conn.execute(
                """
                SELECT * FROM investments
                WHERE user_id = ? AND LOWER(name) = LOWER(?) AND asset_type = ?
                """,
                (user_id, clean_name, asset_type),
            ).fetchone()

        if tx_type == "Buy":
            if holding is not None:
                old_qty = float(holding["quantity"])
                old_cost = old_qty * float(holding["purchase_price"])
                new_qty = old_qty + qty
                new_avg_price = (old_cost + (qty * unit_price)) / new_qty if new_qty > 0 else unit_price
                new_prev = (
                    float(holding["current_price"])
                    if abs(unit_price - float(holding["current_price"])) > 1e-9
                    else float(holding["previous_close"])
                )
                earliest_date = min(holding["purchase_date"], tx_date)
                conn.execute(
                    """
                    UPDATE investments
                    SET quantity = ?, purchase_price = ?, current_price = ?,
                        previous_close = ?, purchase_date = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                    """,
                    (
                        new_qty,
                        round(new_avg_price, 4),
                        unit_price,
                        new_prev,
                        earliest_date,
                        holding["id"],
                        user_id,
                    ),
                )
                target_inv_id = holding["id"]
                clean_name = holding["name"]
                asset_type = holding["asset_type"]
            else:
                cur_inv = conn.execute(
                    """
                    INSERT INTO investments (
                        user_id, name, asset_type, quantity, purchase_price,
                        current_price, previous_close, purchase_date, notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        clean_name,
                        asset_type,
                        qty,
                        unit_price,
                        unit_price,
                        unit_price,
                        tx_date,
                        notes.strip(),
                    ),
                )
                target_inv_id = cur_inv.lastrowid
        else:  # Sell
            if holding is None:
                return False, "Cannot sell an investment that is not in your holdings.", None
            owned_qty = float(holding["quantity"])
            if qty > owned_qty + 1e-9:
                return (
                    False,
                    f"Insufficient quantity: you own {owned_qty:g} unit(s) of {holding['name']}.",
                    None,
                )
            new_qty = max(0.0, round(owned_qty - qty, 6))
            new_prev = (
                float(holding["current_price"])
                if abs(unit_price - float(holding["current_price"])) > 1e-9
                else float(holding["previous_close"])
            )
            conn.execute(
                """
                UPDATE investments
                SET quantity = ?, current_price = ?, previous_close = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (new_qty, unit_price, new_prev, holding["id"], user_id),
            )
            target_inv_id = holding["id"]
            clean_name = holding["name"]
            asset_type = holding["asset_type"]

        cur_tx = conn.execute(
            """
            INSERT INTO investment_transactions (
                user_id, investment_id, investment_name, asset_type,
                tx_type, quantity, price, total_amount, tx_date, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                target_inv_id,
                clean_name,
                asset_type,
                tx_type,
                qty,
                unit_price,
                total_amount,
                tx_date,
                notes.strip(),
            ),
        )
        _record_snapshot_on_conn(conn, user_id)
        conn.commit()
        return True, f"{tx_type} transaction for '{clean_name}' recorded successfully.", cur_tx.lastrowid
    finally:
        conn.close()


def get_investment_transactions(
    user_id,
    search="",
    asset_type="",
    tx_type="",
    start_date="",
    end_date="",
    limit=None,
    db_path=None,
):
    """Fetch filtered investment transactions for a user ordered newest first."""
    conn = get_db_connection(db_path)
    try:
        query = "SELECT * FROM investment_transactions WHERE user_id = ?"
        params = [user_id]

        if search:
            query += " AND (investment_name LIKE ? OR notes LIKE ?)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])

        if asset_type:
            query += " AND asset_type = ?"
            params.append(asset_type)

        if tx_type in ("Buy", "Sell"):
            query += " AND tx_type = ?"
            params.append(tx_type)

        if start_date:
            query += " AND tx_date >= ?"
            params.append(start_date)

        if end_date:
            query += " AND tx_date <= ?"
            params.append(end_date)

        query += " ORDER BY tx_date DESC, id DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(int(limit))

        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def get_investment_transaction_by_id(tx_id, user_id, db_path=None):
    """Fetch a single investment transaction owned by the user."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            "SELECT * FROM investment_transactions WHERE id = ? AND user_id = ?",
            (tx_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def update_investment_transaction_record(
    tx_id,
    user_id,
    tx_type,
    quantity,
    price,
    tx_date,
    notes="",
    db_path=None,
):
    """
    Update an investment transaction and reconcile its linked holding quantity safely.
    Returns (success, message).
    """
    new_qty = float(quantity)
    new_price = float(price)
    new_total = round(new_qty * new_price, 2)

    conn = get_db_connection(db_path)
    try:
        old_tx = conn.execute(
            "SELECT * FROM investment_transactions WHERE id = ? AND user_id = ?",
            (tx_id, user_id),
        ).fetchone()
        if old_tx is None:
            return False, "Investment transaction not found."

        holding = None
        if old_tx["investment_id"]:
            holding = conn.execute(
                "SELECT * FROM investments WHERE id = ? AND user_id = ?",
                (old_tx["investment_id"], user_id),
            ).fetchone()

        if holding is not None:
            # Reverse old transaction quantity effect
            adjusted_qty = float(holding["quantity"])
            if old_tx["tx_type"] == "Buy":
                adjusted_qty -= float(old_tx["quantity"])
            else:
                adjusted_qty += float(old_tx["quantity"])

            # Apply new transaction quantity effect
            if tx_type == "Buy":
                final_qty = adjusted_qty + new_qty
            else:
                final_qty = adjusted_qty - new_qty

            if final_qty < -1e-9:
                return (
                    False,
                    f"Cannot update transaction: resulting holding quantity for {holding['name']} would be negative.",
                )

            final_qty = max(0.0, round(final_qty, 6))
            conn.execute(
                """
                UPDATE investments
                SET quantity = ?, current_price = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND user_id = ?
                """,
                (final_qty, new_price, holding["id"], user_id),
            )

        conn.execute(
            """
            UPDATE investment_transactions
            SET tx_type = ?, quantity = ?, price = ?, total_amount = ?, tx_date = ?, notes = ?
            WHERE id = ? AND user_id = ?
            """,
            (tx_type, new_qty, new_price, new_total, tx_date, notes.strip(), tx_id, user_id),
        )
        _record_snapshot_on_conn(conn, user_id)
        conn.commit()
        return True, "Investment transaction updated successfully."
    finally:
        conn.close()


def delete_investment_transaction_record(tx_id, user_id, db_path=None):
    """
    Delete an investment transaction and reverse its quantity impact on the linked holding.
    Returns (success, message).
    """
    conn = get_db_connection(db_path)
    try:
        old_tx = conn.execute(
            "SELECT * FROM investment_transactions WHERE id = ? AND user_id = ?",
            (tx_id, user_id),
        ).fetchone()
        if old_tx is None:
            return False, "Investment transaction not found."

        if old_tx["investment_id"]:
            holding = conn.execute(
                "SELECT * FROM investments WHERE id = ? AND user_id = ?",
                (old_tx["investment_id"], user_id),
            ).fetchone()
            if holding is not None:
                cur_qty = float(holding["quantity"])
                if old_tx["tx_type"] == "Buy":
                    new_qty = cur_qty - float(old_tx["quantity"])
                else:
                    new_qty = cur_qty + float(old_tx["quantity"])

                if new_qty < -1e-9:
                    return (
                        False,
                        f"Cannot delete this Buy transaction because some units of {holding['name']} have already been sold.",
                    )

                conn.execute(
                    """
                    UPDATE investments
                    SET quantity = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND user_id = ?
                    """,
                    (max(0.0, round(new_qty, 6)), holding["id"], user_id),
                )

        conn.execute(
            "DELETE FROM investment_transactions WHERE id = ? AND user_id = ?",
            (tx_id, user_id),
        )
        _record_snapshot_on_conn(conn, user_id)
        conn.commit()
        return True, "Investment transaction deleted successfully."
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Financial Goals & Contributions queries
# ---------------------------------------------------------------------------

def create_goal(
    user_id,
    goal_name,
    goal_category,
    target_amount,
    current_savings,
    monthly_contribution,
    target_date,
    description="",
    db_path=None,
):
    """Create a new financial goal and log initial savings if greater than zero."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO financial_goals (
                user_id, goal_name, goal_category, target_amount,
                current_savings, monthly_contribution, target_date, description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                goal_name.strip(),
                goal_category,
                float(target_amount),
                float(current_savings),
                float(monthly_contribution),
                target_date,
                description.strip(),
            ),
        )
        goal_id = cursor.lastrowid
        if float(current_savings) > 0:
            conn.execute(
                """
                INSERT INTO goal_contributions (user_id, goal_id, amount, contribution_date, notes)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    goal_id,
                    float(current_savings),
                    dt_date.today().isoformat(),
                    "Initial goal savings",
                ),
            )
        conn.commit()
        return goal_id
    finally:
        conn.close()


def get_goals(user_id, db_path=None):
    """Fetch all financial goals for a user ordered by target date."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            """
            SELECT * FROM financial_goals
            WHERE user_id = ?
            ORDER BY target_date ASC, id DESC
            """,
            (user_id,),
        ).fetchall()
    finally:
        conn.close()


def get_goal_by_id(goal_id, user_id, db_path=None):
    """Fetch a single financial goal owned by the user."""
    conn = get_db_connection(db_path)
    try:
        return conn.execute(
            "SELECT * FROM financial_goals WHERE id = ? AND user_id = ?",
            (goal_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def update_goal(
    goal_id,
    user_id,
    goal_name,
    goal_category,
    target_amount,
    current_savings,
    monthly_contribution,
    target_date,
    description="",
    db_path=None,
):
    """Update an existing financial goal owned by the user."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            """
            UPDATE financial_goals
            SET goal_name = ?, goal_category = ?, target_amount = ?,
                current_savings = ?, monthly_contribution = ?,
                target_date = ?, description = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                goal_name.strip(),
                goal_category,
                float(target_amount),
                float(current_savings),
                float(monthly_contribution),
                target_date,
                description.strip(),
                goal_id,
                user_id,
            ),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def delete_goal(goal_id, user_id, db_path=None):
    """Delete a financial goal owned by the user."""
    conn = get_db_connection(db_path)
    try:
        cursor = conn.execute(
            "DELETE FROM financial_goals WHERE id = ? AND user_id = ?",
            (goal_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def add_goal_contribution(goal_id, user_id, amount, contribution_date, notes="", db_path=None):
    """Add savings to a financial goal and record the contribution entry."""
    conn = get_db_connection(db_path)
    try:
        goal = conn.execute(
            "SELECT * FROM financial_goals WHERE id = ? AND user_id = ?",
            (goal_id, user_id),
        ).fetchone()
        if goal is None:
            return False

        add_amt = float(amount)
        conn.execute(
            """
            UPDATE financial_goals
            SET current_savings = current_savings + ?
            WHERE id = ? AND user_id = ?
            """,
            (add_amt, goal_id, user_id),
        )
        conn.execute(
            """
            INSERT INTO goal_contributions (user_id, goal_id, amount, contribution_date, notes)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, goal_id, add_amt, contribution_date, notes.strip()),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def get_goal_contributions(user_id, goal_id=None, limit=15, db_path=None):
    """Fetch recent goal contributions for a user."""
    conn = get_db_connection(db_path)
    try:
        query = """
            SELECT gc.*, fg.goal_name, fg.goal_category
            FROM goal_contributions gc
            JOIN financial_goals fg ON fg.id = gc.goal_id
            WHERE gc.user_id = ?
        """
        params = [user_id]
        if goal_id is not None:
            query += " AND gc.goal_id = ?"
            params.append(int(goal_id))

        query += " ORDER BY gc.contribution_date DESC, gc.id DESC LIMIT ?"
        params.append(int(limit))
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


def count_user_goals(user_id, db_path=None):
    """Count total financial goals created by a user."""
    conn = get_db_connection(db_path)
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM financial_goals WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        return int(row["cnt"])
    finally:
        conn.close()
