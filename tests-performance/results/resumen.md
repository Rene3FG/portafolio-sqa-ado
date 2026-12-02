# Resumen automático de las corridas k6

| Corrida | Peticiones | RPS | P50 ms | P95 ms | P99 ms | Máx ms | % error | Bytes/petición | Umbrales k6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| before_load | 6284 | 23.2 | 72.0 | 157.4 | 207.5 | 260.6 | 0 | 142256.1 | cumplidos |
| before_stress | 11201 | 32.91 | 4300.0 | 30238.5 | 53178.7 | 60001.1 | 0.616 | 142744.3 | NO cumplidos (código 99) |
| after_load | 6401 | 23.63 | 49.0 | 125.2 | 169.8 | 237.3 | 0 | 144169.3 | cumplidos |
| after_stress | 12254 | 36.59 | 4381.7 | 26921.1 | 43671.2 | 60000.9 | 0.31 | 142669.0 | NO cumplidos (código 99) |

## before_load: por endpoint

| Endpoint | Peticiones | Prom ms | P95 ms | % error |
|---|---:|---:|---:|---:|
| GET /camiones | 2552 | 111.5 | 185.0 | 0 |
| GET /corridas | 1519 | 66.7 | 122.3 | 0 |
| GET /registros | 1568 | 51.8 | 98.5 | 0 |
| POST /camiones/{serie}/avanzar | 644 | 39.0 | 115.5 | 0 |

## before_stress: por endpoint

| Endpoint | Peticiones | Prom ms | P95 ms | % error |
|---|---:|---:|---:|---:|
| GET /camiones | 4532 | 12087.3 | 31279.8 | 1.192 |
| GET /corridas | 2764 | 4637.9 | 11306.8 | 0 |
| GET /registros | 2818 | 4952.2 | 11348.9 | 0 |
| POST /camiones/{serie}/avanzar | 1086 | 11794.5 | 31363.1 | 1.381 |

### before_stress: por escalón (tramo sostenido de 40 s)

| VUs | Peticiones | RPS | P95 ms | % error |
|---:|---:|---:|---:|---:|
| 50 | 1417 | 35.4 | 778.0 | 0.07 |
| 100 | 1394 | 34.9 | 3033.9 | 0 |
| 200 | 1378 | 34.5 | 7673.7 | 0 |
| 400 | 1277 | 31.9 | 18288.7 | 0 |
| 800 | 1299 | 32.5 | 39186.4 | 0 |

## after_load: por endpoint

| Endpoint | Peticiones | Prom ms | P95 ms | % error |
|---|---:|---:|---:|---:|
| GET /camiones | 2522 | 59.5 | 132.0 | 0 |
| GET /corridas | 1620 | 67.8 | 128.7 | 0 |
| GET /registros | 1628 | 52.8 | 105.4 | 0 |
| POST /camiones/{serie}/avanzar | 630 | 45.2 | 139.5 | 0 |

## after_stress: por endpoint

| Endpoint | Peticiones | Prom ms | P95 ms | % error |
|---|---:|---:|---:|---:|
| GET /camiones | 4923 | 10640.5 | 28341.5 | 0.488 |
| GET /corridas | 3044 | 4206.0 | 10605.4 | 0 |
| GET /registros | 3053 | 4227.6 | 10670.0 | 0 |
| POST /camiones/{serie}/avanzar | 1233 | 10948.0 | 28389.8 | 1.135 |

### after_stress: por escalón (tramo sostenido de 40 s)

| VUs | Peticiones | RPS | P95 ms | % error |
|---:|---:|---:|---:|---:|
| 50 | 1540 | 38.5 | 571.9 | 0 |
| 100 | 1481 | 37.0 | 2732.5 | 0.07 |
| 200 | 1502 | 37.5 | 6687.9 | 0 |
| 400 | 1489 | 37.2 | 14880.0 | 0 |
| 800 | 1473 | 36.8 | 36144.0 | 0.07 |
