DROP POLICY organization_read ON public.organizations;
DROP POLICY organization_update ON public.organizations;
DROP POLICY organization_delete ON public.organizations;
CREATE POLICY organization_read ON public.organizations FOR SELECT TO foregrid_app
  USING (id = (SELECT current_setting('app.current_organization_id', true)));
CREATE POLICY organization_update ON public.organizations FOR UPDATE TO foregrid_app
  USING (id = (SELECT current_setting('app.current_organization_id', true)))
  WITH CHECK (id = (SELECT current_setting('app.current_organization_id', true)));
CREATE POLICY organization_delete ON public.organizations FOR DELETE TO foregrid_app
  USING (id = (SELECT current_setting('app.current_organization_id', true)));

DROP POLICY tenant_scope ON public.datasets;
CREATE POLICY tenant_scope ON public.datasets FOR ALL TO foregrid_app
  USING (organization_id = (SELECT current_setting('app.current_organization_id', true)))
  WITH CHECK (organization_id = (SELECT current_setting('app.current_organization_id', true)));
DROP POLICY tenant_scope ON public.data_imports;
CREATE POLICY tenant_scope ON public.data_imports FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=data_imports.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=data_imports.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))));
DROP POLICY tenant_scope ON public.sales_observations;
CREATE POLICY tenant_scope ON public.sales_observations FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=sales_observations.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=sales_observations.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))));
DROP POLICY tenant_scope ON public.model_versions;
CREATE POLICY tenant_scope ON public.model_versions FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=model_versions.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=model_versions.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))));
DROP POLICY tenant_scope ON public.forecast_runs;
CREATE POLICY tenant_scope ON public.forecast_runs FOR ALL TO foregrid_app
  USING (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=forecast_runs.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))))
  WITH CHECK (EXISTS (SELECT 1 FROM public.datasets d WHERE d.id=forecast_runs.dataset_id
    AND d.organization_id=(SELECT current_setting('app.current_organization_id', true))));
