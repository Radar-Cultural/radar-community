# Fixtures sintéticos de interoperabilidad

Estos documentos fueron generados por el productor real de Luna (`cultural_export`) el
29 de noviembre de 2026, sobre una base SQLite nueva temporal, para probar el consumidor Radar.
Son eventos **DEMO SINTÉTICOS**, no programación real. Nunca se importan a bases existentes,
ni a `test.radarcultural.mx` ni a producción.

`luna-v1-structured.json` y `.html` pertenecen a la misma generación del productor
(`/tmp/luna-open-export-fixtures/structured-v2`): ubicación y zona confirmadas ficticiamente,
derechos CC0 y aceptación expresamente sintéticos. Sirven para detectar divergencias de
contrato, hashes, UUID, fechas, admisión y microdatos entre aplicaciones.

`luna-v1-country-unknown.json` conserva la dirección textual sin inventar país. El resultado
correcto del consumidor es cuarentena y ningún evento publicado.

Las pruebas leen estos documentos exclusivamente dentro de `TestCase` en la base temporal.
Los documentos no acreditan licencia, aprobación, despliegue ni programación real de Luna.

`luna-v1-program.json` y `.html` proceden de otra ejecución real del productor en una base
nueva (`/tmp/luna-open-export-fixtures/multi-schedule`), con dos actividades sintéticas de la
misma ficha en días sucesivos. Conservan títulos, fechas, sede, modalidad y estado; la ficha
abarca ambos horarios. Prueban que la recopilación no descarte sesiones futuras ni cree dos
funciones independientes por interpretar erróneamente el programa interno.
