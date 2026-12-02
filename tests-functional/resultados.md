# Resultados de las pruebas funcionales

> Ejecución: 2026-12-02, Python 3.10.12, pytest 9.2.0 + pytest-cov (coverage.py 7.16.2), newman 6.
> BD: Postgres 17 local en Docker (`sqa-pg`, puerto 5434) con `sut/demo/schema_local.sql` y los catálogos y
> usuarios de `sut/scripts/reset_demo.py`. API con `DISABLE_SYNC=1` (sin Google Sheets).
> Artefactos: [`results/junit.xml`](results/junit.xml), [`results/coverage.txt`](results/coverage.txt),
> [`results/coverage.xml`](results/coverage.xml), [`results/htmlcov/index.html`](results/htmlcov/index.html),
> [`results/pytest_output.txt`](results/pytest_output.txt), [`results/newman_cli.txt`](results/newman_cli.txt),
> [`results/newman_junit.xml`](results/newman_junit.xml), [`results/newman_report.html`](results/newman_report.html).

## 1. Resumen

| Suite | Tipo | Casos ejecutados | Aprobados | Fallidos | % de éxito |
|---|---|---:|---:|---:|---:|
| `test_routing.py` (32 casos ED/CR/SA/EN → 37 ejecuciones parametrizadas) | Unitaria, caja blanca | 37 | 37 | 0 | 100 % |
| `test_caminos_api.py` (UT-01…08, GC-01…09) | Caminos independientes + fronteras | 17 | 15 | **2** | 88.24 % |
| `test_health.py` (HC-01…03) | Unitaria + integración | 3 | 3 | 0 | 100 % |
| `test_integracion_ts01.py` (TS-01: TC-01…05) | Integración | 5 | 5 | 0 | 100 % |
| `test_seguridad.py` (SEC-01…08) | Seguridad / control de acceso | 8 | 3 | **5** | 37.50 % |
| `sut/tests/test_checkin.py` (del equipo) | Integración | 24 | 24 | 0 | 100 % |
| `sut/tests/test_chat.py` (del equipo) | Unitaria (LLM simulado) | 11 | 11 | 0 | 100 % |
| **Total PyTest** | | **105** | **98** | **7** | **93.33 %** |
| Postman/newman: peticiones | Caja negra | 18 | 17 | 1 | 94.44 % |
| Postman/newman: aserciones (estado + tiempo + esquema + negocio) | Caja negra | 65 | 63 | 2 | 96.92 % |
| Smoke test (`smoke_test.sh`) | Humo | 4 verificaciones | 4 | 0 | 100 % |

Tiempo total de la suite PyTest: 38.3 s (la mayor parte en `test_checkin.py`, que reinicia la demo antes de
cada caso). Tiempo de respuesta en newman: promedio 34 ms, mínimo 2 ms, máximo 215 ms (el login, por bcrypt).

## 2. Cobertura (coverage.py, `--cov-branch`)

| Alcance | Sentencias | % sentencias | Ramas | % ramas |
|---|---:|---:|---:|---:|
| **Todo el backend** (14 módulos) | 738 / 1,541 | **47.89 %** | 113 / 378 | **29.89 %** |
| **Alcance de la API** (sin la capa de sincronización con Sheets: `sync_engine`, `mapping`, `sheets_client`, `main`, `sync_once`) | 738 / 1,168 | **63.18 %** | 113 / 272 | **41.54 %** |
| `api.py` | 428 / 610 | 70.16 % | 61 / 140 | 43.57 % |
| `routing.py` | 15 / 15 | **100 %** | 4 / 4 | **100 %** |
| `checkin.py` | 105 / 113 | 92.92 % | 24 / 26 | 92.31 % |
| Funciones objetivo: `update_tiempos`, `get_camiones`, `health` | 17/17, 7/7, 6/6 | **100 %** | 6/6, 2/2, 0/0 | **100 %** |

Notas de interpretación:

* La capa de sincronización (`sync_engine.py`, 247 sentencias) tiene 0 % porque necesita credenciales de
  Google y un Sheet real; probarla exige *mocks* de `gspread`, lo que queda fuera de este portafolio (`TODO`).
* coverage.py mide ramas **a nivel de línea** (saltos entre líneas). Las decisiones dentro de comprensiones,
  ternarios y `or` que Radon cuenta (ver [`../metrics-static/mccabe.md`](../metrics-static/mccabe.md)) no
  aparecen como ramas en coverage. Por eso `get_camiones` tiene "2/2 ramas" aunque su V(G) es 13. La
  cobertura de esas 13 decisiones se garantiza por diseño: GC-03 y GC-04 fuerzan ambos valores de cada `or`.

## 3. Justificación técnica de cada fallo

Los 7 fallos de PyTest y los 2 de newman son **defectos reales del SUT**, no errores del arnés. Cada prueba
afirma el comportamiento correcto o el requisito de seguridad y falla porque el código no lo cumple.

| Prueba | Resultado observado | Causa raíz (código) | Severidad | Corrección propuesta |
|---|---|---|---|---|
| **UT-06** `existente_con_entrada_y_salida_nueva_del_cuerpo` | `HTTP 500 Internal Server Error` | `api.py:update_tiempos`: `en` sale de la BD (`numeric(15,6)` → `decimal.Decimal`) y `ex` del JSON (`float`); `ex - en` lanza `TypeError: unsupported operand type(s) for -: 'float' and 'decimal.Decimal'`. Es el **flujo normal** (la entrada se registra primero y la salida después), así que en producción completar un tiempo de servicio falla siempre que la entrada ya estaba guardada. | Alta | Convertir ambos a `float` (o ambos a `Decimal`) antes de restar. |
| **UT-07** `frontera_entrada_a_medianoche` | `200`, pero `duration_days = NULL` (esperado 0.25) | `if en and ex:` evalúa la **veracidad** y `0.0` (00:00 en fracción de día de Excel) es falso. Defecto de **valor frontera** clásico. | Media | `if en is not None and ex is not None:` |
| **SEC-01** `cambiar_password_ajena_sin_token` | `200`; luego el login con la contraseña nueva da `200` | `PUT /usuarios/{id}` no declara ninguna dependencia de autenticación. Cualquiera en la red puede **cambiar la contraseña de cualquier usuario, incluido el administrador** (toma de cuenta). | **Crítica** | `Depends(require_role("Administrador"))`, o el propio usuario para su contraseña. |
| **SEC-02** `desactivar_usuario_sin_token` | `200` | `DELETE /usuarios/{id}` sin autenticación. | Crítica | `require_role("Administrador")` |
| **SEC-03** `listar_usuarios_sin_token` | `200` con 7 usuarios | `GET /usuarios` sin autenticación: expone usuarios, roles y áreas. | Alta | `require_role("Administrador", "Supervisor")` |
| **SEC-04** `archivar_turno_sin_token` | `200` | `POST /turno/archivar` sin autenticación: cualquiera puede cerrar un turno y sacar del patio todos sus camiones. | Crítica | `require_role("Administrador", "Supervisor")` |
| **SEC-05** `mover_camion_sin_token` | `200` | `PUT /camiones/{id}` sin autenticación. Además se salta la regla "el operador solo mueve camiones de su área" que sí aplica `avanzar`. | Crítica | `Depends(get_operador_area)` + misma regla de área |
| newman: *Seguridad: GET /usuarios sin token debería ser 401* (2 aserciones: estado y esquema de error) | `200` con la lista de usuarios | Mismo defecto que SEC-03, confirmado ahora por HTTP desde fuera del proceso. | Alta | ídem |

**Prueba de caracterización UT-08** (pasa): documenta que `salida < entrada` se acepta y guarda una duración
negativa (−0.25). No es un fallo del arnés sino un hallazgo de validación faltante (deuda B3).

**Comportamiento del duplicado en `POST /corridas`:** el SUT responde **409 Conflict** con
`"Ya existe una corrida serie=… para <fecha>"` (verificado en TC-02 y en newman). Es el comportamiento
correcto. Nótese, sin embargo, que `POST /corridas` **tampoco pide token**, igual que el resto de `/corridas`.

## 4. Trazabilidad

| Requisito / riesgo | Casos |
|---|---|
| Ruta del camión según `needs_*` (routing) | ED-01…04, CR-01…13, SA-01…12, EN-01…03 |
| Tiempos de servicio (`PUT /tiempos`) | UT-01…08 |
| Vista del patio (`GET /camiones`) y regla de área del operador | GC-01…09, SEC-07 |
| Autenticación JWT | TC-01, SEC-06, newman "1. Autenticación" |
| Control de acceso | SEC-01…05, SEC-07, SEC-08 |
| Ciclo de vida completo (corrida → entrada → avance → salida) | TS-01 (TC-01…05), newman "2. Corridas" y "3. Flujo del patio" |
| Disponibilidad | HC-01…03, `smoke_test.sh`, newman "0. Disponibilidad" |
| Check-in NFC/QR (equipo) | `sut/tests/test_checkin.py` |

## 5. Cómo reproducir

```bash
tests-functional/run_tests.sh       # PyTest + cobertura (levanta Postgres en Docker si no existe)
tests-functional/run_newman.sh      # levanta la API si no está, corre smoke + newman
tests-functional/smoke_test.sh http://localhost:8000
```
