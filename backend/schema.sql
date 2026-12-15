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

-- Staff identities are intentionally separate from farmer credentials.
CREATE TABLE IF NOT EXISTS mw_staff (
    id uuid PRIMARY KEY,
    label text NOT NULL CHECK (length(label) BETWEEN 1 AND 80),
    role text NOT NULL CHECK (role IN ('admin','expert')),
    token_hash char(64) NOT NULL UNIQUE,
    active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS mw_content_reviews (
    id uuid PRIMARY KEY,
    problem_id text NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    source_url text NOT NULL,
    status text NOT NULL CHECK (status IN ('draft','submitted','reviewed','returned')),
    revision integer NOT NULL CHECK (revision>0),
    author_id uuid NOT NULL REFERENCES mw_staff(id),
    reviewer_id uuid REFERENCES mw_staff(id),
    review_note text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (reviewer_id IS NULL OR reviewer_id<>author_id)
);
CREATE TABLE IF NOT EXISTS mw_review_audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    review_id uuid NOT NULL REFERENCES mw_content_reviews(id),
    actor_id uuid NOT NULL REFERENCES mw_staff(id),
    action text NOT NULL,
    revision integer NOT NULL,
    detail jsonb NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON mw_staff,mw_content_reviews,mw_review_audit FROM PUBLIC;

CREATE INDEX IF NOT EXISTS mw_review_queue_idx ON mw_content_reviews(status,updated_at DESC,id);
CREATE INDEX IF NOT EXISTS mw_review_audit_lookup_idx ON mw_review_audit(review_id,id);
