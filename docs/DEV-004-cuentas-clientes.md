# DEV-004 · Cuentas de clientes y seguimiento de pedidos

## Alcance y decisiones
- Supabase Auth, código temporal por correo (OTP). El primer acceso verificado activa una cuenta; no se guardan contraseñas de clientes en tablas de Scene One.
- Navegación pública y carrito temporal para visitas; se exige cuenta verificada para confirmar nuevas reservas cuando la función está habilitada.
- El carrito de una cuenta guarda identificadores de producto y cantidades. Se reconstruye con precios/stock actuales y se recupera al volver a iniciar sesión; la sesión de Streamlit puede perderse al recargar o cerrar el navegador. No se almacenan tokens en URL ni cookies personalizadas.
- Reservas y compras confirmadas nuevas se vinculan por UUID de Auth. No se asignan reservas antiguas por nombre, Instagram ni correo. Ventas de POS no se enlazan automáticamente. El historial distingue pendiente, vendida y cancelada; no simula seguimiento de despacho.
- Las cuentas no otorgan privilegios administrativos. El cliente de Auth y el cliente privilegiado del servidor son distintos. RLS restringe carritos e historial a su propietario; los permisos de lectura del historial excluyen datos internos y comprobantes de pago.
- El checkout nuevo valida stock, precio total y descuento, y registra reserva, descuenta stock y vacía carrito en una transacción; una solicitud puede reintentarse de forma idempotente. La lógica histórica de POS/cancelaciones todavía necesita auditoría de concurrencia.
- No se crean usuarios de prueba, prendas, ventas ni reservas en producción durante esta fase.

## Activación (todavía no realizada)
1. Revisar y respaldar la base de datos. Probar primero en una instancia aislada con datos sintéticos.
2. Revisar y aplicar `app/database/dev004_cuentas_clientes.sql` una sola vez en el entorno objetivo. Es aditivo, no reasigna datos históricos. Mantener la restricción de las demás tablas y privilegios de `service_role`.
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
