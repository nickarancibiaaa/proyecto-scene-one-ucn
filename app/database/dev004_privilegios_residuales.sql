-- DEV-004 Fase B: remove residual privileges not required by customer roles.
-- Does not truncate, delete, or update any data.
BEGIN;
REVOKE TRUNCATE, REFERENCES, TRIGGER ON TABLE
    public.clientes, public.compras, public.config, public.correcciones_venta,
    public.descuentos, public.opciones, public.productos, public.reservas,
    public.tandas_finanzas, public.ventas
FROM PUBLIC, anon, authenticated;
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, anon, authenticated;
COMMIT;
