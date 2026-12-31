# DEV-004 E — Preparación de beta cerrada
Fecha: 31-12-2026. Estado: preparación, sin activación ni pruebas de campo.

## Infraestructura comprobada
- Producción sigue en Alpha 0.2.2 (commit ca5e78c). PR #4 permanece en borrador.
- BaseDato Scene One: migraciones B/D aplicadas, sin cuentas ni registros comerciales. Bucket público imagenes tiene 10 archivos comerciales. No existe aún comprobantes.
- Nueva migración 20261231164638_dev004_beta_registro aplicada: lista privada scene_one_private.beta_correos, vacía; función public.scene_one_beta_before_user_created(jsonb), SECURITY INVOKER, sin EXECUTE para roles de API. Permisos de lectura/ejecución únicamente para supabase_auth_admin entre los roles de aplicación. La función está creada pero el hook NO está conectado a Auth.
- Pruebas SQL: autorización de correo normalizado, rechazo de correo desconocido, anónimo, proveedor distinto y evento inválido; 5 casos pasaron como propietario SQL con rollback. El conector no permite SET ROLE supabase_auth_admin; se verificaron sus grants y política, no una ejecución real desde Auth. Cero correos autorizados persistentes.
- Render: SCENE_ONE_ACCOUNTS_ENABLED=false; SCENE_ONE_BETA_EMAILS vacío; claves existentes conservadas. Guardado sin despliegue.
- CI ampliado con instalación de requirements y comprobación offline de las interfaces reales de SDK, además de las pruebas de Fase D. No utiliza credenciales ni realiza solicitudes a Supabase. Ejecución 53002548365 aprobó ambas tareas con supabase 2.32.0, streamlit 1.63.0 y pandas 3.0.5; posteriormente se añadió la validación OTP de ocho dígitos.

## Puertas de entrada a la beta
1. Crear bucket privado comprobantes mediante Storage > New bucket. Public OFF, 5 MB, image/png,image/jpeg,image/webp; sin políticas para visitantes/clientes. Confirmar que no existe contenido sensible en imagenes.
2. Mientras se prepara, mantener desactivado Allow new users to sign up en Authentication > Sign In / Providers. Verificar Email ON, Confirm email ON, acceso anónimo OFF, OTP 8 dígitos / 600 segundos, 30 correos/h y 60 s por usuario. No asumir que el SMTP funciona solo porque se guardó. El Advisor detectó OTP inferior a 8 dígitos; la rama ahora exige 8 dígitos. Cambiar el ajuste de Auth antes de habilitar la beta. Las plantillas con {{ .Token }} no necesitan cambiar.
3. Authentication > Auth Hooks > Before User Created: seleccionar Postgres y public.scene_one_beta_before_user_created. Guardar y confirmar. No sustituir otros hooks existentes sin revisión. Con la lista vacía, el hook debe rechazar todos los registros nuevos. Solo después se habilitará el registro controlado.
4. Obtener dos correos de participantes que hayan aceptado probar. No usar correos inventados, contraseñas ni OTP compartidos. Cargar los mismos correos normalizados en la lista privada de BD y SCENE_ONE_BETA_EMAILS de Render. Verificar coincidencia sin publicar direcciones en GitHub. Mantener bandera apagada hasta completar los demás controles.
5. Preferir proyecto/entorno aislado con configuración equivalente y credenciales distintas. No se creó un servicio adicional ni rama Supabase de pago; no hay entorno remoto aislado ni backup completo confirmado. Si se decide usar el proyecto actual vacío para una beta controlada, hacerlo con autorización, respaldo verificable y sin datos de terceros ajenos a la prueba. No mezclar ventas reales con las de prueba.
6. Validar CI y código, revisión de fallos de concurrencia POS/cancelación, seguridad del almacenamiento; desplegar primero con bandera apagada y probar tienda y /admin. Verificar que la versión antigua ya no está activa antes de subir comprobantes. Después, activar registro controlado y bandera solo para el período de prueba.
7. Registrar prendas con el equipo (se sugiere una variante de stock 2 y otra de stock 1, claramente identificadas como prueba si se usa un entorno aislado). No modificar inventario comercial sin autorización.

## Matriz de pruebas de campo (todas pendientes)
ID | Prueba | Resultado esperado
---|---|---
E01 | Visitante no autorizado | Puede navegar; no recibe OTP ni confirma reserva durante beta
E02 | Registro A | Recibe OTP en correo externo, código válido activa cuenta
E03 | Código incorrecto, vencido y reutilizado | Rechazado
E04 | Carrito | Agregar, modificar, quitar; cerrar/recargar, reingresar y recuperar
E05 | Otro dispositivo | Recupera carrito; detectar conflicto si cambia simultáneamente
E06 | Cuenta B | No ve ni modifica carrito, reservas ni compras de A; repetir vía API
E07 | Pedido | Precio y stock vigentes; reserva con UUID, código, total y carrito vacío
E08 | Última unidad | Dos solicitudes concurrentes; no sobreventa, incluido POS
E09 | Reintento | No duplica reserva ni descuenta stock dos veces
E10 | Cancelación | Estado correcto; devolver stock y cupo de descuento una vez
E11 | Confirmación administrativa | Compra, cliente, ventas, estado e historial coinciden
E12 | Comprobante | Imagen de prueba sin datos bancarios; bucket privado, admin autorizado, enlace público denegado
E13 | Cierre de sesión y cambio de cuenta | Datos anteriores no visibles; admin separado
E14 | Correo de reserva | Boleta recibida o descarga disponible; no exponer errores técnicos
E15 | Móvil y computador | Navegación, formularios y estados utilizables
E16 | Recuperación de fallo | Error controlado, sin registros parciales ni pérdida de carrito

Registrar resultado (aprobado/fallido/bloqueado), fecha, evidencia sin datos sensibles, ID de incidencia y corrección. No declarar aprobada una prueba sin ejecutarla.

## Cierre o incidente
Desactivar SCENE_ONE_ACCOUNTS_ENABLED y desplegar la configuración; desactivar nuevos registros en Auth, retirar acceso beta según necesidad, conservar evidencias y registros para revisión. No borrar datos automáticamente. No volver a una versión que almacena comprobantes en bucket público si existen pagos reales. CAPTCHA, protección admin distribuida, concurrencia y política de privacidad/retención pendientes de aprobación comercial. La lista de Auth controla cuentas nuevas, no elimina abuso OTP contra cuentas existentes. La lista de Render controla la app, no la API por sí sola.
