# Retrospectives

One entry per retrospective, oldest first, added by the pull request of the retrospective. Only the
`retrospective` agent reads it. The time in the heading of the last entry marks where the next
retrospective starts.

## 2026-12-09T18:43:16Z

Issues: #1, #2, #3 · Escaped: ninguno · Model: opus

### Applied
- IMP-3 · gate · `scripts/verify.sh` (`no-server-errors`), `tests/no_server_errors/` (protegida) · un entero sin máximo que el esquema admite llegaba a SQLite y daba 500; solo lo encontraban los revisores (#1, #3) · validated: falla al quitar `Field(le=LARGEST_STORED_INTEGER)` de `capacity` (`POST /rooms` con 2^63) y al quitar el tratamiento de `OverflowError` de `SqliteRoomRepository.exists` (4 rutas `/rooms/{room_id}/…`); pasa en main d7b870e con `verify.sh` y `verify.sh --final`, estable en ejecuciones repetidas

### For the plugin
- IMP-1 · spec-reviewer (paso 3): cuando una ronda cambia una regla, contrastar con ella todos los escenarios, pasos de QA y decisiones que la ejercen, también los no cambiados; specifier (paso 3): al escribir la respuesta del owner que cambia una regla, actualizar esos escenarios y nombrarlos en `## Changes` · cualquier proyecto cuyo owner cambie una regla en una ronda posterior puede dejar escenarios con la regla vieja, y ninguna fase lo comprueba antes del build
- IMP-2 · init (paso 6) y `gates.md` («Parallel runs»): ejecutar `verify.sh` y `verify.sh --final` con `TMPDIR`/`TMP`/`TEMP` en una carpeta vacía fuera del proyecto y corregir el gate que deje algo en ella · cualquier runner que escriba en el temporal del sistema junto a una herramienta que lance sesiones en paralelo choca igual; la regla ya existe, falta medirla
- IMP-3 · `no-server-errors` como gate recomendado del catálogo para toda app con API HTTP: peticiones generadas del OpenAPI con pruebas basadas en propiedades, falla con cualquier 5xx · el OpenAPI ya existe y el objetivo se mide sin depender de un revisor
