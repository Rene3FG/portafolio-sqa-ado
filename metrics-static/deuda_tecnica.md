# Deuda técnica: code smells, duplicación y vulnerabilidades

> Herramientas: flake8 7 ([`flake8_report.txt`](flake8_report.txt)), bandit 1.9.4
> ([`bandit_report.txt`](bandit_report.txt)), pylint `duplicate-code`
> ([`pylint_duplicates.txt`](pylint_duplicates.txt)) y radon ([`radon_mi.txt`](radon_mi.txt)), más
> revisión manual de cada hallazgo. Las vulnerabilidades de autenticación se **confirmaron ejecutando** las
> pruebas `SEC-*` de [`../tests-functional/test_seguridad.py`](../tests-functional/test_seguridad.py)
> contra la BD local.

## 1. Estilo y code smells (flake8)

| Configuración | Avisos |
|---|---:|
| `--max-line-length=120` (la que usa el equipo; reporte principal) | **164** |
| PEP 8 estricto, 79 columnas ([`flake8_report_pep8_79.txt`](flake8_report_pep8_79.txt)) | 541 (378 son E501) |

Desglose de los 164:

| Código | Cantidad | Significado | Lectura |
|---|---:|---|---|
| E302 | 73 | faltan 2 líneas en blanco entre definiciones | cosmético, se arregla con un formateador |
| E221 | 34 | espacios múltiples antes de `=` (alineación manual de columnas) | cosmético, es un estilo deliberado |
| **F401** | **28** | **import sin usar** | **smell real**: `datetime.date`, `Optional`… importados "por si acaso", sobre todo dentro de funciones de `sync_engine.py` |
| E305 | 6 | faltan líneas tras una función | cosmético |
| E231 | 5 | falta espacio tras `,` | cosmético |
| E702 | 4 | varias sentencias en una línea con `;` (`update_usuario`) | smell: oculta ramas de una función de CC 11 |
| E272, W291, E128, E303 | 4, 4, 2, 2 | espacios y sangría | cosmético |
| E402 | 1 | `import chat` a la mitad de `api.py` | smell: dependencia circular evitada a mano |
| E501 | 1 | línea de 121 caracteres | cosmético |

**Code smells detectados en la revisión manual:**

| # | Smell | Dónde | Evidencia |
|---|---|---|---|
| S1 | **God Module** | `api.py` | 1,228 líneas, 37 endpoints, MI 9.32 (ver [`cbo_lcom.md`](cbo_lcom.md#3-apipy-es-un-god-module)) |
| S2 | **SQL duplicado**: "último movimiento del camión" | `api.py:438`, `api.py:685`, `api.py:811` (+ variante `DISTINCT ON` en `chat_tools.py:142`) | la misma subconsulta `ORDER BY m.id DESC LIMIT 1` escrita 3 veces; es además el cuello de botella de la Dimensión 3 |
| S3 | **Lógica duplicada**: sacar un camión del patio (`UPDATE records SET is_active=false …`) | `update_camion`, `delete_camion`, `avanzar_camion`, `archivar_turno` | 4 copias con columnas de auditoría ligeramente distintas (`archivar_turno` no marca `is_dirty`, así que el cierre de turno **no se sincroniza** a Sheets) |
| S4 | **Cuatro diccionarios de nombres de área** | `api.AREA_DB_TO_DISPLAY`, `db_client.AREA_NOMBRE_DB`, `routing.NEED_FIELD_TO_AREA`, `chat_tools._NEEDS_COL` | el propio código lo advierte en un comentario de `get_movimientos` ("es otro mapeo … no compatible") |
| S5 | **Código muerto / stub** | `POST /historial` devuelve un `id` inventado con `timestamp()*1000` y no guarda nada; rama `else` de `registro_id` en `create_movimiento` (un `INSERT … RETURNING` siempre devuelve fila) | |
| S6 | **Valor centinela mágico** | `update_usuario`: `body.password != "***"` (bandit B105) | la contraseña literal `***` no se puede asignar nunca y no está documentada |
| S7 | **Nombres inconsistentes** | clase `CorrridaUpdate` (triple r), campos en español en la API e inglés en la BD, con 4 mapas de traducción | |
| S8 | **Imports diferidos** dentro de funciones | `sync_engine._pull_row_taller` y otras importan `mapping`, `db_client` y `datetime` en el cuerpo | oculta dependencias al análisis estático y suma 3 de los F401 |
| S9 | **Comentarios escasos** | 4 % de líneas comentadas en `api.py` (`radon_raw.txt`) | |
| S10 | **Convención de zona horaria frágil** | `tiempo.py`: hora local guardada en columnas `TIMESTAMPTZ` etiquetada como UTC | documentada, pero cualquier `now()` de Postgres o `datetime.now()` sin envolver rompe los cálculos (ya ocurrió: bug de "desfase de 6 h") |

## 2. Duplicación

* `pylint --enable=duplicate-code --min-similarity-lines=4` → **0 bloques duplicados** entre módulos
  (calificación 10.00/10).
* Ese resultado **no significa que no haya duplicación**. Pylint solo detecta bloques de ≥ 4 líneas
  idénticas en archivos distintos, y las copias de este proyecto están **dentro del mismo archivo** y
  con pequeñas variaciones (S2, S3). La duplicación semántica se encontró a mano:

| Fragmento | Copias | Archivos |
|---|---:|---|
| "Último movimiento de una serie" (`ORDER BY m.id DESC LIMIT 1`) | 3 (+1 variante) | `api.py`, `chat_tools.py` |
| "Desactivar registro" (`UPDATE records SET is_active=false`) | 4 | `api.py` |
| `INSERT INTO movements (record_id, area_id, serial_number, date, entry_time …)` | 3 | `api.py` (create_movimiento, update_camion, avanzar_camion) |
| Patrón "dict de updates no nulos + `set_clauses` + `UPDATE … is_dirty=true, last_modified_by='app'`" | 5 | `update_corrida`, `update_registro`, `update_movimiento`, `update_tiempos`, `update_usuario` |

## 3. Vulnerabilidades

### 3.1 Bandit: 22 hallazgos, revisados uno por uno

| Regla | Cantidad | Severidad / confianza |
|---|---:|---|
| B608 `hardcoded_sql_expressions` | 19 | Media / Baja |
| B105 `hardcoded_password_string` | 1 | Baja / Media |
| B104 `hardcoded_bind_all_interfaces` | 1 | Media / Media |
| B310 `urllib_urlopen` | 1 | Media / Alta |
| **Total** | **22** | |

**Revisión manual de los 19 B608.** En las 19 ocurrencias lo que se interpola con f-string o `+` son
**nombres de columna o fragmentos de SQL que salen de constantes del código**, nunca valores del usuario.
Los valores siempre viajan como parámetros enlazados (`:nombre`) de `sqlalchemy.text()`, que el driver
`psycopg2` escapa.

| # | Ubicación | Qué se interpola | Origen de lo interpolado | ¿Inyectable? |
|---:|---|---|---|:---:|
| 1 | `api.py:291` `get_corridas` | `CORRIDA_COLUMNS` | constante del módulo | No |
| 2 | `api.py:302` `get_corrida` | `CORRIDA_COLUMNS` | constante | No |
| 3 | `api.py:337` `update_corrida` | `set_clauses` | `CORRIDA_FIELD_DB[k]`; `k` sale de `CorrridaUpdate.model_dump()`, que solo tiene los campos declarados (Pydantic descarta claves extra) | No |
| 4 | `api.py:408` `get_registros` | `REGISTRO_COLUMNS` | constante | No |
| 5 | `api.py:417` `get_registro` | `REGISTRO_COLUMNS` | constante | No |
| 6 | `api.py:463` `update_registro` | `set_clauses` | `REGISTRO_FIELD_DB[k]`, `k` ∈ campos de `RegistroUpdate` | No |
| 7 | `api.py:592` `update_movimiento` | `set_clauses` | `MOVIMIENTO_FIELD_DB[k]`, `k` ∈ campos de `MovimientoUpdate` | No |
| 8 | `api.py:987` `update_tiempos` (UPDATE) | `set_clauses` | `TIEMPOS_FIELD_DB[k]` + literal `duration_days` | No |
| 9 | `api.py:995` `update_tiempos` (INSERT) | `campos`, `vals_sql` | mismas claves que el #8 | No |
| 10 | `api.py:1127` `update_usuario` | `sets` | lista de literales (`"role_id = :role_id"`, …) | No |
| 11 | `analiticas.py:99` | `_TIPOS_TALLER` | constante | No |
| 12 | `analiticas.py:131` | `_NEEDS` | constante | No |
| 13 | `chat_tools.py:119` `get_corridas` | `_NEEDS_COL[area_bd]` | `area_bd` pasa por `resolver_area`, que lo rechaza si no es clave de `_NEEDS_COL`; aunque el texto venga de un LLM, solo puede producir 7 nombres de columna fijos | No |
| 14 | `checkin.py:63` | `_SET_NEEDS` | construido de `NEED_FIELD_TO_AREA` (constante) | No |
| 15 | `checkin.py:148` | `_SET_NEEDS` | constante | No |
| 16 | `db_client.py:219` `mark_synced` | `tabla` | las 4 llamadas pasan literales: `"movements"`, `"records"`, `"times"`, `"trips"` (`sync_engine.py:372, 420, 448, 495`) | No (pero **frágil**: la función acepta cualquier cadena) |
| 17 | `sync_engine.py:243` | `update` (columnas de `workshop_details`) | `config["columnas_detalle"]` de `mapping.py` (constante) | No |
| 18 | `sync_engine.py:248` | `campos`, `valores` | ídem | No |
| 19 | `sync_engine.py:306` `_pull_kpis` | `campos`, `valores` | `config["celdas"]` de `mapping.py` (constante) | No |

**Veredicto: 19/19 falsos positivos de inyección SQL.** Aun así se recomienda (a) poner una lista blanca
explícita en `mark_synced` (`assert tabla in {...}`) y (b) reemplazar el patrón `set_clauses` por
`sqlalchemy.update(tabla).values(**updates)` del *Core*, para que el código no dependa de que nadie agregue
un campo nuevo al DTO sin agregarlo al mapa.

**Los otros 3:**

* **B105 (`api.py:1118`)**: `"***"` no es una contraseña sino el centinela que manda el frontend
  cuando el campo no se editó. Falso positivo de seguridad, pero es el smell S6.
* **B104 (`api.py:1228`)**: `uvicorn.run(host="0.0.0.0")` solo se ejecuta con `python api.py`. En
  un contenedor o en Render escuchar en todas las interfaces es lo correcto. Aceptado.
* **B310 (`chat.py:87`)**: `urlopen` con una URL que empieza con el literal
  `https://generativelanguage.googleapis.com/…`; solo el nombre del modelo viene de una variable de
  entorno. No hay esquema `file:` posible. Riesgo bajo, aceptado.

### 3.2 Fallback de `JWT_SECRET`

```python
JWT_SECRET = os.environ.get("JWT_SECRET", secrets.token_hex(32))   # api.py:27
```

* **Lo bueno:** no hay un secreto *hardcodeado*; si falta la variable, el secreto es aleatorio
  (256 bits) y nadie puede falsificar tokens.
* **Lo malo:** falla **en silencio** y genera tres problemas de fiabilidad:
  1. cada **reinicio o despliegue** genera un secreto nuevo e invalida **todas** las sesiones (12 h),
     con 401 masivos sin causa aparente;
  2. con **más de un worker** (`uvicorn --workers 4`, o varias réplicas en Render), cada proceso tiene
     su propio secreto: un token emitido por el worker A da `401 Token inválido` en el worker B, un
     error intermitente casi imposible de diagnosticar;
  3. `secrets.token_hex(32)` se evalúa **siempre**, aunque la variable exista (argumento por defecto
     ansioso). Es inofensivo, pero muestra que no se pensó como rama.
* **Corrección recomendada:** fallar al arrancar si falta (`JWT_SECRET = os.environ["JWT_SECRET"]`) o
  registrar un `WARNING` explícito y aceptar el fallback solo cuando `ENV=dev`.

### 3.3 Vulnerabilidades que bandit **no** ve (confirmadas ejecutando)

Son **más graves** que todo lo que reporta bandit. De los 37 endpoints de `api.py`, **21 no exigen
autenticación** (sin contar `/login`), y **10 de ellos modifican datos**:

| Endpoint sin autenticación | Efecto | Prueba |
|---|---|---|
| `PUT /usuarios/{id}` | **cambia la contraseña o el rol de cualquier usuario, incluido el administrador** → toma de cuenta | `SEC-01` |
| `DELETE /usuarios/{id}` | desactiva a cualquier usuario (denegación de servicio a operadores) | `SEC-02` |
| `GET /usuarios` | enumera usuarios, roles y áreas asignadas | `SEC-03` |
| `POST /turno/archivar` | cierra el turno y desactiva todos sus camiones | `SEC-04` |
| `PUT /camiones/{id}`, `PUT /camiones/{id}/reubicacion` ("admin"), `DELETE /camiones/{id}` | mueve o saca camiones del patio | `SEC-05` |
| `POST /corridas`, `PUT /corridas/{serie}` | crea o altera la planeación del día | `TC-01` (Postman) |
| `PUT /tiempos/{serie}` | altera tiempos de servicio | `UT-*` |

Además:

* **Escalamiento de privilegios por diseño (CWE-269):** la regla "el operador solo ve su área" se
  aplica en `GET /camiones`, pero un operador puede llamar `PUT /camiones/{id}` (sin auth) y mover
  cualquier camión a cualquier área.
* **CORS `allow_origins=["*"]`** con `allow_headers=["*"]`: el token viaja en una cabecera `Bearer`, no
  en una cookie, así que el riesgo CSRF es bajo; aun así conviene limitarlo al dominio de Vercel.
* **Sin límite de intentos en `/login`.** bcrypt frena la fuerza bruta (~0.2 s por intento), pero no hay
  bloqueo ni *rate limiting*.
* **`datetime.utcnow()`** (`_make_token`) está obsoleta desde Python 3.12.

## 4. Tabla de deuda técnica priorizada

Severidad: **Crítica** (riesgo de seguridad o pérdida de datos), **Alta** (fallo funcional o de
rendimiento medible), **Media** (mantenibilidad), **Baja** (cosmético). El esfuerzo es una estimación de
horas de desarrollo + prueba para una persona que conoce el código.

| Prioridad | ID | Deuda | Severidad | Esfuerzo | Evidencia |
|---:|---|---|---|---:|---|
| 1 | V1 | 21 endpoints sin autenticación (10 de escritura); toma de cuenta vía `PUT /usuarios/{id}` | **Crítica** | 3 h (dependencias por router + roles) | `SEC-01…05` |
| 2 | P1 | Subconsulta correlacionada sin índice en `GET /camiones` | **Alta** | 1 h (migración 008, ya hecha en este portafolio) | [`../tests-performance/analisis_rendimiento.md`](../tests-performance/analisis_rendimiento.md) |
| 3 | B1 | `update_tiempos` resta `float − Decimal` → **HTTP 500** al completar un tiempo que ya tiene entrada guardada | **Alta** | 0.5 h (`float(existing.entry_time_num)`) | `UT-06` |
| 4 | B2 | `if en and ex`: una entrada a las 00:00 (serial 0.0) no calcula duración | Alta | 0.5 h (`is not None`) | `UT-07` |
| 5 | V2 | `JWT_SECRET` con fallback aleatorio silencioso | Alta | 0.5 h | §3.2 |
| 6 | S3 | `archivar_turno` no marca `is_dirty` → el cierre no llega a Sheets | Alta | 0.5 h | revisión manual |
| 7 | S1 | God Module `api.py` | Media | 16 h (división en 9 routers + pruebas de regresión) | [`cbo_lcom.md`](cbo_lcom.md) |
| 8 | S2/S3 | SQL duplicado (último movimiento, desactivar registro, insertar movimiento) | Media | 3 h (capa `repos/`) | §2 |
| 9 | S4 | 4 mapas de nombres de área | Media | 2 h | §1 |
| 10 | B3 | Sin validación de `salida < entrada` (duración negativa) | Media | 0.5 h | `UT-08` |
| 11 | V3 | CORS `*`, sin *rate limiting* en `/login` | Media | 1 h | §3.3 |
| 12 | S5/S6 | Stub `POST /historial`, centinela `***`, rama muerta | Baja | 1 h | §1 |
| 13 | F401 | 28 imports sin usar | Baja | 0.25 h (`ruff --fix`) | `flake8_report.txt` |
| 14 | Estilo | 136 avisos cosméticos restantes de flake8 | Baja | 0.25 h (formateador) | `flake8_report.txt` |
| | | **Total estimado** | | **≈ 30 h** | |

**Índice de deuda (estilo SQALE):** con ≈ 30 h de remediación sobre 3,464 líneas de producción
(2,622 SLOC según `radon raw`), a un costo de desarrollo de referencia de 0.06 h/línea (≈ 157 h para reescribirlo),
el *technical debt ratio* ≈ 30 / 157 ≈ **19 %**, que en la escala de SonarQube corresponde a la
calificación **C** (11–20 %), en el límite con D. La deuda crítica (V1) cuesta solo 3 h; es la de **mejor retorno**.
