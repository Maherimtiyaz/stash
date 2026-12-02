-- Deleting an account from Instagram takes two messages; this remembers the first one.
ALTER TABLE users ADD COLUMN delete_requested_at TEXT;
