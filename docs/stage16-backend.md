# Stage 16 — development backend and synchronization protocol

FastAPI + PostgreSQL foundation, separate from the Android app. No server deployed, no Android transport, no upload of existing records, no real account provisioned. Android remains offline-only. Scope: farms, fields and append-only activity records. Observation synchronization deferred because existing numeric IDs are device-local and the clear-history action has no tombstones. No photos, GPS, diagnoses, user roles, expert portal or treatment approvals.

## Local disposable development
Install PostgreSQL 16, create a separate development database and role; keep secrets outside Git. From repo root in PowerShell with Python 3.12 installed:
```powershell
py -3.12 -m venv backend/.venv
& .\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
$env:MUNDAWISE_DATABASE_URL = Read-Host "Enter disposable PostgreSQL connection URL"
& .\backend\.venv\Scripts\python.exe -m backend.admin init
& .\backend\.venv\Scripts\python.exe -m backend.admin create-account --label "Fictional farm"
& .\backend\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```
Do not paste the bearer token into chat, commit it or use real data. A trusted operator provisions random 256-bit bearer credentials; only SHA-256 hashes stored. Revoke via backend.admin revoke-account --id UUID. No public signup, password login, refresh/expiry, MFA or shared staff accounts. Use only fictional data. Local development may use HTTP loopback; any later remote deployment requires HTTPS, restricted database roles, network access controls, request rate limiting, retention/backup policy, secure token lifecycle and privacy/security review. Dependency ranges are not a reproducible production lock.

## API
GET /healthz (database readiness), GET /v1/account (account identity and cursor), POST /v1/sync/push (1-50 mutations, 256 KiB request bound), GET /v1/sync/pull?after=0&limit=50 (1-100 change snapshots). Authenticated endpoints require Authorization: Bearer credential. Owner is derived from credential, never accepted from request body. All queries are scoped by owner; account rows locked to serialize pushes and pull pages. This is application-level tenant isolation, not database RLS. Configure least-privileged runtime role before deployment; development uses database owner. SQL parameters are bound. No CORS or public docs enabled.

Mutation fields: mutation_id UUID (new for each distinct operation; retain on retry), record_id UUID (same as Android farm/field/activity ID), kind farm|field|activity, base_revision integer (0=create), payload. Farm payload name, optional location. Field payload farm_id, name, optional area_ha. Activity payload field_id, activity_kind, crop_id, event_date YYYY-MM-DD, optional notes. Send parent creation first. Field parent cannot change; activities append-only. No deletion API. Server revision increments only for committed writes; per-account cursor monotonic. Batch atomic: a conflict rolls back every new mutation in the batch. Identical mutation replay returns original receipt, changed reuse returns 409. Stale revision returns 409 plus the same owner's current version; never silently overwrite. Pull returns ordered snapshots and next_cursor; client must apply transactionally before advancing its stored cursor. Explicit conflict UI and account binding are future work. Do not treat the push response's server_cursor as a pull checkpoint. No automatic merges, tombstones, observation sync, snapshot compaction, or durable Android outbox yet. Use bounded retries for 503 with the same mutation IDs.

CI runs integration tests on a dedicated disposable PostgreSQL 16 service: auth and revocation, cross-account isolation, parent checks, stale write conflict, replay, atomic rollback, pagination, validation, body size, concurrent edits. Does not establish production security, load handling, disaster recovery, encrypted transport or real Android synchronization. The app's existing Room schema and observation history are untouched. Next: authenticated Android opt-in, durable queue, local account binding, conflict resolution and device tests; expert/admin portal requires separate authorization and review workflow.
