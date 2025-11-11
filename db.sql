-- Optional but recommended for case-insensitive unique usernames/emails
CREATE EXTENSION IF NOT EXISTS citext;

-- ================
-- Users
-- ================
CREATE TABLE users (
    id              BIGSERIAL PRIMARY KEY,
    username        CITEXT NOT NULL UNIQUE,
    password_hash   TEXT   NOT NULL,          -- store a hash, not plain text
    remarks         TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ================
-- Contact Categories
-- ================
CREATE TABLE contact_categories (
    id          BIGSERIAL PRIMARY KEY,
    title       TEXT NOT NULL UNIQUE,
    description TEXT
);

-- ================
-- Contacts
-- ================
CREATE TABLE contacts (
    id              BIGSERIAL PRIMARY KEY,
    name            TEXT   NOT NULL,
    phone           TEXT,                      -- keep flexible (country codes, spaces)
    address         TEXT,
    email           CITEXT,
    category_id     BIGINT REFERENCES contact_categories(id) ON DELETE SET NULL,
    created_by      BIGINT REFERENCES users(id)               ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- avoid duplicate emails if provided
    CONSTRAINT uq_contacts_email UNIQUE (email)
);

-- Keep an eye on updates to updated_at
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS trigger AS $$
BEGIN
  NEW.updated_at := NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER contacts_set_updated_at
BEFORE UPDATE ON contacts
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ================
-- History (activity log on tasks)
-- ================
-- Task status enum
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'task_status') THEN
    CREATE TYPE task_status AS ENUM ('pending', 'in_progress', 'done', 'failed');
  END IF;
END$$;

CREATE TABLE history (
    id          BIGSERIAL PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),  -- your "datetime"
    task        TEXT        NOT NULL,
    status      task_status NOT NULL DEFAULT 'pending',

    -- Link to a contact and/or user that performed/owns the task (optional but useful)
    contact_id  BIGINT REFERENCES contacts(id) ON DELETE CASCADE,
    user_id     BIGINT REFERENCES users(id)    ON DELETE SET NULL
);

-- ================
-- Settings (singleton-ish; store your API url)
-- ================
CREATE TABLE settings (
    id          BIGSERIAL PRIMARY KEY,
    api_url     TEXT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- enforce only one row if you want a true singleton (remove if you’ll keep multiple)
    one_row     BOOLEAN NOT NULL DEFAULT TRUE UNIQUE
);

CREATE OR REPLACE FUNCTION settings_touch_updated_at()
RETURNS trigger AS $$
BEGIN
  NEW.updated_at := NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER settings_set_updated_at
BEFORE UPDATE ON settings
FOR EACH ROW EXECUTE FUNCTION settings_touch_updated_at();

-- ================
-- Helpful Indexes
-- ================
CREATE INDEX idx_contacts_category_id ON contacts (category_id);
CREATE INDEX idx_contacts_created_by  ON contacts (created_by);
CREATE INDEX idx_history_contact_id   ON history (contact_id);
CREATE INDEX idx_history_user_id      ON history (user_id);
CREATE INDEX idx_history_occurred_at  ON history (occurred_at);

-- ================
-- Sample Seeds (optional)
-- ================
INSERT INTO contact_categories (title, description) VALUES
  ('Customer', 'Paying customer'),
  ('Lead',     'Potential customer'),
  ('Partner',  'Business partner')
ON CONFLICT DO NOTHING;

-- Insert a settings row (singleton)
INSERT INTO settings (api_url) VALUES ('https://api.example.com') ON CONFLICT DO NOTHING;
