-- DEV-003: campos opcionales para la historia de marca. No modifica contenido existente.
BEGIN;
ALTER TABLE public.config
  ADD COLUMN about_titulo text,
  ADD COLUMN about_intro text,
  ADD COLUMN about_historia text,
  ADD COLUMN about_drops text,
  ADD COLUMN about_comunidad text,
  ADD COLUMN about_vision text,
  ADD COLUMN about_foto_historia text,
  ADD COLUMN about_foto_comunidad text;
COMMIT;
