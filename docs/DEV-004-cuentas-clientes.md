# DEV-004 · Cuentas de clientes y seguimiento de pedidos

## Alcance y decisiones
- Supabase Auth, código temporal por correo (OTP). El primer acceso verificado activa una cuenta; no se guardan contraseñas de clientes en tablas de Scene One.
- Navegación pública y carrito temporal para visitas; se exige cuenta verificada para confirmar nuevas reservas cuando la función está habilitada.
- El carrito de una cuenta guarda identificadores de producto y cantidades. Se reconstruye con precios/stock actuales y se recupera al volver a iniciar sesión; la sesión de Streamlit puede perderse al recargar o cerrar el navegador. No se almacenan tokens en URL ni cookies personalizadas.
- Reservas y compras confirmadas nuevas se vinculan por UUID de Auth. No se asignan reservas antiguas por nombre, Instagram ni correo. Ventas de POS no se enlazan automáticamente. El historial distingue pendiente, vendida y cancelada; no simula seguimiento de despacho.
- Las cuentas no otorgan privilegios administrativos. El cliente de Auth y el cliente privilegiado del servidor son distintos. RLS restringe carritos e historial a su propietario; los permisos de lectura del historial excluyen datos internos y comprobantes de pago.
- El checkout nuevo valida stock, precio total y descuento, y registra reserva, descuenta stock y vacía carrito en una transacción; una solicitud puede reintentarse de forma idempotente. La lógica histórica de POS/cancelaciones todavía necesita auditoría de concurrencia.
- No se crean usuarios de prueba, prendas, ventas ni reservas en producción durante esta fase.

## Activación (funcionalidad todavía deshabilitada; migraciones de producción ya ejecutadas)
1. Revisar y respaldar la base de datos. Probar primero en una instancia aislada con datos sintéticos.
2. Para entornos nuevos, revisar y aplicar `app/database/dev004_cuentas_clientes.sql` y luego `app/database/dev004_privilegios_residuales.sql` una sola vez en el entorno objetivo. En producción ya se aplicaron ambas (ver registro al final). Es aditivo, no reasigna datos históricos. Mantener la restricción de las demás tablas y privilegios de `service_role`.
3. En Supabase Auth, habilitar email y registro público, mantener confirmación de correo, revisar URL del sitio, límites de envío, CAPTCHA/abuso y expiración del OTP. Configurar SMTP propio para destinatarios externos. Editar **Confirm sign up** y **Magic link or OTP** para enviar el código con `{{ .Token }}` (sin enlaces de acceso si se desea solo código).
4. En Render, agregar `SUPABASE_AUTH_KEY` con la clave publicable del mismo proyecto, sin reemplazar `SUPABASE_KEY` privada de servidor. Mantener ambas separadas. El código nuevo está apagado por defecto; habilitar `SCENE_ONE_ACCOUNTS_ENABLED=true` solo tras verificar la migración, la entrega de correo y la revisión del código.
5. Validar las pruebas de aceptación en un entorno aislado; no promover a producción hasta revisar resultados. Si hay incidencias, mantener/desactivar la bandera; no borrar las columnas ni los registros vinculados para volver atrás.
6. Antes de un piloto comercial, revisar que los comprobantes de pago no queden accesibles en el bucket público de imágenes, y definir política de privacidad y retención de datos. La verificación de correo no verifica identidad civil.

## Pruebas de aceptación (pendientes de ejecución)
- Visita: explorar catálogo, agregar al carrito y no poder confirmar reserva sin cuenta.
- Cuenta A: recibir OTP, rechazar código incorrecto/vencido, verificar correo, agregar y modificar carrito; recargar, autenticar de nuevo y recuperar cantidades.
- Cuenta B: no ver carrito, reservas ni compras de A, incluso consultando directamente la API con un token propio. No acceder a pagos, notas ni tablas administrativas. Sin autenticación, no leer historial.
- Cierre de sesión: limpiar carrito local, boleta y campos personales; iniciar sesión de otra cuenta no hereda información.
- Confirmación: precio vigente, stock suficiente, descuento vigente, correo verificado, UUID correcto. Reintentos no duplican reserva. Probar dos clientes sobre la última unidad, fallo a mitad de reserva y cambios simultáneos desde POS.
- Administrador: confirmar/cancelar una reserva de cuenta; revisar cliente asociado, número de compra y estado en el historial; POS antiguo sigue operativo sin enlazar ventas a cuentas por similitud de nombre.
- La tienda y /admin funcionan con la bandera apagada y encendida; sin cambios en autenticación de equipo.
- Confirmar envío real de correo a dos beta testers autorizados, descarga de boleta y manejo de errores sin exponer información técnica.
- Revisar expiración de sesión, recuperación de acceso por correo y comportamiento móvil.


## Registro de ejecución · Fase B (30 de diciembre de 2026, hora de Chile)
Migraciones aplicadas a BaseDato Scene One:
- `20261231033750_dev004_cuentas_clientes`: tabla de carritos, relación UUID con reservas/clientes/compras, cinco políticas de propiedad, permisos por columna, índices y función transaccional de reserva.
- `20261231033831_dev004_privilegios_residuales`: revoca permisos residuales TRUNCATE, REFERENCES y TRIGGER sobre las diez tablas previas y acceso de roles públicos a las nueve secuencias. No ejecuta truncado ni borra datos.

**No repetir estas migraciones en producción.** Ambas ya se aplicaron. Los registros comerciales y Auth estaban vacíos antes de aplicar ambas; permanecen vacíos. No se hizo una copia de seguridad completa ni se dispuso de un entorno aislado con la misma configuración. Se decidió aplicar solo DDL aditiva y revocación de privilegios, manteniendo apagada la función en Render y sin fusionar el PR.

Verificación posterior:
- 11/11 tablas públicas con RLS y permisos CRUD del servidor conservados; anon no tiene permisos de datos; authenticated accede únicamente a su carrito y a las columnas autorizadas de su historial. 9/9 secuencias conservan USAGE para service_role y no tienen acceso para anon/authenticated.
- 4 relaciones a auth.users, restricciones validadas e índices nuevos válidos. Identificador de solicitud único.
- Función de reserva SECURITY INVOKER, search_path vacío; EXECUTE únicamente para service_role entre los roles de API.
- Prueba SQL con roles simulados y rollback: cliente no lee pagos ni CRM, no inserta carrito ajeno, no ejecuta función privilegiada; anon no lee carrito/historial; servidor rechaza carrito vacío. Sin registros de prueba persistentes.
- Advisor de seguridad: se mantiene el aviso informativo preexistente de RLS sin política en public.opciones (acceso exclusivo del servidor, que conserva permisos). No se añadió política pública.
- Pendiente: pruebas positivas y aislamiento de lectura entre dos cuentas reales de beta en entorno controlado; checkout con prendas reales/sintéticas de prueba, concurrencia con POS, correo OTP, recuperación de sesión/carrito, integración de aplicación y revisión de comprobantes privados, CAPTCHA y copia de seguridad. No implica certificación de seguridad.


## DEV-004 · Fase D — revisión de seguridad (31 de diciembre de 2026, hora de Chile)
- SQL: aplicada `20261231035727_dev004_validacion_carrito` en producción. El trigger valida hasta 50 variantes, IDs decimales positivos y cantidades enteras de 1 a 999; genera la versión temporal en el servidor. Función SECURITY INVOKER en esquema no expuesto, sin acceso de anon/authenticated. No repetir esta migración en producción.
- Pruebas SQL con dos identidades y registros sintéticos transitorios, en transacciones con ROLLBACK y IDs explícitos: A y B solo leen su carrito, reserva y compra; A no puede escribir el carrito de B ni cambiar propietario; pagos internos no legibles; JWT anónimo no puede leer datos privados. Reintento con solicitud existente devuelve la misma reserva, precio y stock incorrectos se rechazan sin alterar inventario. Validación de carrito rechaza valores malformados o excesivos y reemplaza marcas de tiempo manipuladas. Comprobado después que las siete tablas comerciales/Auth probadas siguen vacías. Sin correos enviados ni cuentas persistentes.
- Reauditoría: RLS activo en 11 tablas públicas y en storage.objects/buckets; permisos de servidor conservados; anon sin permisos de datos en tablas públicas; authenticated solo lee columnas autorizadas y escribe carritos propios. Advisor mantiene INFO sobre public.opciones sin políticas (servidor exclusivo). No se trata de una auditoría externa.
- Storage: se comprobó que imagenes es público, contiene 10 archivos (4 banners, 2 logos, 4 productos), ninguno en comprobantes. El código de la rama evita guardar comprobantes en imagenes. Guarda referencias internas en bucket comprobantes, requiere sesión admin y verifica que el bucket sea privado. Visualización en memoria dentro de sesión admin; no enlaces públicos ni firmados. Exportación de comprobantes comerciales HTML ya no incluye capturas bancarias; estas se conservan para consulta interna. Límite 5 MiB, comprobación de cabeceras PNG/JPEG/WebP (no análisis antivirus ni validación integral de imágenes).
- **Pendiente de configuración manual:** en Supabase Storage crear bucket `comprobantes`, privado (Public bucket OFF), 5 MB, MIME image/png, image/jpeg, image/webp. No crear políticas de acceso para anon/authenticated. No editar directamente las tablas de Storage: usar Dashboard/API. La app bloqueará el uso si falta o es público. No hay archivos antiguos que migrar según el inventario actual; el main actualmente desplegado conserva el mecanismo anterior hasta actualizarlo. No subir comprobantes reales antes de desplegar y validar la ruta privada.
- Beta: la rama requiere una lista explícita `SCENE_ONE_BETA_EMAILS` (separada por comas, sin comodines). Sin lista no autoriza cuentas. La bandera `SCENE_ONE_ACCOUNTS_ENABLED` sigue apagada. Esta lista solo controla la app, no el endpoint de registro de Supabase. Mantener Allow new users to sign up desactivado mientras no se hagan pruebas de registro; para la beta, prever aprovisionamiento controlado o restricción de registro en Auth. Antes del acceso comercial implementar CAPTCHA compatible con OTP y protección efectiva de endpoints. La demora de login admin es por sesión, no un límite distribuido; revisión pendiente.
- CI: compilación de app/APP.py y 10 pruebas offline aprobadas en ejecución 52897787906, commit a19e119ff7586e715bb75abb9a764643d934a13a. Pruebas usan dobles para Streamlit/Storage/Auth y no validan entrega de correo, SDK real ni renderizado. 
- No se fusionó PR #4 ni se desplegó el código nuevo. Pendientes antes de campo: verificar bucket, configurar beta, preparar respaldo/entorno de prueba, comprobar SDK y flujo real de OTP, comprobar carga privada y aislamiento vía API real. Pendientes antes de comercial: CAPTCHA y registro API, auditoría de concurrencia POS y cancelaciones, sesión persistente si se requiere, política de privacidad/retención. 
