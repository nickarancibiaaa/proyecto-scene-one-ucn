# DEV-004 · Reanudación: CAPTCHA y acceso por OTP
Base: main con layout editorial y Sobre nosotros. El PR #4 conserva la implementación experimental de carritos/pedidos; no fusionarlo directamente sobre el nuevo layout.

## Configuración
1. Crear widget gratuito Cloudflare Turnstile en cuenta del propietario: nombre Scene One - Acceso, hostname exacto scene-one-page.onrender.com, modo Managed, pre-clearance desactivado. No se requiere cambiar DNS ni contratar plan.
2. Guardar sitekey pública en Render SCENE_ONE_TURNSTILE_SITE_KEY. Guardar secret key exclusivamente en Supabase Authentication > Attack Protection, proveedor Cloudflare Turnstile. No poner secret en GitHub, Render, chat o navegador.
3. Mantener beta cerrada y registros nuevos desactivados durante configuración. Desplegar rama revisada después de CI, comprobar widget real en navegador y activar CAPTCHA en Supabase; confirmar que la API de Auth rechaza solicitudes OTP sin token o con token inválido antes de permitir registros. No usar claves de prueba en producción.
4. Autorizar dos correos reales con consentimiento en ambas listas (BD y Render). Habilitar nuevos registros únicamente con Before User Created hook activo y verificado. Verificar Email ON, Confirm email ON, 8 dígitos, 600 s, 30 correos/h, intervalo 60 s.
5. Pruebas: CAPTCHA válido, inválido, vencido y reutilizado; bloqueo de OTP directo sin CAPTCHA; registro autorizado, rechazo no autorizado, entrega real Gmail, inicio de sesión existente, código incorrecto/vencido/reutilizado, reenvío, cierre de sesión y dos identidades independientes. Probar móvil y escritorio, errores de red y bloqueadores. No enviar códigos ni crear cuentas sin participación del propietario.
6. Antes del lanzamiento general, revisar política de privacidad, proveedor transaccional si volumen exige, respaldo y protección admin distribuida. Las reservas, carrito persistente e historial requieren integrar DEV-004 sobre main actual y superar pruebas funcionales/concurrencia. No confundir CAPTCHA con autorización de cuenta.
 
## Decisiones técnicas
La app requiere un token con formato válido antes de llamar sign_in_with_otp, transmite captcha_token a Supabase, rota el componente tras intento y aplica demora local de 60 s. La prueba de autenticidad y uso único corresponde a Supabase/Cloudflare, no al cliente ni al formato del token. No validar dos veces el mismo token. El código OTP se verifica por el endpoint /verify y sus límites propios. La protección nativa de Supabase debe quedar habilitada; la aplicación sola no protege llamadas directas. El componente depende del script oficial de Cloudflare en el navegador, sin claves privadas.
 
No modificar la paleta, el catálogo, About ni la administración. Mantener el PR en borrador hasta revisar CI y configuración. Si faltan claves o falla el desafío, el código nuevo no envía OTP. En caso de incidente deshabilitar cuentas/registros, no degradar la protección para abrir al público.
