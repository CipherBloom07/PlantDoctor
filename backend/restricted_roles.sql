-- Apply only to a dedicated MundaWise database as the schema owner with CREATEROLE.
DO $$
BEGIN
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mw_farm_runtime') THEN
  CREATE ROLE mw_farm_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
 END IF;
 IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='mw_staff_runtime') THEN
  CREATE ROLE mw_staff_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
 END IF;
 IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname IN ('mw_farm_runtime','mw_staff_runtime') AND
 (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls OR rolcanlogin)) THEN
  RAISE EXCEPTION 'Unsafe existing runtime role';
 END IF;
END $$;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO mw_farm_runtime,mw_staff_runtime;
REVOKE ALL ON mw_accounts,mw_records,mw_changes,mw_receipts,mw_staff,mw_content_reviews,mw_review_audit FROM PUBLIC,mw_farm_runtime,mw_staff_runtime;
REVOKE ALL ON SEQUENCE mw_review_audit_id_seq FROM PUBLIC,mw_farm_runtime,mw_staff_runtime;
GRANT SELECT(id,token_hash,active,last_cursor),UPDATE(last_cursor) ON mw_accounts TO mw_farm_runtime;
GRANT SELECT,INSERT,UPDATE(revision,payload,updated_at) ON mw_records TO mw_farm_runtime;
GRANT SELECT,INSERT ON mw_changes,mw_receipts TO mw_farm_runtime;
GRANT SELECT(id,label,role,token_hash,active) ON mw_staff TO mw_staff_runtime;
GRANT SELECT,INSERT,UPDATE(problem_id,title,body,source_url,status,revision,author_id,reviewer_id,review_note,updated_at) ON mw_content_reviews TO mw_staff_runtime;
GRANT SELECT,INSERT ON mw_review_audit TO mw_staff_runtime;
GRANT USAGE ON SEQUENCE mw_review_audit_id_seq TO mw_staff_runtime;
ALTER TABLE mw_records ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS mw_runtime_owner ON mw_records;
CREATE POLICY mw_runtime_owner ON mw_records TO mw_farm_runtime
 USING (owner_id=nullif(current_setting('mundawise.owner_id',true),'')::uuid)
 WITH CHECK (owner_id=nullif(current_setting('mundawise.owner_id',true),'')::uuid);
ALTER TABLE mw_changes ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS mw_runtime_owner ON mw_changes;
CREATE POLICY mw_runtime_owner ON mw_changes TO mw_farm_runtime
 USING (owner_id=nullif(current_setting('mundawise.owner_id',true),'')::uuid)
 WITH CHECK (owner_id=nullif(current_setting('mundawise.owner_id',true),'')::uuid);
ALTER TABLE mw_receipts ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS mw_runtime_owner ON mw_receipts;
CREATE POLICY mw_runtime_owner ON mw_receipts TO mw_farm_runtime
 USING (owner_id=nullif(current_setting('mundawise.owner_id',true),'')::uuid)
 WITH CHECK (owner_id=nullif(current_setting('mundawise.owner_id',true),'')::uuid);
