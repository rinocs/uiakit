CREATE TABLE user_accounts (
 principal_id text PRIMARY KEY REFERENCES principals(id),
 email text NOT NULL UNIQUE CHECK (email = lower(email)),
 display_name text NOT NULL,
 role text NOT NULL CHECK (role IN ('admin', 'operator', 'reader')),
 password_hash bytea NOT NULL CHECK (octet_length(password_hash) = 48),
 active boolean NOT NULL DEFAULT true,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE api_credentials ADD COLUMN is_session boolean NOT NULL DEFAULT false;
INSERT INTO schema_migrations(version) VALUES (18);
