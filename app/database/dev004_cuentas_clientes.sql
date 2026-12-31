-- DEV-004: apply only after review and before enabling the account feature.
-- Additive: no historical reservation is automatically assigned to an account.
BEGIN;
ALTER TABLE public.reservas ADD COLUMN usuario_id uuid REFERENCES auth.users(id) ON DELETE SET NULL;
ALTER TABLE public.reservas ADD COLUMN solicitud_id uuid UNIQUE;
CREATE INDEX reservas_usuario_fecha_idx ON public.reservas(usuario_id, creado_en DESC);
ALTER TABLE public.clientes ADD COLUMN usuario_id uuid REFERENCES auth.users(id) ON DELETE SET NULL;
CREATE UNIQUE INDEX clientes_usuario_unico_idx ON public.clientes(usuario_id) WHERE usuario_id IS NOT NULL;
ALTER TABLE public.compras ADD COLUMN usuario_id uuid REFERENCES auth.users(id) ON DELETE SET NULL;
CREATE INDEX compras_usuario_fecha_idx ON public.compras(usuario_id, creado_en DESC);
GRANT SELECT (id, usuario_id, reserva_id, items, total, creado_en) ON public.compras TO authenticated;
CREATE POLICY historial_compras_propias ON public.compras FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = usuario_id AND (SELECT auth.jwt()->>'is_anonymous') IS DISTINCT FROM 'true');


CREATE TABLE public.carritos_clientes (
    usuario_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    items jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(items) = 'object' AND octet_length(items::text) <= 16000),
    actualizado_en timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.carritos_clientes ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.carritos_clientes FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.carritos_clientes TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.carritos_clientes TO service_role;
CREATE POLICY carrito_propio_select ON public.carritos_clientes FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = usuario_id AND (SELECT auth.jwt()->>'is_anonymous') IS DISTINCT FROM 'true');
CREATE POLICY carrito_propio_insert ON public.carritos_clientes FOR INSERT TO authenticated
    WITH CHECK ((SELECT auth.uid()) = usuario_id AND (SELECT auth.jwt()->>'is_anonymous') IS DISTINCT FROM 'true');
CREATE POLICY carrito_propio_update ON public.carritos_clientes FOR UPDATE TO authenticated
    USING ((SELECT auth.uid()) = usuario_id AND (SELECT auth.jwt()->>'is_anonymous') IS DISTINCT FROM 'true')
    WITH CHECK ((SELECT auth.uid()) = usuario_id AND (SELECT auth.jwt()->>'is_anonymous') IS DISTINCT FROM 'true');

-- Customers can read only their own order history, never payment evidence or internal notes.
GRANT SELECT (id, usuario_id, items, total, estado, creado_en) ON public.reservas TO authenticated;
CREATE POLICY historial_reservas_propias ON public.reservas FOR SELECT TO authenticated
    USING ((SELECT auth.uid()) = usuario_id AND (SELECT auth.jwt()->>'is_anonymous') IS DISTINCT FROM 'true');

-- Server-only atomic checkout. The browser cannot call this function.
CREATE FUNCTION public.crear_reserva_cuenta(
    p_usuario uuid, p_solicitud uuid, p_items jsonb, p_cliente text,
    p_instagram text, p_nota text, p_codigo text, p_total integer, p_email text
) RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path = ''
AS $$
DECLARE
    v_guardado jsonb;
    v_items jsonb := '[]'::jsonb;
    v_subtotal bigint := 0;
    v_monto integer := 0;
    v_cantidad integer;
    v_par record;
    v_prod public.productos%ROWTYPE;
    v_desc public.descuentos%ROWTYPE;
    v_res public.reservas%ROWTYPE;
BEGIN
    -- Serialize checkouts for one account and support safe retries.
    PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(p_usuario::text, 0));
    SELECT * INTO v_res FROM public.reservas WHERE solicitud_id = p_solicitud AND usuario_id = p_usuario;
    IF FOUND THEN RETURN pg_catalog.to_jsonb(v_res); END IF;

    -- The trusted server supplies the verified email from Auth.get_user(), never from the form.
    IF p_usuario IS NULL OR p_email IS NULL OR length(p_email) NOT BETWEEN 3 AND 254
      THEN RAISE EXCEPTION 'ACCOUNT_REQUIRED'; END IF;
    IF p_solicitud IS NULL OR p_cliente IS NULL OR length(btrim(p_cliente)) NOT BETWEEN 2 AND 150
      OR length(coalesce(p_instagram,'')) > 100 OR length(coalesce(p_nota,'')) > 1000
      OR p_total IS NULL OR p_total < 0 THEN RAISE EXCEPTION 'INVALID_ORDER'; END IF;
    IF p_items IS NULL OR jsonb_typeof(p_items) <> 'object' OR p_items = '{}'::jsonb
      OR octet_length(p_items::text) > 16000 THEN RAISE EXCEPTION 'INVALID_CART'; END IF;
    IF (SELECT count(*) FROM jsonb_each(p_items)) > 50 THEN RAISE EXCEPTION 'INVALID_CART'; END IF;
    SELECT items INTO v_guardado FROM public.carritos_clientes WHERE usuario_id = p_usuario FOR UPDATE;
    IF NOT FOUND OR v_guardado IS DISTINCT FROM p_items THEN RAISE EXCEPTION 'CART_CHANGED'; END IF;

    FOR v_par IN SELECT key, value FROM jsonb_each_text(p_items) ORDER BY key LOOP
        IF v_par.key !~ '^[1-9][0-9]{0,17}$' OR v_par.value !~ '^[1-9][0-9]{0,2}$'
          THEN RAISE EXCEPTION 'INVALID_CART'; END IF;
        v_cantidad := v_par.value::integer;
        SELECT * INTO v_prod FROM public.productos WHERE id = v_par.key::bigint FOR UPDATE;
        IF NOT FOUND OR NOT v_prod.activo OR v_prod.stock < v_cantidad OR v_prod.precio < 0
          THEN RAISE EXCEPTION 'STOCK_CHANGED'; END IF;
        v_subtotal := v_subtotal + v_prod.precio::bigint * v_cantidad;
        IF v_subtotal > 2147483647 THEN RAISE EXCEPTION 'INVALID_ORDER'; END IF;
        v_items := v_items || jsonb_build_array(jsonb_build_object(
            'id', v_prod.id, 'nombre', v_prod.nombre, 'talla', v_prod.talla,
            'precio', v_prod.precio, 'cantidad', v_cantidad, 'imagen_url', v_prod.imagen_url));
    END LOOP;

    IF nullif(btrim(p_codigo),'') IS NOT NULL THEN
        SELECT * INTO v_desc FROM public.descuentos WHERE codigo = upper(btrim(p_codigo)) FOR UPDATE;
        IF NOT FOUND OR NOT v_desc.activo OR v_desc.porcentaje NOT BETWEEN 0 AND 100
          OR (v_desc.vence IS NOT NULL AND v_desc.vence < (now() AT TIME ZONE 'America/Santiago')::date)
          OR (v_desc.cupos_total IS NOT NULL AND v_desc.usos >= v_desc.cupos_total)
          THEN RAISE EXCEPTION 'DISCOUNT_CHANGED'; END IF;
        v_monto := round(v_subtotal * v_desc.porcentaje::numeric / 100)::integer;
    END IF;
    IF v_subtotal - v_monto <> p_total THEN RAISE EXCEPTION 'PRICE_CHANGED'; END IF;

    INSERT INTO public.reservas(usuario_id, solicitud_id, cliente, instagram, email, nota,
        items, estado, total, subtotal, descuento_codigo, descuento_pct, descuento_monto)
    VALUES(p_usuario, p_solicitud, btrim(p_cliente), nullif(p_instagram,''), p_email, nullif(p_nota,''),
        v_items, 'pendiente', p_total, v_subtotal::integer, v_desc.codigo, v_desc.porcentaje, v_monto)
    RETURNING * INTO v_res;

    FOR v_par IN SELECT key,value FROM jsonb_each_text(p_items) LOOP
        UPDATE public.productos SET stock = stock - v_par.value::integer WHERE id = v_par.key::bigint;
    END LOOP;
    IF v_desc.id IS NOT NULL THEN
        UPDATE public.descuentos SET usos = usos + 1 WHERE id = v_desc.id;
    END IF;
    UPDATE public.carritos_clientes SET items = '{}'::jsonb, actualizado_en = now() WHERE usuario_id = p_usuario;
    RETURN pg_catalog.to_jsonb(v_res);
END;
$$;
REVOKE ALL ON FUNCTION public.crear_reserva_cuenta(uuid,uuid,jsonb,text,text,text,text,integer,text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.crear_reserva_cuenta(uuid,uuid,jsonb,text,text,text,text,integer,text) TO service_role;
COMMIT;
