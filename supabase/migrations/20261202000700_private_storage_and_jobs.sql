CREATE ROLE foregrid_worker NOLOGIN NOBYPASSRLS;
GRANT foregrid_worker TO postgres;
GRANT USAGE ON SCHEMA public TO foregrid_worker;

CREATE TABLE public.background_jobs (
  id varchar(36) PRIMARY KEY,
  organization_id varchar(36) NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
  dataset_id varchar(36) NOT NULL REFERENCES public.datasets(id) ON DELETE CASCADE,
  import_id varchar(36) REFERENCES public.data_imports(id) ON DELETE CASCADE,
  job_type varchar(32) NOT NULL,
  status varchar(20) NOT NULL DEFAULT 'queued',
  payload jsonb NOT NULL DEFAULT '{}'::jsonb,
  result jsonb,
  error text,
  attempts integer NOT NULL DEFAULT 0,
  max_attempts integer NOT NULL DEFAULT 3,
  available_at timestamptz NOT NULL DEFAULT now(),
  lease_expires_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_background_jobs_claim ON public.background_jobs(status, available_at, created_at);
CREATE INDEX ix_background_jobs_organization_created ON public.background_jobs(organization_id, created_at);
GRANT SELECT, INSERT, UPDATE, DELETE ON public.background_jobs TO foregrid_app, foregrid_worker;
ALTER TABLE public.background_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.background_jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON public.background_jobs FOR ALL TO foregrid_app
  USING (organization_id = (SELECT current_setting('app.current_organization_id', true)))
  WITH CHECK (organization_id = (SELECT current_setting('app.current_organization_id', true)));
CREATE POLICY worker_queue_access ON public.background_jobs FOR ALL TO foregrid_worker
  USING (true) WITH CHECK (true);

INSERT INTO storage.buckets(id, name, public, file_size_limit, allowed_mime_types)
VALUES ('foregrid-private', 'foregrid-private', false, 104857600,
        ARRAY['text/csv','application/vnd.apache.parquet','application/octet-stream'])
ON CONFLICT (id) DO UPDATE SET public = false, file_size_limit = 104857600,
  allowed_mime_types = EXCLUDED.allowed_mime_types;
