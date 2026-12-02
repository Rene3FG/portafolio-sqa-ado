# Acoplamiento (CBO) y cohesión (LCOM) del backend

> Cifras generadas con [`cbo_lcom.py`](cbo_lcom.py) (análisis de AST, sin ejecutar el código) sobre
> los 14 módulos de producción de [`../sut`](../sut). Salida cruda: [`cbo_lcom_output.txt`](cbo_lcom_output.txt).

## 1. Definiciones usadas

| Métrica | Definición aplicada |
|---|---|
| **Fan-out** (módulo) | Nº de módulos *internos* distintos que importa (incluye imports diferidos dentro de funciones). |
| **Fan-in** (módulo) | Nº de módulos internos distintos que lo importan. |
| **Llamadas** | Nº de llamadas a funciones/clases de otro módulo interno (acoplamiento por uso, no solo por import). |
| **CBO** (módulo) | Chidamber-Kemerer adaptado a módulos: \|fan-in ∪ fan-out\| = módulos internos distintos con los que está acoplado. |
| **CBO** (clase) | Nº de otras clases o módulos (internos o externos) que la clase referencia en bases, anotaciones o cuerpo, sin contar *builtins* ni tipos de `typing`. |
| **LCOM4** | Hitz-Montazeri: componentes conexos del grafo de métodos, donde dos métodos se unen si comparten un atributo `self.x` o uno llama al otro. **1 = cohesiva**; > 1 = la clase debería partirse. |
| **LCOM-HS** | Henderson-Sellers: (μ̄(A) − m)/(1 − m), con m = nº de métodos y μ(A) = métodos que usan el atributo A. **0 = cohesión perfecta, 1 = nula.** |

Se reportan **ambas** LCOM: LCOM4 dice si la clase se parte en piezas independientes; Henderson-Sellers
mide qué tan repartido está el uso de los atributos. Los modelos Pydantic no tienen métodos, así que
LCOM no aplica (n/a).

## CBO por módulo

| Módulo | Fan-in | Fan-out | Llamadas a módulos internos | Paquetes externos | CBO | Lo importan | Importa |
|---|---:|---:|---:|---:|---:|---|---|
| `api.py` | 0 | 8 | 43 | 15 | 8 | — | analiticas, chat, checkin, config, db_client, routing, sync_engine, tiempo |
| `sync_engine.py` | 3 | 5 | 18 | 4 | 8 | api, main, sync_once | config, db_client, mapping, sheets_client, tiempo |
| `config.py` | 6 | 0 | 0 | 2 | 6 | api, db_client, main, mapping, sheets_client, sync_engine | — |
| `tiempo.py` | 5 | 0 | 0 | 2 | 5 | api, chat_tools, checkin, db_client, sync_engine | — |
| `db_client.py` | 2 | 2 | 11 | 4 | 4 | api, sync_engine | config, tiempo |
| `checkin.py` | 1 | 2 | 7 | 10 | 3 | api | routing, tiempo |
| `chat.py` | 1 | 1 | 2 | 11 | 2 | api | chat_tools |
| `chat_tools.py` | 1 | 1 | 1 | 3 | 2 | chat | tiempo |
| `main.py` | 0 | 2 | 1 | 3 | 2 | — | config, sync_engine |
| `mapping.py` | 1 | 1 | 0 | 2 | 2 | sync_engine | config |
| `routing.py` | 2 | 0 | 0 | 0 | 2 | api, checkin | — |
| `sheets_client.py` | 1 | 1 | 0 | 3 | 2 | sync_engine | config |
| `analiticas.py` | 1 | 0 | 0 | 4 | 1 | api | — |
| `sync_once.py` | 0 | 1 | 1 | 0 | 1 | — | sync_engine |

## CBO y LCOM por clase

| Módulo | Clase | Tipo | CBO | Métodos | Atributos self | LCOM4 | LCOM-HS | Acoplada con |
|---|---|---|---:|---:|---:|---:|---:|---|
| `api` | `CorrridaUpdate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `CorridaCreate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `RegistroUpdate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `MovimientoCreate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `MovimientoUpdate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `ArchivarTurnoRequest` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `LoginRequest` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `UsuarioCreate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `UsuarioUpdate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `AreaCreate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `AreaUpdate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `TiemposUpdate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `CamionUpdate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `HistorialCreate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `NfcTagCreate` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `api` | `NfcScan` | Pydantic | 1 | 0 | 0 | n/a | n/a | BaseModel |
| `chat` | `ProveedorError` | clase | 0 | 1 | 2 | 1 | indef. | — |
| `chat` | `Mensaje` | Pydantic | 2 | 0 | 0 | n/a | n/a | BaseModel, Field |
| `chat` | `ChatRequest` | Pydantic | 3 | 0 | 0 | n/a | n/a | BaseModel, Field, Mensaje |
| `chat_tools` | `Contexto` | clase | 0 | 3 | 4 | 1 | 0.62 | — |
| `sheets_client` | `SheetsClient` | clase | 5 | 9 | 2 | 1 | 0.94 | Credentials, GOOGLE_CREDS_FILE, SPREADSHEET_ID, gspread, logger |

> **Nota sobre `checkin.py` y `sync_engine.py`:** ninguno de los dos define clases. `checkin.py` construye
> su router con una *closure* (`crear_router(db, avanzar_camion, area_sesion)`) y `sync_engine.py` es un
> conjunto de funciones con estado global (`engine`, `sheets`). Su acoplamiento se mide a nivel módulo.
> Por la misma razón `chat.py` y `checkin.py` aparecen con fan-in 1: `api.py` les **inyecta** `db`,
> `get_current_user` y `avanzar_camion` como parámetros, un acoplamiento en tiempo de ejecución que el
> análisis de imports no ve. Con esas dependencias inyectadas, el CBO real de `chat.py` y `checkin.py`
> sube a 3 y 4.

## 2. Lectura de los resultados

**Clases.** Las 3 clases con métodos son cohesivas por LCOM4 (= 1). `SheetsClient` tiene LCOM-HS 0.94
porque 8 de sus 9 métodos solo usan `self.sh` vía `get_sheet()`, y `_col_num_to_letter` es un método
estático que no toca atributos. Es cohesiva pero "delgada": un adaptador de la API de Google y nada más,
que es lo que se espera de ella. `Contexto` (chat) tiene LCOM-HS 0.62: `disp` y `resolver_area`
comparten los diccionarios de traducción y nada más. Los 18 modelos Pydantic tienen CBO 1–3 (solo
`BaseModel`/`Field`), así que el problema de diseño **no está en las clases**.

**Módulos.** El acoplamiento se concentra en dos nodos:

* `api.py`: fan-out 8 (es el módulo que más importa) y **15 paquetes externos**, con 43 llamadas a otros módulos internos.
* `sync_engine.py`: CBO 8 (fan-in 3 + fan-out 5). Es el puente entre Google Sheets (`sheets_client`, `mapping`)
  y Postgres (`db_client`). Lo importa también `api.py` (hilo de sincronización).
* `config.py` y `tiempo.py` tienen fan-in alto (6 y 5) y fan-out 0. Son **módulos estables** de los que
  todos dependen, lo cual es sano mientras no cambien.

## 3. `api.py` es un *God Module*

| Evidencia | Valor medido | Fuente |
|---|---:|---|
| Líneas totales / líneas lógicas (LLOC) | 1,228 / 786 | `radon_raw.txt` |
| Proporción de comentarios | 4 % | `radon_raw.txt` |
| Índice de mantenibilidad (MI) | **9.32** (rango B; el siguiente módulo peor, `sync_engine.py`, tiene 34.86) | `radon_mi.txt` |
| Endpoints declarados con `@app` | **37** (de 39 rutas de la API; las otras 2 son `/chat` y `/checkin`, ya extraídas a routers) | `grep @app.` |
| Modelos Pydantic | 16 | `cbo_lcom_output.txt` |
| Funciones definidas | 49 | AST |
| Paquetes externos distintos | 15 | `cbo_lcom_output.txt` |
| Avisos de flake8 (máx. 120 col.) | 85 de 164 del proyecto (52 %) | `flake8_report.txt` |
| Hallazgos B608 de bandit | 9 de 19 | `bandit_report.txt` |

El módulo mezcla **seis responsabilidades** que en una arquitectura por capas viven separadas:

1. configuración de seguridad (JWT, `HTTPBearer`, `require_role`, `get_operador_area`);
2. arranque de la app y del **hilo de sincronización** con Google Sheets (`lifespan`, `_run_sync_loop`);
3. **16 DTOs** Pydantic;
4. **traducción de dominio** (mapas `AREA_DB_TO_DISPLAY`, `CORRIDA_FIELD_DB`, `REGISTRO_FIELD_DB`…);
5. **acceso a datos** con SQL crudo escrito en línea dentro de cada endpoint (no hay capa de repositorio);
6. **reglas de negocio** (avance de ruta, cierre de turno, reubicación).

Consecuencias observables: cualquier cambio en una tabla obliga a editar `api.py`; las pruebas tienen
que levantar **toda** la app (incluido el router del chat) para probar un solo endpoint; y el SQL de
"último movimiento de un camión" está **copiado 3 veces** (`_area_actual_camion`, `get_camiones` y
`avanzar_camion`), además de una cuarta variante con `DISTINCT ON` en `chat_tools._ULTIMO_MOV`.
Pylint no detecta esa duplicación (`pylint_duplicates.txt` sale limpio) porque las copias no son
líneas idénticas consecutivas.

### Propuesta de división en routers (`APIRouter`)

```
sut/
├── app.py                  # FastAPI(), CORS, lifespan, include_router(...)
├── core/
│   ├── seguridad.py        # JWT, get_current_user, require_role, get_operador_area
│   ├── db.py               # engine, db(), row_to_dict
│   └── areas.py            # AREA_DB_TO_DISPLAY / AREA_DISPLAY_TO_DB (fuente única)
├── repos/
│   └── movimientos.py      # ultimo_movimiento(conn, serie), insertar_movimiento(...)
└── routers/
    ├── auth.py             # /login, /me
    ├── usuarios.py         # /usuarios, /roles             (require_role Administrador)
    ├── corridas.py         # /corridas
    ├── registros.py        # /registros
    ├── movimientos.py      # /movimientos, /historial
    ├── camiones.py         # /camiones, /camiones/{serie}/avanzar, /nfc/*
    ├── catalogos.py        # /areas, /tipos-camion
    ├── tiempos_kpis.py     # /tiempos, /kpis, /analiticas
    └── turnos.py           # /turno/archivar
```

| Router propuesto | Endpoints que absorbe | Dependencias que necesita |
|---|---:|---|
| `auth` | 2 | seguridad, db |
| `usuarios` | 5 | seguridad, db |
| `corridas` | 4 | db |
| `registros` | 3 | seguridad, db, repos.movimientos |
| `movimientos` (+ historial) | 6 | seguridad, db, areas |
| `camiones` (+ nfc) | 7 | seguridad, db, areas, routing, checkin, repos.movimientos |
| `catalogos` | 5 | seguridad, db |
| `tiempos_kpis` | 4 | seguridad, db, analiticas |
| `turnos` | 1 | db |
| **Total** | **37** | |

Beneficios esperados: ningún archivo pasa de ~250 líneas; la consulta de "último movimiento" queda en
**un** lugar (`repos/movimientos.py`), justo donde se aplicaría la optimización de la Dimensión 3; y la
autenticación se puede imponer **por router**
(`APIRouter(dependencies=[Depends(get_current_user)])`). Eso cierra de una vez los 21 endpoints que hoy
no la piden (ver [`deuda_tecnica.md`](deuda_tecnica.md#3-vulnerabilidades)). El patrón ya existe en el
propio proyecto: `chat.crear_router(...)` y `checkin.crear_router(...)` son routers extraídos con
inyección de dependencias.
