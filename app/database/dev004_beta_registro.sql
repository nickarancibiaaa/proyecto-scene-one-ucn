-- DEV-004 E: closed beta signup allowlist, inactive until configured as an Auth hook.
BEGIN;
CREATE TABLE scene_one_private.beta_correos (
    correo text PRIMARY KEY CHECK (correo = lower(btrim(correo)) AND length(correo) BETWEEN 3 AND 254 AND position('@' in correo)>1)
);
ALTER TABLE scene_one_private.beta_correos ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE scene_one_private.beta_correos FROM PUBLIC, anon, authenticated, service_role, supabase_auth_admin;
GRANT USAGE ON SCHEMA scene_one_private TO supabase_auth_admin;
GRANT SELECT ON TABLE scene_one_private.beta_correos TO supabase_auth_admin;
CREATE POLICY beta_auth_lectura ON scene_one_private.beta_correos FOR SELECT TO supabase_auth_admin USING (true);
CREATE FUNCTION public.scene_one_beta_before_user_created(event jsonb)
RETURNS jsonb LANGUAGE sql STABLE SECURITY INVOKER SET search_path = ''
AS $$
 SELECT CASE WHEN (event #>> '{user,is_anonymous}') = 'false'
    AND (event #>> '{user,app_metadata,provider}') = 'email'
    AND EXISTS (SELECT 1 FROM scene_one_private.beta_correos
                WHERE correo = lower(btrim(event #>> '{user,email}')))
 THEN '{}'::jsonb
 ELSE jsonb_build_object('error', jsonb_build_object('http_code', 403, 'message', 'Registro disponible solo para participantes autorizados.'))
 END;
$$;
REVOKE ALL ON FUNCTION public.scene_one_beta_before_user_created(jsonb) FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE ON SCHEMA public TO supabase_auth_admin;
GRANT EXECUTE ON FUNCTION public.scene_one_beta_before_user_created(jsonb) TO supabase_auth_admin;
COMMIT;
