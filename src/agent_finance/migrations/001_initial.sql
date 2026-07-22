-- Agent Finance Dashboard: initial public schema

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    account_type TEXT NOT NULL,
    currency TEXT NOT NULL CHECK (length(currency) = 3),
    institution TEXT,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    document_type TEXT NOT NULL,
    stored_path TEXT,
    sha256 TEXT UNIQUE,
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS transactions (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    transaction_date TEXT NOT NULL,
    amount NUMERIC NOT NULL,
    currency TEXT NOT NULL CHECK (length(currency) = 3),
    description TEXT NOT NULL,
    merchant TEXT,
    category TEXT,
    subcategory TEXT,
    excluded_from_expenses INTEGER NOT NULL DEFAULT 0 CHECK (excluded_from_expenses IN (0, 1)),
    document_id TEXT REFERENCES documents(id),
    idempotency_key TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_account ON transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_transactions_category ON transactions(category);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN ('payment', 'income', 'card_closing', 'renewal', 'savings', 'reconciliation', 'reminder')
    ),
    schedule_kind TEXT NOT NULL CHECK (schedule_kind IN ('one_time', 'monthly', 'yearly')),
    next_due_date TEXT NOT NULL,
    day_of_month INTEGER CHECK (day_of_month BETWEEN 1 AND 31),
    month_of_year INTEGER CHECK (month_of_year BETWEEN 1 AND 12),
    amount NUMERIC,
    currency TEXT CHECK (currency IS NULL OR length(currency) = 3),
    lead_days INTEGER NOT NULL DEFAULT 0 CHECK (lead_days >= 0),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'completed')),
    notes TEXT,
    idempotency_key TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_events_due ON events(status, next_due_date);

CREATE TABLE IF NOT EXISTS event_occurrences (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    due_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'notified', 'paid', 'skipped')),
    transaction_id TEXT REFERENCES transactions(id),
    notified_at TEXT,
    resolved_at TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(event_id, due_date)
);

CREATE INDEX IF NOT EXISTS idx_event_occurrences_due ON event_occurrences(status, due_date);
