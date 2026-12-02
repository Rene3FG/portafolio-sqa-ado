# Portafolio Integral de SQA: Auditoría de Calidad y Observabilidad

| | |
|---|---|
| **Alumno** | René Fuentes Guzmán |
| **Matrícula** | 00526634 |
| **Materia** | Calidad de Software, Universidad Anáhuac Oaxaca |
| **Fecha** | 2 de diciembre de 2026 |
| **Sistema auditado** | Backend del Sistema de Control de Autobuses (SCA), ADO Oaxaca, rama `Excel` @ `8bd3af6` |

> Todas las cifras de este documento se obtuvieron **ejecutando** las herramientas sobre el código y la base
> local en Docker el 2026-12-02. Nada se tomó de ejemplos del enunciado. Lo que no se pudo medir está
> marcado como `TODO` en la sección [Pendientes](#pendientes-todo).

**Estructura del repositorio**

| Carpeta | Contenido |
|---|---|
| [`sut/`](sut/) | Copia del backend auditado ([`ORIGEN.md`](sut/ORIGEN.md)) + cambios de la auditoría en commits propios + [`patches/`](sut/patches/) |
| [`metrics-static/`](metrics-static/) | Dimensión 1: mantenibilidad (radon, flake8, bandit, pylint, McCabe, CBO/LCOM, deuda, SonarCloud) |
| [`tests-functional/`](tests-functional/) | Dimensión 2: PyTest (caja blanca), Postman/newman (caja negra), smoke test, cobertura |
| [`tests-performance/`](tests-performance/) | Dimensión 3: k6 + InfluxDB + Grafana en Docker, EXPLAIN, optimización y capturas |

**Decisiones de alcance tomadas durante la auditoría**

1. **El SUT vive en `sut/`, no en un fork.** El repositorio ADO-Project no es del autor: se clonó solo para
   lectura y no se crearon ramas ni se hizo push. La copia base es el commit `47a3eb1` y cada cambio
   posterior va en su propio commit, exportado como parche (ver §5).
2. **Todo corre contra Postgres 17 local en Docker**, con el esquema de `sut/demo/schema_local.sql`; nunca
   contra Supabase. La API corre con `DISABLE_SYNC=1` para no tocar el Google Sheet real.
3. **Los documentos de pruebas del equipo** (`Documento_de_Pruebas_.pdf` y `Test_Scenario_y_Test_Cases`)
   **no estaban disponibles**, así que los 32 casos de `routing.py` (4 ED + 13 CR + 12 SA + 3 EN) y el
   escenario TS-01 (TC-01…05) se rediseñaron con la misma nomenclatura.
4. **flake8 se reporta con `--max-line-length=120`** (164 avisos) porque el equipo ya escribe líneas de
   hasta 120 columnas. El reporte PEP 8 estricto de 79 columnas (541 avisos) también se incluye.
5. **Las métricas estáticas se calculan sobre la copia base** (`run_static.sh` extrae `47a3eb1`), para que
   no cambien al agregar `/health` y la migración.
6. **Las pruebas afirman el comportamiento correcto**, así que fallan donde el SUT tiene defectos.
   Ningún fallo se marcó `xfail` para esconderlo.
7. **La subconsulta de `GET /camiones` no se reescribió.** `LATERAL` midió lo mismo que la subconsulta
   correlacionada una vez creado el índice (mediana 2.48 vs 2.51 ms, 7 repeticiones) y `DISTINCT ON` fue
   peor (32 ms, *seq scan*). El enunciado pide reescribir solo si mejora.

---

## 1. Descripción del SUT

### 1.1 Origen: materia previa

El SCA es el proyecto de **Practicum I**: un sistema para el área de mantenimiento de ADO Oaxaca que lleva el
control de los autobuses dentro del patio (Desfogue → Diesel → Ad-Blue → Taller → Lavado interior →
Lavado exterior → Salida). Sustituye a un Google Sheet operado a mano: el backend lee y escribe ese Sheet
cada 2 minutos y expone una API REST para el panel web (Vue, en Vercel) y la app de los operadores (NFC/QR).
En producción corre en Render con PostgreSQL en Supabase.

### 1.2 Arquitectura

```mermaid
flowchart LR
    subgraph Clientes
        WEB["Panel web<br/>(Vue · Vercel)"]
        APP["App operador<br/>NFC / QR"]
        CEL["Celular sin app<br/>GET /checkin"]
    end
    subgraph API["Backend FastAPI · api.py (Render)"]
        AUTH["JWT HS256 + bcrypt<br/>get_current_user · require_role"]
        EP["37 endpoints @app<br/>corridas · registros · movimientos<br/>camiones · áreas · usuarios · tiempos"]
        CHAT["chat.py + chat_tools.py<br/>/chat (LLM Gemini)"]
        CHK["checkin.py<br/>/checkin"]
        RUT["routing.py<br/>calcular_ruta · siguiente_area"]
        ANA["analiticas.py"]
    end
    subgraph SYNC["Sincronización (hilo en background)"]
        SE["sync_engine.py"]
        MAP["mapping.py"]
        SC["sheets_client.py"]
        DBC["db_client.py"]
    end
    PG[("PostgreSQL<br/>(Supabase)")]
    GS[["Google Sheets<br/>PLANEACION · CENTRAL · TIEMPOS"]]
    LLM[["API Gemini"]]

    WEB & APP -->|REST + Bearer| AUTH --> EP
    CEL -->|token compartido| CHK
    EP --> RUT
    CHK --> RUT
    EP --> ANA
    EP & CHK & CHAT & ANA -->|SQLAlchemy text()| PG
    CHAT --> LLM
    SE --> MAP & SC & DBC
    SC <--> GS
    DBC --> PG
```

### 1.3 Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.10+ (3,464 líneas en 14 módulos de producción; `api.py` = 1,228) |
| API | FastAPI + Uvicorn, Pydantic v2 |
| Datos | SQLAlchemy 2 con SQL crudo (`text()`), psycopg2, PostgreSQL 17 (Supabase en producción) |
| Seguridad | JWT HS256 (PyJWT, 12 h), bcrypt, `HTTPBearer` |
| Integración | gspread + google-auth (Google Sheets), `schedule` (cada 120 s), API de Gemini (chat) |
| Analítica | pandas |
| Despliegue | Render (deploy hook desde GitHub Actions), frontend en Vercel |

### 1.4 Endpoints evaluados

De las 39 rutas (37 en `api.py` + `/chat` + `/checkin`) más el `/health` agregado, se evaluaron las siguientes:

| Método y ruta | ¿Pide auth? | Funcional (PyTest) | Caja negra (Postman) | Carga (k6) | Seguridad |
|---|:---:|---|:---:|:---:|---|
| `GET /health` (nuevo) | No (por diseño) | HC-01…03 | ✔ | healthcheck | — |
| `POST /login` | No (por diseño) | TC-01 | ✔ válido / inválido | `setup()` | — |
| `GET /me` | Sí | TC-01 | ✔ | | |
| `GET /camiones` | Sí | GC-01…09, TC-04 | ✔ sin token / inválido / válido | **40 %** | SEC-06 |
| `POST /camiones/{serie}/avanzar` | Sí | TC-05, SEC-07 | ✔ | **10 %** | SEC-07 |
| `PUT /camiones/{id}` | **No** | | | | **SEC-05 ✘** |
| `GET /corridas` | **No** | | | **25 %** | |
| `POST /corridas` | **No** | TC-02 | ✔ válido / 422 / 400 / 409 | | |
| `GET /corridas/{serie}` | **No** | TC-02 | ✔ | | |
| `GET /registros` | **No** | | | **25 %** | |
| `POST /movimientos` | Sí | TC-03 | ✔ | | |
| `PUT /tiempos/{serie}` | **No** | UT-01…08 | | | |
| `POST /areas` | Sí (admin) | SEC-08 | | | SEC-08 |
| `GET /usuarios`, `PUT /usuarios/{id}`, `DELETE /usuarios/{id}` | **No** | | ✔ (`GET`) | | **SEC-01…03 ✘** |
| `POST /turno/archivar` | **No** | | | | **SEC-04 ✘** |
| `GET /checkin` | token compartido | `sut/tests/test_checkin.py` (24) | | | |
| `POST /chat` | Sí | `sut/tests/test_chat.py` (11) | | | |

---

## 2. Resultados de inspección estática

Detalle en [`metrics-static/`](metrics-static/). Reproducir con `metrics-static/run_static.sh`.

| Métrica | Resultado medido | Archivo |
|---|---|---|
| Complejidad ciclomática (Radon) | **156 bloques, CC promedio 3.49 (A)**; 127 en A, 19 en B, 10 en C, 0 en D–F | [`radon_cc.txt`](metrics-static/radon_cc.txt) |
| Funciones más densas | `chat_tools.get_estado_area` **15**, `api.get_camiones` **13**, `api.update_tiempos` **12** | [`mccabe.md`](metrics-static/mccabe.md) |
| Índice de mantenibilidad | `api.py` **9.32 (B)**, el peor por mucho (siguiente: `sync_engine.py` 34.86); el resto en A | [`radon_mi.txt`](metrics-static/radon_mi.txt) |
| Tamaño | 3,464 LOC / 2,622 SLOC; `api.py` 1,228 LOC con 4 % de comentarios | [`radon_raw.txt`](metrics-static/radon_raw.txt) |
| flake8 (120 col.) | **164 avisos**: 73 E302, 34 E221, **28 F401** (imports sin usar), 6 E305… (PEP 8 estricto: 541) | [`flake8_report.txt`](metrics-static/flake8_report.txt) |
| bandit | **22 hallazgos**: 19 B608, 1 B105 (`api.py:1118`), 1 B104, 1 B310. **19/19 B608 revisados a mano: falsos positivos** | [`bandit_report.txt`](metrics-static/bandit_report.txt), [`deuda_tecnica.md`](metrics-static/deuda_tecnica.md#31-bandit-22-hallazgos-revisados-uno-por-uno) |
| Duplicación (pylint) | 0 bloques entre módulos, pero **duplicación semántica dentro de `api.py`** (último movimiento ×3, desactivar registro ×4, insertar movimiento ×3) | [`pylint_duplicates.txt`](metrics-static/pylint_duplicates.txt) |

### 2.1 Clases y funciones densas: V(G) de McCabe

Para las 3 funciones más densas se trazó el grafo de flujo (Mermaid, nodos predicado marcados), con tablas de
nodos y aristas, ambas fórmulas y una base de caminos independientes verificada por rango:

| Función | N | E | Predicados | V(G) = E − N + 2P | V(G) = P + 1 | Radon |
|---|---:|---:|---:|---:|---:|---:|
| `chat_tools.get_estado_area` | 37 | 50 | 14 | 15 | 15 | 15 |
| `api.get_camiones` | 26 | 37 | 12 | 13 | 13 | 13 |
| `api.update_tiempos` | 29 | 39 | 11 | 12 | 12 | 12 |

Las tres coinciden con Radon porque el grafo modela comprensiones, ternarios y `or`/`and` como predicados,
igual que Radon. Con un grafo "clásico" (solo `if`/`for`) `get_camiones` daría **2**: 7 de sus 13 decisiones
están escondidas en expresiones `x or ""`. Varios caminos de la base algebraica **no son factibles** (dos
predicados sobre el mismo `existing`); [`mccabe.md` §5](metrics-static/mccabe.md#5-factibilidad-de-los-caminos-base)
los lista con su sustituto ejecutable.

### 2.2 Acoplamiento y cohesión (CBO / LCOM)

Generado con [`cbo_lcom.py`](metrics-static/cbo_lcom.py) (AST). LCOM se reporta en dos variantes, **LCOM4**
(Hitz-Montazeri) y **Henderson-Sellers**:

| Elemento | Resultado |
|---|---|
| `api.py` | fan-out **8** (el mayor), **15 paquetes externos**, 43 llamadas a otros módulos internos |
| `sync_engine.py` | CBO **8** (fan-in 3, fan-out 5) |
| `config.py` / `tiempo.py` | fan-in 6 y 5, fan-out 0: módulos estables |
| Clases con métodos | `SheetsClient` LCOM4 = 1, LCOM-HS = 0.94; `Contexto` LCOM4 = 1, LCOM-HS = 0.62; `ProveedorError` LCOM4 = 1 |
| 18 modelos Pydantic | CBO 1–3; LCOM no aplica (sin métodos) |

**`api.py` es un God Module:** 37 endpoints, 16 DTOs, 49 funciones, MI 9.32 y seis responsabilidades
mezcladas (seguridad, arranque e hilo de sync, DTOs, traducción de nombres, SQL en línea y reglas de
negocio). [`cbo_lcom.md` §3](metrics-static/cbo_lcom.md#3-apipy-es-un-god-module) propone dividirlo en
9 `APIRouter` más `core/` y `repos/`, siguiendo el patrón que el propio proyecto ya usa en `chat.crear_router`.

### 2.3 Deuda técnica

[`deuda_tecnica.md`](metrics-static/deuda_tecnica.md) tiene la tabla priorizada completa. Lo principal:

| Prioridad | Deuda | Severidad | Esfuerzo |
|---:|---|---|---:|
| 1 | **21 de 37 endpoints sin autenticación** (10 de escritura); `PUT /usuarios/{id}` permite tomar cualquier cuenta | Crítica | 3 h |
| 2 | Subconsulta correlacionada sin índice en `GET /camiones` | Alta | 1 h |
| 3 | `update_tiempos`: `float − Decimal` → **HTTP 500** en el flujo normal | Alta | 0.5 h |
| 4 | `if en and ex`: una entrada a medianoche (0.0) no calcula la duración | Alta | 0.5 h |
| 5 | `JWT_SECRET` con *fallback* aleatorio silencioso (rompe con varios workers o al reiniciar) | Alta | 0.5 h |
| 7 | God Module `api.py` | Media | 16 h |
| | **Total ≈ 30 h** → *technical debt ratio* ≈ **19 %** (SQALE C) | | |

SonarCloud: [`sonar-project.properties`](sonar-project.properties) y el workflow están listos; los pasos
están en [`sonarcloud.md`](metrics-static/sonarcloud.md). Conectarlo requiere la cuenta del alumno (`TODO`).

---

## 3. Resultados de pruebas funcionales

Detalle y justificación de cada fallo en [`tests-functional/resultados.md`](tests-functional/resultados.md).

| Suite | Ejecutadas | Aprobadas | Fallidas | Éxito |
|---|---:|---:|---:|---:|
| Unitarias de `routing.py` (32 casos → 37 ejecuciones) | 37 | 37 | 0 | 100 % |
| Caminos independientes y fronteras (`update_tiempos`, `get_camiones`) | 17 | 15 | 2 | 88.24 % |
| Health-check | 3 | 3 | 0 | 100 % |
| Integración TS-01 (TC-01…05) | 5 | 5 | 0 | 100 % |
| Seguridad (SEC-01…08) | 8 | 3 | 5 | 37.50 % |
| Pruebas del equipo (`test_checkin`, `test_chat`) | 35 | 35 | 0 | 100 % |
| **Total PyTest (unitarias + integración)** | **105** | **98** | **7** | **93.33 %** |
| Postman/newman: aserciones (18 peticiones) | 65 | 63 | 2 | 96.92 % |

| Cobertura (coverage.py `--cov-branch`) | Sentencias | Ramas |
|---|---:|---:|
| Todo el backend | **47.89 %** (738/1,541) | **29.89 %** (113/378) |
| Alcance de la API (sin la capa de sync con Sheets) | **63.18 %** (738/1,168) | **41.54 %** (113/272) |
| `api.py` | 70.16 % | 43.57 % |
| `routing.py`, `update_tiempos`, `get_camiones`, `health` | **100 %** | **100 %** |

**Los 7 fallos son defectos reales del SUT**: 2 funcionales (UT-06: `HTTP 500` por
`TypeError: float − Decimal`; UT-07: frontera 0.0 = medianoche) y 5 de control de acceso (SEC-01…05:
cambiar la contraseña de otro usuario, desactivarlo, listarlos, cerrar un turno y mover camiones **sin
token**). Los 2 fallos de newman son el mismo defecto que SEC-03, visto desde fuera.

---

## 4. Resultados de rendimiento y observabilidad

Detalle, fórmulas y tablas completas en [`tests-performance/analisis_rendimiento.md`](tests-performance/analisis_rendimiento.md).
Stack 100 % por archivo ([`docker-compose.yml`](tests-performance/docker-compose.yml)): Postgres 17 +
API desde `./sut` + InfluxDB 1.8 + Grafana 11.6 (datasource y dashboard aprovisionados) + k6
(`--out influxdb=http://influxdb:8086/k6`). Datos sembrados ([`seed.sql`](tests-performance/seed.sql)):
**500 unidades activas, 64,286 movimientos, 21,562 registros y corridas**. Mezcla: 40 % `GET /camiones`,
25 % `GET /corridas`, 25 % `GET /registros`, 10 % `POST /camiones/{serie}/avanzar`; think time 1 s.

### 4.1 Línea base (carga, 30 VUs) vs. estrés (50 → 800 VUs)

| | Carga antes | Carga después | Estrés antes | Estrés después |
|---|---:|---:|---:|---:|
| Peticiones | 6,284 | 6,401 | 11,201 | 12,254 |
| R = exitosas / tiempo (req/s) | 23.20 | 23.63 | 32.70 | 36.47 |
| P95 (L95) | 157.4 ms | **125.2 ms** | 30.2 s | 26.9 s |
| Tasa de error | 0 % | 0 % | 0.616 % | 0.310 % |
| D = bytes por petición | 142,256 B | 144,169 B | 142,744 B | 142,669 B |
| Umbrales (`p(95)<500`, `rate<0.01`) | ✔ | ✔ | ✘ P95 | ✘ P95 |

* **Ley de Little** (N = X·(R̄+Z)): con 30 VUs y Z = 1 s predice 27.78 req/s antes y 28.34 después; en la
  meseta se midieron 27.75 y 28.34 req/s. Tasa de llegada nominal N/T = 30 req/s.
* **Punto de quiebre: entre 30 y 50 VUs.** Con 30 VUs el P95 cumple (157 / 125 ms); con 50 VUs ya no
  (778 / 572 ms). El throughput **se aplana en ≈ 35 req/s (antes) y ≈ 38 req/s (después)** y a partir de
  ahí solo crece la cola (P95 de 39 s y 36 s con 800 VUs). Por errores no hubo quiebre: el sistema se degrada
  pero no se cae (máximo 0.62 % de *timeouts* de 60 s).

### 4.2 Capturas de Grafana (automáticas, Chrome headless)

**Carga, antes de la optimización** (15:07:51–15:12:23)
![Grafana — carga antes](tests-performance/screenshots/grafana_before_load.png)

**Carga, después de la optimización** (15:18:21–15:22:53)
![Grafana — carga después](tests-performance/screenshots/grafana_after_load.png)

**Estrés, antes** (15:12:36–15:18:18)
![Grafana — estrés antes](tests-performance/screenshots/grafana_before_stress.png)

**Estrés, después** (15:23:06–15:28:43)
![Grafana — estrés después](tests-performance/screenshots/grafana_after_stress.png)

---

## 5. Diagnóstico de cuello de botella y refactorización

**Causa raíz (confirmada con `EXPLAIN ANALYZE`, [`explain_before.txt`](tests-performance/explain_before.txt)).**
`GET /camiones` (`api.get_camiones`) obtiene el área actual de cada camión con una subconsulta correlacionada
`… WHERE m.serial_number = r.serial_number ORDER BY m.id DESC LIMIT 1`. Sin índice por `serial_number`,
Postgres recorre `movements_pkey` **hacia atrás** y descarta en promedio **390 filas por camión**, 500 veces
por petición. El costo crece durante el día con cada movimiento nuevo. La hipótesis de los 3 índices se
confirmó **solo en parte**: `records(date, …)` y `trips(…, date)` ya están cubiertos por sus restricciones
`UNIQUE`, que el plan usa. En cambio, EXPLAIN reveló un segundo caso: `movements(date)` en `GET /movimientos`
y `/turno/archivar` (`Seq Scan` que descarta 63,186 filas).

**Cambio aplicado:** [`sut/migration_008_indices_rendimiento.sql`](sut/migration_008_indices_rendimiento.sql)
con `CREATE INDEX ON movements (serial_number, id DESC)` y `CREATE INDEX ON movements (date)`.

| Commit en este repo | Cambio sobre el SUT | Parche aplicable a ADO-Project |
|---|---|---|
| `47a3eb1` | Copia base de la rama `Excel` @ `8bd3af6` | — |
| `6089251` | `GET /health` (200 `{"status":"ok","db":"ok"}` / 503) | [`0001-SUT-GET-health-con-SELECT-1-200-ok-503-sin-BD.patch`](sut/patches/0001-SUT-GET-health-con-SELECT-1-200-ok-503-sin-BD.patch) |
| `98922e2` | `migration_008_indices_rendimiento.sql` | [`0002-SUT-migration_008-ndices-de-rendimiento-en-movements.patch`](sut/patches/0002-SUT-migration_008-ndices-de-rendimiento-en-movements.patch) |

**Reescritura con `LATERAL` / `DISTINCT ON`: evaluada y descartada.** Ya con el índice, la subconsulta
original midió una mediana de 2.51 ms, `LATERAL` 2.48 ms (mismo plan, diferencia dentro del ruido) y
`DISTINCT ON` 32.4 ms (*seq scan*). Se conservó el SQL original; la optimización es solo de esquema y
beneficia también a las otras dos copias de la consulta (`_area_actual_camion`, `avanzar_camion`).

**Comparación antes / después** (% de mejora = (inicial − optimizado) / inicial × 100):

| Métrica | Antes | Después | Mejora |
|---|---:|---:|---:|
| Consulta de `GET /camiones` (`EXPLAIN ANALYZE`) | 22.488 ms | 3.721 ms | **83.5 %** |
| Consulta de `GET /movimientos` (`EXPLAIN ANALYZE`) | 4.539 ms | 0.651 ms | **85.7 %** |
| `GET /camiones`: promedio bajo carga | 111.5 ms | 59.5 ms | **46.6 %** |
| `GET /camiones`: P95 bajo carga | 185.0 ms | 132.0 ms | **28.6 %** |
| P95 global, carga (30 VUs) | 157.4 ms | 125.2 ms | **20.5 %** |
| P95 en el escalón de 50 VUs | 778.0 ms | 571.9 ms | **26.5 %** |
| P95 global, estrés | 30,238 ms | 26,921 ms | **11.0 %** |
| Tasa de error, estrés | 0.616 % | 0.310 % | **49.7 %** |
| Throughput máximo sostenido | 35.4 req/s | 38.5 req/s | **+8.8 %** |

Los endpoints que no usan la subconsulta (`/corridas`, `/registros`) no cambiaron, lo que aísla el efecto del
índice. **Nuevo cuello de botella:** con 100 VUs la API usa **130 % de CPU** y Postgres 49 %
([`docker_stats_100vus.txt`](tests-performance/results/docker_stats_100vus.txt)). El límite ahora es el
único proceso uvicorn serializando ≈ 140 KB de JSON por respuesta (sin paginación ni gzip). Siguientes
pasos: paginar y comprimir, y usar varios workers, **después** de arreglar el *fallback* de `JWT_SECRET`
(con varios procesos rompería los tokens).

---

## 6. Cómo reproducir

Requisitos: Docker (con Compose v2), Python 3.10, Node 18+ (para `npx newman`), Chrome o Chromium
(capturas).

```bash
git clone https://github.com/Rene3FG/portafolio-sqa-ado && cd portafolio-sqa-ado
python3 -m venv .venv && .venv/bin/pip install -r sut/requirements.txt \
    radon flake8 bandit pylint pytest pytest-cov httpx

# Dimensión 1: inspección estática (sobre la copia base del SUT)
metrics-static/run_static.sh                 # radon_*.txt, flake8_report.txt, bandit_report.txt, pylint_duplicates.txt, cbo_lcom_output.txt
.venv/bin/python metrics-static/mccabe_grafos.py > metrics-static/mccabe_grafos_output.md

# Dimensión 2: pruebas funcionales (levanta Postgres 17 en Docker, puerto 5434)
tests-functional/run_tests.sh                # PyTest + cobertura → tests-functional/results/
tests-functional/run_newman.sh               # levanta la API (puerto 8000) si hace falta, smoke test + newman
tests-functional/smoke_test.sh http://localhost:8000

# Dimensión 3: rendimiento (≈ 25 min; Postgres 5435, API 8000, InfluxDB 8086, Grafana 3000)
tests-performance/run_perf.sh                # antes/después, EXPLAIN, resumen y capturas
#   Grafana: http://localhost:3000/d/k6-sca  (lectura anónima; admin/admin para editar)
docker compose -f tests-performance/docker-compose.yml down -v   # apagar el stack
```

Las contraseñas que aparecen (`demo2026`, `sqa`, `admin/admin` de Grafana) son **solo de la base local de
prueba**. El repositorio no contiene `.env`, credenciales de Google ni la URL de Supabase.

---

## 8. Matriz de Calidad del Producto (ISO/IEC 25010)

Escala: 5 = excelente · 4 = bueno · 3 = aceptable con reservas · 2 = deficiente · 1 = inaceptable.
Para Mantenibilidad se usa la equivalencia SQALE (A = 5 … E = 1) del *technical debt ratio*.

| Característica | Evidencia / Métrica | Resultado cuantitativo | Calificación (1–5) | Diagnóstico técnico |
|---|---|---|:---:|---|
| **Adecuación Funcional** | PyTest (unitarias + integración), newman (caja negra), escenario TS-01 | 98/105 pruebas (**93.33 %**); `routing.py` 37/37 (100 % de sentencias y ramas); TS-01 5/5; newman 63/65 aserciones (96.92 %); **2 defectos funcionales** | **4** | El flujo principal del patio (corrida → entrada → avance por la ruta → salida) es correcto y la lógica de rutas no tiene fallos. Resta un punto el **HTTP 500 de `PUT /tiempos`** en el flujo normal (UT-06, `float − Decimal`) y la frontera de medianoche (UT-07). |
| **Eficiencia de Desempeño** | k6 carga/estrés, `EXPLAIN ANALYZE`, Ley de Little, `docker stats` | Carga 30 VUs: P95 **125 ms** (cumple < 500 ms); quiebre **entre 30 y 50 VUs**; techo **≈ 38 req/s**; D ≈ **140 KB/petición**; consulta de `/camiones` −83.5 % con índice | **3** | Suficiente para la operación real (6 áreas con un operador cada una más el panel, muy por debajo de 30 usuarios simultáneos), pero con poco margen: un solo proceso Python saturado al 130 % de CPU y respuestas sin paginar. La consulta sin índice degradaba con el volumen del día (corregido). |
| **Fiabilidad** | Tasa de error bajo carga y estrés, health-check, revisión del arranque | 0 % de errores con 30 VUs; **0.31 %** con 800 VUs (solo *timeouts*, sin caídas); `/health` 200/503 agregado y probado (HC-01…03); capa de sincronización con Sheets **0 % cubierta** | **3** | El sistema degrada sin caerse y se recupera solo. Riesgos: `JWT_SECRET` aleatorio si falta la variable (invalida sesiones al reiniciar o con varios workers), `archivar_turno` no marca `is_dirty` (el cierre no llega a Sheets) y la sincronización, el componente más crítico para los datos, no tiene pruebas automáticas. |
| **Mantenibilidad** | Radon CC/MI/raw, flake8, pylint, CBO/LCOM, deuda SQALE, cobertura | CC promedio **3.49**; MI de `api.py` **9.32** (el siguiente peor, 34.86); 164 avisos flake8 (28 imports sin usar); God Module de 1,228 líneas y 37 endpoints; cobertura **47.89 % / 29.89 %** (sentencias / ramas); deuda ≈ 30 h → ratio **19 % (SQALE C)** | **3** | Las funciones son pequeñas y las clases cohesivas (LCOM4 = 1), pero todo el acoplamiento se concentra en `api.py`, con SQL en línea copiado 3–4 veces y 4 mapas de nombres de área. La división en routers y una capa de repositorios es el refactor de mayor retorno. |
| **Seguridad** | bandit + revisión manual, pruebas SEC-01…08, newman | bandit 22 hallazgos → **0 vulnerabilidades reales** (19 B608 son falsos positivos); pero **21 de 37 endpoints sin autenticación**, 10 de escritura; **toma de cuenta** confirmada (SEC-01: contraseña cambiada sin token y login exitoso); 5/8 pruebas de seguridad fallan | **1** | Las bases son correctas (bcrypt, JWT, SQL parametrizado, reglas de área para operadores), pero cualquiera que alcance la API puede **cambiar la contraseña del administrador**, desactivar usuarios, cerrar turnos o mover camiones. Es un bloqueante de producción, aunque se corrige en ≈ 3 h con dependencias por router. |
| **Promedio** | | | **2.8 / 5** | |

---

## 9. Dictamen y conclusiones de SQA

### ¿Está listo para producción o es "good enough software"?

**Como está hoy, no está listo para producción**, aunque ya está desplegado. En lo **funcional** sí es
*good enough*: 93.33 % de las pruebas pasan, la lógica de rutas está al 100 %, el ciclo completo de una unidad
funciona por API y por caja negra, y con la carga real del patio (un operador por área más el panel) responde
con P95 de 125 ms. Lo que impide darlo por bueno es la **seguridad**: 21 endpoints sin autenticación y una toma
de cuenta del administrador demostrada (SEC-01), algo que el criterio de *good enough* no acepta en ningún
contexto de red compartida. También pesa el HTTP 500 al completar tiempos de servicio (UT-06).

**Dictamen: aprobado con condiciones.** Pasa a "listo para producción" con ≈ 4.5 h de trabajo:

1. autenticación y roles en los 21 endpoints abiertos (V1, 3 h), verificable con SEC-01…05;
2. corregir `float − Decimal` y la frontera 0.0 en `update_tiempos` (B1 y B2, 1 h), verificable con UT-06 y UT-07;
3. aplicar `migration_008` en Supabase con `CREATE INDEX CONCURRENTLY` (ya probada) y hacer obligatorio
   `JWT_SECRET` (V2, 0.5 h).

Lo demás (God Module, duplicación, paginación) es deuda de mantenibilidad: no bloquea la operación y se
puede pagar por iteraciones.

### ¿Qué deuda técnica y vicios de desarrollo se descubrieron?

* **Seguridad "por convención":** la autenticación se declara endpoint por endpoint con `Depends(...)` y al
  que se le olvidó quedó abierto. Incluso `PUT /camiones/{id}/reubicacion` dice "(admin)" en su descripción
  y no verifica nada. El vicio es no tener una política por defecto (*secure by default*).
* **God Module y "copiar y pegar" de SQL:** `api.py` concentra el 35 % del código con MI 9.32. La consulta
  de "último movimiento" está escrita 3 veces, y por eso el problema de rendimiento estaba triplicado. La
  optimización por índice las arregla a la vez precisamente porque no se tocó el SQL.
* **Tipos sin frontera clara entre BD y API:** `numeric` llega como `Decimal` y el JSON como `float`; nadie
  normaliza, y eso produce el 500 de UT-06. La veracidad (`if en and ex`) usada como "no nulo" produce el
  defecto de UT-07.
* **Esquema sin índices secundarios**, diseñado para el volumen de la primera semana.
* **Configuración que falla en silencio:** el *fallback* aleatorio de `JWT_SECRET`.
* **Pruebas escasas y solo sobre lo nuevo:** el equipo tenía 35 pruebas, todas del check-in y del chat; ni
  `routing`, ni `/tiempos`, ni el control de acceso tenían una sola.
* **Positivo:** CC promedio de 3.49, SQL siempre parametrizado (19 falsos positivos de bandit, 0 reales),
  bcrypt, regla de área resuelta en BD en cada petición y pruebas existentes bien aisladas de producción.

### ¿Qué aprendizaje de arquitectura y aseguramiento de calidad se obtuvo?

1. **Medir antes de optimizar.** La hipótesis de 3 índices era razonable, pero `EXPLAIN ANALYZE` mostró que
   2 sobraban (los cubrían restricciones `UNIQUE`) y que hacía falta otro que nadie había sospechado
   (`movements(date)`). Y la reescritura con `LATERAL`, que "debería" ser mejor, midió lo mismo.
2. **Optimizar un cuello de botella revela el siguiente.** El índice bajó la consulta 83.5 % pero el techo de
   throughput solo subió 8.8 %, porque el límite pasó a ser la CPU del proceso Python y el tamaño de las
   respuestas. La Ley de Little permitió predecir el punto de saturación (≈ 38–40 VUs) antes de verlo en
   el estrés.
3. **La complejidad ciclomática no se ve a simple vista.** `get_camiones` parece trivial (V(G) clásico = 2)
   y tiene V(G) = 13 por los `or` de valores por defecto. Las herramientas y el análisis manual se
   complementan: bandit dio 22 alarmas falsas y no vio la vulnerabilidad real; pylint no vio la duplicación.
4. **Una prueba que afirma el requisito vale más que una que documenta el comportamiento.** Las pruebas de
   seguridad y de fronteras se escribieron contra lo que *debe* pasar, y por eso encontraron defectos que
   ninguna prueba "verde" había detectado.
5. **Arquitectura:** separar routers con dependencias por router (`APIRouter(dependencies=[...])`) es a la
   vez el arreglo de seguridad y el de mantenibilidad. Un solo refactor ataca las dos características peor
   calificadas de la matriz ISO 25010.

---

## Autoevaluación contra la rúbrica (4 criterios × 3.5 puntos)

| Criterio | Evidencia entregada | Estado |
|---|---|:---:|
| **Inspección estática y métricas** | `run_static.sh` genera los 6 reportes pedidos; radon (156 bloques, 3.49, MI 9.32), flake8 (164), bandit (22, con los 19 B608 revisados uno por uno); `mccabe.md` con 3 grafos Mermaid, tablas de nodos y aristas, ambas fórmulas, comparación con Radon y base de caminos verificada por rango; `cbo_lcom.py` + `cbo_lcom.md` (CBO por módulo y clase, LCOM4 y Henderson-Sellers, God Module y propuesta de routers); `deuda_tecnica.md` priorizada con severidad y esfuerzo; `sonar-project.properties` y workflow | Completo (la conexión a SonarCloud queda como `TODO` manual: requiere la cuenta del alumno) |
| **Arnés de pruebas funcionales** | `/health` en el SUT; `test_routing.py` con los 32 IDs (ED/CR/SA/EN) y `parametrize`; caminos independientes y fronteras de `update_tiempos` y `get_camiones` derivados de `mccabe.md`; cobertura de sentencias y ramas (txt, xml, html) y `junit.xml`; `smoke_test.sh`; colección Postman con aserciones de estado, tiempo y esquema en las 18 peticiones y variables encadenadas; `run_newman.sh` (cli + junit + htmlextra); `resultados.md` con la justificación de cada fallo | Completo |
| **Rendimiento y observabilidad** | `docker-compose.yml` (Postgres, API desde `./sut`, InfluxDB 1.8, Grafana aprovisionado por archivo, k6 → InfluxDB); `seed.sql` documentado; `load_test.js` y `stress_test.js` con los umbrales pedidos; `migration_008` justificada por EXPLAIN; `explain_before/after.txt`; `run_perf.sh` con los 4 JSON; 4 capturas automáticas de Grafana; `analisis_rendimiento.md` con R, N/T, Little, D, P95, tasa de error y % de mejora, tabla antes/después y punto de quiebre | Completo |
| **Dictamen final ISO 25010** | Matriz de 5 características con evidencia, cifra medida, calificación y diagnóstico; dictamen que responde las tres preguntas con datos | Completo |

Sin criterios en "Parcial". Lo único que depende del alumno es la conexión con SonarCloud.

## Pendientes (`TODO`)

| Pendiente | Motivo | Quién |
|---|---|---|
| Conectar SonarCloud (crear proyecto y secreto `SONAR_TOKEN`) | Requiere iniciar sesión con la cuenta de GitHub del alumno; la configuración ya está en el repo ([`sonarcloud.md`](metrics-static/sonarcloud.md)) | Alumno (manual) |
| Pruebas de la capa de sincronización (`sync_engine`, `mapping`, `sheets_client`: 0 % de cobertura) | Requieren *mocks* de `gspread` o un Sheet de prueba; fuera del alcance de esta entrega | Equipo |
| Aplicar los parches de `sut/patches/` al repositorio ADO-Project | El repositorio no es del alumno: se entregan como parches para que el dueño decida | Dueño de ADO-Project |
| Corregir los defectos encontrados (V1, B1, B2, V2) | Esta entrega es una auditoría: los defectos se documentan y se prueban, no se corrigen en el SUT | Equipo |
| Contrastar los 32 casos y TS-01 con los PDF originales del equipo | Los PDF no estaban disponibles; los casos se rediseñaron con la misma nomenclatura | Alumno, si los tiene |
