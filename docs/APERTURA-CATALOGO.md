# Apertura pública · versión de catálogo
Se separa de DEV-004 (PR #4 en borrador). No se activa registro, carrito persistente, pagos en línea ni reservas públicas. El catálogo usa productos activos con stock y muestra precio CLP, talla y fotos. Mientras esté vacío, muestra un aviso de próximas prendas sin fingir disponibilidad. Se conserva diseño/configuración salvo texto de portada de catálogo; contacto por el Instagram configurado. Administración conserva sus rutas y operaciones.
 
## Protección
- Los comprobantes nuevos utilizan el bucket privado comprobantes, verificado previamente con 5 MiB y MIME PNG/JPEG/WebP. Se guardan referencias internas y no se incorporan capturas bancarias al HTML descargable. Se exige admin y bucket privado; no se abren referencias públicas antiguas.
- Separación de contexto público/admin y limpieza de datos locales; demora de intentos admin por sesión (no distribuida).
- SCENE_ONE_PUBLIC_RESERVATIONS_ENABLED apagado por defecto. No habilitar sin probar concurrencia, precio/stock, cancelación, confirmación, recuperación, correo y privacidad.
- SCENE_ONE_ACCOUNTS_ENABLED permanece apagado; DEV-004 sigue pendiente de pruebas reales, copia completa, CAPTCHA y despliegue. El hook de beta queda habilitado con lista vacía según captura y consulta de BD.
 
## Antes de anunciar
1. Verificar despliegue y abrir / y /admin, comprobar inicio de sesión administrativo. 
2. El propietario carga prendas reales, tallas, precios CLP, stock y fotos propias desde Inventario.
3. Confirmar contacto/redes, disponibilidad, modalidad de pago y entrega; revisar requisitos comerciales y de privacidad aplicables antes de recibir ventas. 
4. Verificar desde celular y computador que el catálogo coincide con Inventario; no aceptar pedidos en línea.
5. No subir comprobantes reales hasta probar lectura y escritura privada con imagen ficticia sin información bancaria.
6. Guardar respaldo manual de DB, archivos y configuración; no hay respaldo completo verificado.
 
No se deben crear prendas, cuentas ni ventas ficticias en producción para probar sin autorización. Pruebas offline no equivalen a aceptación en terreno. Si se debe revertir, no volver a habilitar el mecanismo antiguo de capturas públicas con datos reales.
