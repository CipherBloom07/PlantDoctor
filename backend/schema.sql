-- Development schema. Run as a dedicated migration owner, not a public API user.
CREATE TABLE IF NOT EXISTS mw_accounts (
    id uuid PRIMARY KEY,
    label text NOT NULL CHECK (length(label) BETWEEN 1 AND 80),
    token_hash char(64) NOT NULL UNIQUE,
    active boolean NOT NULL DEFAULT true,
    last_cursor bigint NOT NULL DEFAULT 0 CHECK (last_cursor >= 0),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS mw_records (
    owner_id uuid NOT NULL REFERENCES mw_accounts(id) ON DELETE RESTRICT,
    kind text NOT NULL CHECK (kind IN ('farm','field','activity')),
    id uuid NOT NULL,
    revision bigint NOT NULL CHECK (revision > 0),
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload)='object'),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(owner_id,kind,id)
);
CREATE TABLE IF NOT EXISTS mw_changes (
    owner_id uuid NOT NULL REFERENCES mw_accounts(id) ON DELETE RESTRICT,
    cursor bigint NOT NULL CHECK (cursor > 0),
    kind text NOT NULL,
    record_id uuid NOT NULL,
    revision bigint NOT NULL CHECK (revision > 0),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(owner_id,cursor),
    FOREIGN KEY(owner_id,kind,record_id) REFERENCES mw_records(owner_id,kind,id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS mw_receipts (
    owner_id uuid NOT NULL REFERENCES mw_accounts(id) ON DELETE RESTRICT,
    mutation_id uuid NOT NULL,
    request_hash char(64) NOT NULL,
    response jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(owner_id,mutation_id)
);
REVOKE ALL ON mw_accounts,mw_records,mw_changes,mw_receipts FROM PUBLIC;
