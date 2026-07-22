-- Add retry-safe identity to accounts created by agents.
ALTER TABLE accounts ADD COLUMN idempotency_key TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS idx_accounts_idempotency_key
    ON accounts(idempotency_key)
    WHERE idempotency_key IS NOT NULL;
