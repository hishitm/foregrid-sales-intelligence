GRANT foregrid_app TO postgres;
REVOKE ALL ON FUNCTION public.lookup_organization_for_api_key(text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.lookup_organization_for_api_key(text) TO foregrid_app;
