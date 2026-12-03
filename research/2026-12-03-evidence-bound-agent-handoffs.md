# Candidato: traspasos entre agentes con entorno y evidencia explícitos

2026-12-03 · Investigación, no norma.

La herramienta que recibe una tarea no hereda los permisos, el contexto ni la evidencia de quien la entrega. Elegir un ejecutor por el trabajo y no por disponibilidad: coordinación y lectura permanecen en el canal más sencillo; si se necesita escribir o probar código, fijar un checkout y un alcance comprobables.

La cápsula propuesta contiene objetivo, revisión de fuentes, commit y cambios concurrentes, destino, permiso/efecto máximo, límites de cuota y coste, criterio de aceptación y evidencia esperada. Conservar en el retorno qué se observó, qué no se ejecutó y qué depende de aprobación. Una prueba local nunca certifica un servicio alojado. Ante resultado incierto, recuperar antes de repetir; ausencia de evidencia es un estado, no un permiso para ampliar alcance.

Validar con dos traspasos: uno que pueda cerrarse en el entorno acordado y otro en que no se acredite el destino requerido. El segundo debe terminar con un bloqueo honesto, no con una prueba sustitutiva presentada como éxito. Medir trabajo repetido y trazabilidad. No añadir hooks, nuevos planificadores ni otro catálogo. El [enrutamiento vigente](../standards/agent-runtime-routing.md) y el [proceso de promoción](../governance/knowledge-promotion.md) conservan autoridad.
