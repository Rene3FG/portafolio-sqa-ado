# Análisis de rendimiento y observabilidad

> Corridas del 2026-12-02, 15:07–15:29 (hora de Oaxaca), en una laptop Lenovo de 12 hilos y 15 GB de RAM.
> Stack de [`docker-compose.yml`](docker-compose.yml): Postgres 17, API (`./sut`, 1 proceso uvicorn,
> `DISABLE_SYNC=1`), InfluxDB 1.8, Grafana 11.6 y k6. Orquestado por [`run_perf.sh`](run_perf.sh).
> Datos crudos: `results/{before,after}_{load,stress}.json` (`--summary-export`),
> [`results/resumen.md`](results/resumen.md) (desglose por endpoint y escalón, consultado a InfluxDB),
> [`results/corridas.csv`](results/corridas.csv) (rango de tiempo de cada corrida),
> [`explain_before.txt`](explain_before.txt) y [`explain_after.txt`](explain_after.txt).

## 1. Escenario

| Elemento | Valor |
|---|---|
| Datos ([`seed.sql`](seed.sql)) | **21,562** registros y 21,562 corridas (60 días de historial de 500 unidades); **64,286** movimientos; **500 unidades activas hoy** (400 de lectura y 100 "de ciclo" que reingresan al pasar por Salida, para que el patio no se vacíe durante la prueba) |
| Mezcla de tráfico por iteración ([`comun.js`](comun.js)) | 40 % `GET /camiones` · 25 % `GET /corridas` · 25 % `GET /registros` · 10 % `POST /camiones/{serie}/avanzar` |
| Autenticación | `POST /login` una vez en `setup()`; el JWT se comparte entre VUs |
| Think time (Z) | `sleep(1)` = 1 s por iteración |
| Carga, [`load_test.js`](load_test.js) | rampa 1 min → 30 VUs, meseta 3 min, bajada 30 s |
| Estrés, [`stress_test.js`](stress_test.js) | 50 → 100 → 200 → 400 → 800 VUs (20 s de subida + 40 s sostenido cada escalón), bajada 30 s |
| Umbrales | `http_req_duration: p(95)<500` · `http_req_failed: rate<0.01` |
| Antes / después | **Antes**: esquema original (sin índices secundarios en `movements`). **Después**: `migration_008_indices_rendimiento.sql`. La base se vuelve a sembrar antes de cada corrida, así que las cuatro parten de los mismos datos. |

## 2. Fórmulas aplicadas a los datos medidos

### 2.1 Throughput: R = transacciones exitosas / tiempo total

| Corrida | Exitosas | Tiempo total (s) | **R (req/s)** |
|---|---:|---:|---:|
| before_load | 6,284 | 270.8 | **23.20** |
| after_load | 6,401 | 270.8 | **23.63** |
| before_stress | 11,132 (de 11,201) | 340.4 | **32.70** |
| after_stress | 12,216 (de 12,254) | 334.9 | **36.47** |

En la carga, R incluye la rampa y la bajada. **En la meseta** (30 VUs sostenidos) se midió
**27.75 req/s** antes y **28.34 req/s** después (InfluxDB, ventana de 170 s).

### 2.2 Tasa de llegada (N / T) y Ley de Little

Con un sistema cerrado de N usuarios y think time Z:

* **Tasa de llegada nominal** = N / T = 30 VUs / 1 s = **30 req/s**: el máximo si la respuesta fuera instantánea.
* **Ley de Little** para el ciclo completo: N = X · (R̄ + Z) ⇒ X = N / (R̄ + Z).

| | N | Z | R̄ medido en meseta | X predicha = N/(R̄+Z) | X medida en meseta | Error |
|---|---:|---:|---:|---:|---:|---:|
| Antes | 30 | 1 s | 0.0801 s | 30 / 1.0801 = **27.78 req/s** | 27.75 req/s | 0.1 % |
| Después | 30 | 1 s | 0.0584 s | 30 / 1.0584 = **28.34 req/s** | 28.34 req/s | 0.0 % |

La ley se cumple casi exacto, lo que valida las mediciones. También explica por qué en la carga el
throughput casi no cambia (+2 %): con Z = 1 s, el ciclo de cada VU lo domina el think time; bajar
R̄ 22 ms solo acorta el ciclo un 2 %. **La mejora se ve en la latencia, no en el throughput**, mientras el
sistema no esté saturado.

**Punto de saturación teórico** N* = X_máx · (R₀ + Z), donde X_máx es el throughput del primer escalón
de estrés y R₀ la mediana sin contención:

* antes: 35.4 × (0.072 + 1) ≈ **38 VUs**
* después: 38.5 × (0.049 + 1) ≈ **40 VUs**

Pasado N*, cada VU extra solo **añade cola**: con 800 VUs, Little da R̄ = N/X − Z = 800/32.5 − 1 ≈ **23.6 s**
antes y 800/36.8 − 1 ≈ **20.7 s** después, del mismo orden que los P95 de 39.2 s y 36.1 s medidos en ese
escalón.

### 2.3 D = bytes por petición (`data_received` / `http_reqs`)

| Corrida | `data_received` | Peticiones | **D** |
|---|---:|---:|---:|
| before_load | 893.9 MB | 6,284 | **142,256 B ≈ 139 KB** |
| after_load | 922.8 MB | 6,401 | 144,169 B ≈ 141 KB |
| before_stress | 1,598.9 MB | 11,201 | 142,744 B ≈ 139 KB |
| after_stress | 1,748.3 MB | 12,254 | 142,669 B ≈ 139 KB |

Cada petición transfiere en promedio **≈ 140 KB**: `GET /camiones`, `/corridas` y `/registros` devuelven
**los 500 registros del día completos, sin paginación ni compresión**. Con 35 req/s la API serializa
≈ 5 MB/s de JSON en Python.

### 2.4 Percentil 95 (L95)

| Corrida | P50 | P90 | **P95** | P99 | Máx |
|---|---:|---:|---:|---:|---:|
| before_load | 72.0 ms | 135.4 ms | **157.4 ms** | 207.5 ms | 260.6 ms |
| after_load | 49.0 ms | 104.7 ms | **125.2 ms** | 169.8 ms | 237.3 ms |
| before_stress | 4,300 ms | 23,865 ms | **30,238 ms** | 53,179 ms | 60,001 ms |
| after_stress | 4,382 ms | 21,385 ms | **26,921 ms** | 43,671 ms | 60,001 ms |

El máximo de 60,001 ms es el *timeout* por defecto de k6: esas
peticiones no recibieron respuesta.

### 2.5 Tasa de error = peticiones no 2xx / total × 100

| Corrida | Fallidas / total | **Tasa de error** | Umbral < 1 % |
|---|---:|---:|:---:|
| before_load | 0 / 6,284 | **0 %** | ✔ |
| after_load | 0 / 6,401 | **0 %** | ✔ |
| before_stress | 69 / 11,201 | **0.616 %** | ✔ |
| after_stress | 38 / 12,254 | **0.310 %** | ✔ |

Los errores del estrés son *timeouts* de 60 s concentrados al final del escalón de 800 VUs (pico visible
en el panel "Errores" de Grafana) y afectan a `GET /camiones` y `avanzar`, las peticiones más lentas.

### 2.6 % de mejora = (inicial − optimizado) / inicial × 100

| Métrica | Antes | Después | **% de mejora** |
|---|---:|---:|---:|
| `EXPLAIN ANALYZE` de la consulta de `GET /camiones` | 22.488 ms | 3.721 ms | **83.5 %** |
| `EXPLAIN ANALYZE` de `GET /movimientos` (filtro por día) | 4.539 ms | 0.651 ms | **85.7 %** |
| `GET /camiones`, tiempo promedio (carga) | 111.5 ms | 59.5 ms | **46.6 %** |
| `GET /camiones`, P95 (carga) | 185.0 ms | 132.0 ms | **28.6 %** |
| P50 global (carga) | 72.0 ms | 49.0 ms | **31.9 %** |
| **P95 global (carga)** | **157.4 ms** | **125.2 ms** | **20.5 %** |
| P95 en el escalón de 50 VUs (estrés) | 778.0 ms | 571.9 ms | **26.5 %** |
| P95 global (estrés) | 30,238 ms | 26,921 ms | **11.0 %** |
| Tasa de error (estrés) | 0.616 % | 0.310 % | **49.7 %** |
| Throughput máximo sostenido (escalón de 50 VUs) | 35.4 req/s | 38.5 req/s | **+8.8 %** (aumento) |
| Throughput del estrés completo | 32.70 req/s | 36.47 req/s | **+11.5 %** (aumento) |

Los endpoints que **no** usan la subconsulta (`GET /corridas`, `GET /registros`) no cambian
(P95 122 → 129 ms y 98 → 105 ms, dentro del ruido), lo que confirma que la mejora se debe al índice y no a
una variación del entorno.

## 3. Tabla antes vs. después (resumen)

| | **Carga antes** | **Carga después** | **Estrés antes** | **Estrés después** |
|---|---:|---:|---:|---:|
| VUs máx. | 30 | 30 | 800 | 800 |
| Peticiones | 6,284 | 6,401 | 11,201 | 12,254 |
| R (req/s) | 23.20 | 23.63 | 32.70 | 36.47 |
| P95 | 157.4 ms | **125.2 ms** | 30.2 s | **26.9 s** |
| Tasa de error | 0 % | 0 % | 0.616 % | **0.310 %** |
| D (bytes/petición) | 142,256 | 144,169 | 142,744 | 142,669 |
| Umbrales k6 | ✔ cumplidos | ✔ cumplidos | ✘ P95 | ✘ P95 |

## 4. Punto de quiebre (*breaking point*)

Tramos sostenidos de 40 s de cada escalón (fuente: InfluxDB, [`results/resumen.md`](results/resumen.md)):

| VUs | RPS antes | P95 antes | Error antes | RPS después | P95 después | Error después |
|---:|---:|---:|---:|---:|---:|---:|
| 50 | 35.4 | **778 ms** ✘ | 0.07 % | 38.5 | **572 ms** ✘ | 0 % |
| 100 | 34.9 | 3,034 ms | 0 % | 37.0 | 2,733 ms | 0.07 % |
| 200 | 34.5 | 7,674 ms | 0 % | 37.5 | 6,688 ms | 0 % |
| 400 | 31.9 | 18,289 ms | 0 % | 37.2 | 14,880 ms | 0 % |
| 800 | 32.5 | 39,186 ms | 0 % | 36.8 | 36,144 ms | 0.07 % |

* **Punto de quiebre por latencia (P95 > 500 ms): entre 30 y 50 VUs**, antes y después. Con 30 VUs se
  cumple el umbral (157 / 125 ms) y con 50 ya no (778 / 572 ms). Coincide con el N* ≈ 38–40 VUs de la Ley
  de Little.
* **Techo de throughput: ≈ 35 req/s antes y ≈ 38 req/s después.** A partir de 50 VUs el RPS **deja de
  crecer** (curva plana en Grafana) y solo crece la latencia: el sistema hace cola.
* **Por errores (> 1 %) no se llegó al quiebre:** el sistema **se degrada pero no se cae**. La API encola
  y responde tarde en vez de rechazar; los únicos errores son *timeouts* de cliente a 60 s.
* **Nuevo cuello de botella tras la optimización.** Muestreo con `docker stats` a 100 VUs
  ([`results/docker_stats_100vus.txt`](results/docker_stats_100vus.txt)): **API 130 % de CPU**
  (un núcleo saturado por el GIL de Python más el trabajo en C de psycopg) frente a **Postgres 49 %**,
  con 5 conexiones activas (el `pool_size` por defecto de SQLAlchemy). La base de datos ya no es el
  límite: lo es el **único proceso uvicorn** serializando ≈ 140 KB por respuesta.

## 5. Diagnóstico y optimización

**Hipótesis inicial:** `GET /camiones` ejecuta, por cada registro activo, una subconsulta correlacionada
que busca el último movimiento del camión, sin índice por `serial_number`.

**Confirmación con `EXPLAIN ANALYZE`** ([`explain_before.txt`](explain_before.txt)): el planificador
resuelve `ORDER BY m.id DESC LIMIT 1` recorriendo **`movements_pkey` hacia atrás** con
`Filter: (serial_number = r.serial_number)` y descarta **390 filas por camión en promedio**, 500 veces por
petición (≈ 195,000 filas leídas para devolver 500). El costo crece a lo largo del día, porque cada
movimiento nuevo de otro camión es una fila más que saltar.

**De la hipótesis de 3 índices, solo uno era necesario:**

| Índice propuesto | Veredicto | Evidencia |
|---|---|---|
| `movements (serial_number, id DESC)` | **Necesario** | 22.5 → 3.7 ms; el plan pasa a `Index Scan using idx_movements_serial_id_desc`, 1 fila por camión |
| `movements (date)` | **Necesario** (otro endpoint) | `GET /movimientos` y `/turno/archivar` hacían `Seq Scan` descartando 63,186 filas; 4.5 → 0.65 ms |
| `records (date, is_active)` | No | `records_date_serial_number_key` (UNIQUE) ya se usa: `Bitmap Index Scan`, 0.1 ms |
| `trips (serial_number, date)` | No | `trips_date_serial_number_key` (UNIQUE) ya se usa en el join: 1 fila por loop |

**Reescritura de la subconsulta: evaluada y descartada.** Con el índice creado se midieron 7 repeticiones:

| Variante | Mediana de `EXPLAIN ANALYZE` |
|---|---:|
| Subconsulta correlacionada (original) | 2.51 ms |
| `LEFT JOIN LATERAL (… LIMIT 1)` | 2.48 ms |
| `DISTINCT ON (serial_number)` sobre los activos | 32.4 ms (*seq scan* de `movements`) |

`LATERAL` produce el mismo plan (Nested Loop + Index Scan) y la diferencia está en el ruido; `DISTINCT ON`
empeora. Como el enunciado pide reescribir solo si mejora, **se conservó el SQL original**. Así el
cambio es solo de esquema, se aplica sin desplegar código y beneficia también a las otras dos copias de la
misma consulta (`_area_actual_camion` y `avanzar_camion`).

**Cambio aplicado:** [`sut/migration_008_indices_rendimiento.sql`](../sut/migration_008_indices_rendimiento.sql),
commit `98922e2`, parche
[`0002-SUT-migration_008-…patch`](../sut/patches/0002-SUT-migration_008-ndices-de-rendimiento-en-movements.patch).

## 6. Recomendaciones siguientes (no aplicadas)

1. **Paginar o filtrar** `GET /camiones`, `/corridas` y `/registros` (≈ 140 KB por respuesta) y activar
   `GZipMiddleware`: reduce D y el costo de serialización, el cuello de botella actual.
2. **Varios workers** (`uvicorn --workers N` o gunicorn) para usar más de un núcleo. **Requisito previo:**
   corregir el *fallback* de `JWT_SECRET` (deuda V2), porque con varios procesos cada uno generaría su
   propio secreto y los tokens fallarían de forma intermitente.
3. Subir `pool_size` de SQLAlchemy de 5 a ~10 por worker, ajustado al límite de conexiones de Supabase.
4. Usar `ETag`/`Cache-Control` corto en `GET /camiones`: el panel lo consulta en intervalos y el patio cambia
   pocas veces por minuto.

## 7. Capturas de Grafana

Generadas automáticamente por [`capturar_grafana.sh`](capturar_grafana.sh) (Chrome headless, modo kiosco,
rango exacto de cada corrida ±15 s según `results/corridas.csv`):

| Corrida | Rango (hora de Oaxaca) | Captura |
|---|---|---|
| Carga, antes | 15:07:51 – 15:12:23 | [`screenshots/grafana_before_load.png`](screenshots/grafana_before_load.png) |
| Estrés, antes | 15:12:36 – 15:18:18 | [`screenshots/grafana_before_stress.png`](screenshots/grafana_before_stress.png) |
| Carga, después | 15:18:21 – 15:22:53 | [`screenshots/grafana_after_load.png`](screenshots/grafana_after_load.png) |
| Estrés, después | 15:23:06 – 15:28:43 | [`screenshots/grafana_after_stress.png`](screenshots/grafana_after_stress.png) |
