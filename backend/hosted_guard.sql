-- Run only on a dedicated MundaWise DB AFTER restricted_roles.sql.
-- Protect against provider-default direct REST/API grants on public tables.
DO $$
DECLARE t text; r text;
BEGIN
 FOR t IN SELECT unnest(ARRAY['mw_accounts','mw_records','mw_changes','mw_receipts','mw_staff','mw_content_reviews','mw_review_audit']) LOOP
  FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
   IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
    EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM %I',t,r);
   END IF;
  END LOOP;
 END LOOP;
 FOREACH r IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=r) THEN
   EXECUTE format('REVOKE ALL PRIVILEGES ON SEQUENCE public.mw_review_audit_id_seq FROM %I',r);
  END IF;
 END LOOP;
END $$;
ALTER TABLE public.mw_accounts ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS mw_runtime_access ON public.mw_accounts;
CREATE POLICY mw_runtime_access ON public.mw_accounts TO mw_farm_runtime USING (true) WITH CHECK (true);
ALTER TABLE public.mw_staff ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS mw_runtime_access ON public.mw_staff;
CREATE POLICY mw_runtime_access ON public.mw_staff TO mw_staff_runtime USING (true) WITH CHECK (true);
ALTER TABLE public.mw_content_reviews ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS mw_runtime_access ON public.mw_content_reviews;
CREATE POLICY mw_runtime_access ON public.mw_content_reviews TO mw_staff_runtime USING (true) WITH CHECK (true);
ALTER TABLE public.mw_review_audit ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS mw_runtime_access ON public.mw_review_audit;
CREATE POLICY mw_runtime_access ON public.mw_review_audit TO mw_staff_runtime USING (true) WITH CHECK (true);
