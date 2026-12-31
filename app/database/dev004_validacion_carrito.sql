-- DEV-004 D: validate cart payloads at the database boundary and use server timestamps.
BEGIN;
CREATE SCHEMA IF NOT EXISTS scene_one_private;
REVOKE ALL ON SCHEMA scene_one_private FROM PUBLIC, anon, authenticated;
CREATE FUNCTION scene_one_private.validar_carrito_cliente()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path = ''
AS $$
BEGIN
    IF NEW.items IS NULL OR jsonb_typeof(NEW.items) <> 'object'
       OR octet_length(NEW.items::text) > 16000 THEN
        RAISE EXCEPTION 'INVALID_CART' USING ERRCODE='23514';
    END IF;
    IF (SELECT count(*) FROM jsonb_each(NEW.items)) > 50 OR EXISTS (
        SELECT 1 FROM jsonb_each(NEW.items) AS it
        WHERE it.key !~ '^[1-9][0-9]{0,17}$'
           OR jsonb_typeof(it.value) <> 'number'
           OR it.value::text !~ '^[1-9][0-9]{0,2}$'
    ) THEN
        RAISE EXCEPTION 'INVALID_CART' USING ERRCODE='23514';
    END IF;
    NEW.actualizado_en := clock_timestamp();
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION scene_one_private.validar_carrito_cliente() FROM PUBLIC, anon, authenticated;
CREATE TRIGGER validar_carrito_cliente
BEFORE INSERT OR UPDATE ON public.carritos_clientes
FOR EACH ROW EXECUTE FUNCTION scene_one_private.validar_carrito_cliente();
COMMIT;
