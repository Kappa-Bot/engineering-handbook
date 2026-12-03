# Candidato: comprobar capacidades desde la sesión receptora

Fecha: 2026-12-03 · Investigación, no norma.

Una operación documentada o visible en la interfaz de un agente puede no estar anunciada por el servicio para la sesión efectiva, no poder invocarse, carecer de autorización para el ámbito o depender de una fuente no disponible. Mezclar estas situaciones produce entregas que solo funcionan para quien las preparó.

**Propuesta de trabajo:** al traspasar un flujo asistido por herramientas, identificar el consumidor, comprobar el anuncio actual y, cuando sea aplicable, validar una operación representativa de solo lectura en la sesión receptora. Registrar fecha, entorno, alcance y resultado sin incluir datos privados. Si no existe una comprobación sin efectos, no sustituirla por una mutación. Una comprobación en otra sesión sirve de contexto, no como prueba de disponibilidad.

**Prueba de valor:** observar si reduce traspasos fallidos y tiempo de diagnóstico. Comparar un segundo flujo de herramientas antes de promoverlo, incluir casos de fallo en cada capa y comprobar que el paso aporta más que el coste de repetirlo. Reutilizar recibos y flujos existentes; no exigir un barrido del catálogo ni ampliación de permisos. La promoción sigue [el proceso de gobierno](../governance/knowledge-promotion.md).
