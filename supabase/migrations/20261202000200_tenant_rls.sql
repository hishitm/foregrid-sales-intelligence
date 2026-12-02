CREATE ROLE foregrid_app NOLOGIN NOBYPASSRLS;
GRANT foregrid_app TO postgres;
GRANT USAGE ON SCHEMA public TO foregrid_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO foregrid_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO foregrid_app;

ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organizations FORCE ROW LEVEL SECURITY;
ALTER TABLE public.datasets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.datasets FORCE ROW LEVEL SECURITY;
ALTER TABLE public.data_imports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_imports FORCE ROW LEVEL SECURITY;
ALTER TABLE public.sales_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sales_observations FORCE ROW LEVEL SECURITY;
ALTER TABLE public.model_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.model_versions FORCE ROW LEVEL SECURITY;
ALTER TABLE public.forecast_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.forecast_runs FORCE ROW LEVEL SECURITY;
ALTER TABLE public.rate_limit_buckets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rate_limit_buckets FORCE ROW LEVEL SECURITY;

CREATE POLICY organization_signup ON public.organizations
  FOR INSERT TO foregrid_app WITH CHECK (true);
CREATE POLICY organization_read ON public.organizations
  FOR SELECT TO foregrid_app
  USING (id = (SELECT nullif(current_setting('app.current_organization_id', true), '')));
CREATE POLICY organization_update ON public.organizations
  FOR UPDATE TO foregrid_app
  USING (id = (SELECT nullif(current_setting('app.current_organization_id', true), '')))
  WITH CHECK (id = (SELECT nullif(current_setting('app.current_organization_id', true), '')));
CREATE POLICY organization_delete ON public.organizations
  FOR DELETE TO foregrid_app
  USING (id = (SELECT nullif(current_setting('app.current_organization_id', true), '')));

CREATE POLICY tenant_scope ON public.datasets FOR ALL TO foregrid_app
  USING (organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), '')))
  WITH CHECK (organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), '')));

CREATE POLICY tenant_scope ON public.data_imports FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = data_imports.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = data_imports.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))));
CREATE POLICY tenant_scope ON public.sales_observations FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = sales_observations.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = sales_observations.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))));
CREATE POLICY tenant_scope ON public.model_versions FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = model_versions.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = model_versions.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))));
CREATE POLICY tenant_scope ON public.forecast_runs FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = forecast_runs.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id = forecast_runs.dataset_id
    AND d.organization_id = (SELECT nullif(current_setting('app.current_organization_id', true), ''))));

CREATE POLICY signup_rate_limit_write ON public.rate_limit_buckets
  FOR ALL TO foregrid_app USING (true) WITH CHECK (true);

CREATE FUNCTION public.lookup_organization_for_api_key(key_hash text)
RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = '' AS $$
  SELECT o.id FROM public.organizations AS o WHERE o.api_key_hash = key_hash
$$;
REVOKE ALL ON FUNCTION public.lookup_organization_for_api_key(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.lookup_organization_for_api_key(text) FROM anon, authenticated;
GRANT EXECUTE ON FUNCTION public.lookup_organization_for_api_key(text) TO foregrid_app;
