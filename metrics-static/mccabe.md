# Complejidad ciclomática de McCabe — las 3 funciones más densas

> Fuente de las cifras: `radon cc` sobre los 14 módulos de producción de [`../sut`](../sut)
> ([`radon_cc.txt`](radon_cc.txt)). Grafos, tablas, V(G) y caminos base generados con
> [`mccabe_grafos.py`](mccabe_grafos.py) a partir de nodos y aristas trazados a mano leyendo el código.

## 1. Panorama Radon

| Métrica | Valor medido |
|---|---|
| Bloques analizados (funciones, métodos, clases) | **156** |
| CC promedio | **3.49** (rango A) |
| Bloques en rango A (1–5) / B (6–10) / C (11–20) | 127 / 19 / 10 |
| Bloques en D, E o F (> 20) | 0 |

Top 10 por complejidad:

| # | Función | Archivo:línea | CC (Radon) |
|---:|---|---|---:|
| 1 | `get_estado_area` | `chat_tools.py:150` | **15** |
| 2 | `get_camiones` | `api.py:674` | **13** |
| 3 | `update_tiempos` | `api.py:967` | **12** |
| 4 | `_push_planeacion` | `sync_engine.py:453` | 12 |
| 5 | `entrada_demo` | `checkin.py:129` | 12 |
| 6 | `_gemini` | `chat.py:74` | 12 |
| 7 | `_pull_row_taller` | `sync_engine.py:189` | 11 |
| 8 | `get_corridas` (herramienta del chat) | `chat_tools.py:111` | 11 |
| 9 | `_contenidos_gemini` | `chat.py:57` | 11 |
| 10 | `update_usuario` | `api.py:1100` | 11 |

Ninguna función supera 20 (umbral de "riesgo alto" de McCabe), pero las 10 de la tabla
están en el rango C (11–20, "complejidad moderada / más difícil de probar").

## 2. Criterio de construcción del grafo

* Un **nodo** es una sentencia o bloque secuencial; un **nodo predicado** (rombo amarillo) es
  cualquier punto donde el flujo se bifurca.
* Para que el grafo sea comparable con Radon se modelan **todas** las decisiones que Radon cuenta
  (criterio extendido de McCabe/Myers):
  * `if`/`elif`, `for` y `while` (la condición del bucle es un predicado con arista de regreso);
  * cada **comprensión o generador** (`[... for ...]`, `{...}`, `sum(... for ...)`) es un bucle, y su
    `if` de filtro es otro predicado;
  * cada **ternario** `a if c else b` es un predicado;
  * cada **operador booleano** `and`/`or` en cortocircuito es un predicado
    (`x or "default"` se bifurca en "x es verdadero" / "usar el default").
* `with`, `return`, `raise` y llamadas a funciones no son predicados. Todos los `return`/`raise`
  convergen en un nodo de salida único **X**, así que P (componentes conexos) = 1.

## 3. Grafos de flujo

### `chat_tools.get_estado_area` (sut/chat_tools.py:150)

```mermaid
flowchart TD
    N1["1: f, err = _fecha(fecha)"]
    N2{"2: ¿err?"}
    N3["3: return {error}"]
    N4["4: area_bd, aviso, err = ctx.resolver_area(area)"]
    N5{"5: ¿err?"}
    N6["6: return {error}"]
    N7["7: with db: SELECT _ULTIMO_MOV; SELECT capacidades"]
    N8{"8: comprensión capacidad: ¿quedan caps?"}
    N9["9: capacidad[c.name] = c.capacity"]
    N10["10: inicia comprensión presentes"]
    N11{"11: comprensión presentes: ¿quedan rows?"}
    N12{"12: ¿not r.is_completed?"}
    N13["13: agrega r a presentes"]
    N14{"14: ¿area_bd is None?"}
    N15["15: out = []"]
    N16{"16: for nombre, cap: ¿quedan áreas?"}
    N17["17: inicia sum(1 for r in presentes ...)"]
    N18{"18: generador: ¿quedan presentes?"}
    N19{"19: ¿r.area == nombre?"}
    N20["20: ocup += 1"]
    N21["21: out.append({...})"]
    N22["22: return {fecha, areas}"]
    N23["23: inicia comprensión en_area"]
    N24{"24: comprensión en_area: ¿quedan presentes?"}
    N25{"25: ¿r.area == area_bd?"}
    N26["26: agrega r a en_area"]
    N27{"27: cap = capacidad.get(area_bd); ¿cap is None?"}
    N28["28: disponibles = None"]
    N29["29: disponibles = max(cap - len(en_area), 0)"]
    N30["30: inicia comprensión camiones"]
    N31{"31: comprensión camiones: ¿quedan en_area?"}
    N32{"32: ¿r.progress is not None?"}
    N33["33: avance = float(r.progress)"]
    N34["34: avance = None"]
    N35["35: agrega camión"]
    N36["36: return _con_aviso({...})"]
    X(["X: salida"])
    N1 --> N2
    N2 -->|sí| N3
    N2 -->|no| N4
    N3 --> X
    N4 --> N5
    N5 -->|sí| N6
    N5 -->|no| N7
    N6 --> X
    N7 --> N8
    N8 -->|sí| N9
    N8 -->|no| N10
    N9 --> N8
    N10 --> N11
    N11 -->|sí| N12
    N11 -->|no| N14
    N12 -->|sí| N13
    N12 -->|no| N11
    N13 --> N11
    N14 -->|sí| N15
    N14 -->|no| N23
    N15 --> N16
    N16 -->|sí| N17
    N16 -->|no| N22
    N17 --> N18
    N18 -->|sí| N19
    N18 -->|no| N21
    N19 -->|sí| N20
    N19 -->|no| N18
    N20 --> N18
    N21 --> N16
    N22 --> X
    N23 --> N24
    N24 -->|sí| N25
    N24 -->|no| N27
    N25 -->|sí| N26
    N25 -->|no| N24
    N26 --> N24
    N27 -->|sí| N28
    N27 -->|no| N29
    N28 --> N30
    N29 --> N30
    N30 --> N31
    N31 -->|sí| N32
    N31 -->|no| N36
    N32 -->|sí| N33
    N32 -->|no| N34
    N33 --> N35
    N34 --> N35
    N35 --> N31
    N36 --> X
    classDef pred fill:#ffe9b3,stroke:#b7791f,stroke-width:2px
    class N2,N5,N8,N11,N12,N14,N16,N18,N19,N24,N25,N27,N31,N32 pred
```

**Nodos** (rombo/amarillo = nodo predicado):

| Nodo | Sentencia / decisión | ¿Predicado? |
|---|---|:---:|
| 1 | `f, err = _fecha(fecha)` |  |
| 2 | `¿err?` | ✔ |
| 3 | `return {error}` |  |
| 4 | `area_bd, aviso, err = ctx.resolver_area(area)` |  |
| 5 | `¿err?` | ✔ |
| 6 | `return {error}` |  |
| 7 | `with db: SELECT _ULTIMO_MOV; SELECT capacidades` |  |
| 8 | `comprensión capacidad: ¿quedan caps?` | ✔ |
| 9 | `capacidad[c.name] = c.capacity` |  |
| 10 | `inicia comprensión presentes` |  |
| 11 | `comprensión presentes: ¿quedan rows?` | ✔ |
| 12 | `¿not r.is_completed?` | ✔ |
| 13 | `agrega r a presentes` |  |
| 14 | `¿area_bd is None?` | ✔ |
| 15 | `out = []` |  |
| 16 | `for nombre, cap: ¿quedan áreas?` | ✔ |
| 17 | `inicia sum(1 for r in presentes ...)` |  |
| 18 | `generador: ¿quedan presentes?` | ✔ |
| 19 | `¿r.area == nombre?` | ✔ |
| 20 | `ocup += 1` |  |
| 21 | `out.append({...})` |  |
| 22 | `return {fecha, areas}` |  |
| 23 | `inicia comprensión en_area` |  |
| 24 | `comprensión en_area: ¿quedan presentes?` | ✔ |
| 25 | `¿r.area == area_bd?` | ✔ |
| 26 | `agrega r a en_area` |  |
| 27 | `cap = capacidad.get(area_bd); ¿cap is None?` | ✔ |
| 28 | `disponibles = None` |  |
| 29 | `disponibles = max(cap - len(en_area), 0)` |  |
| 30 | `inicia comprensión camiones` |  |
| 31 | `comprensión camiones: ¿quedan en_area?` | ✔ |
| 32 | `¿r.progress is not None?` | ✔ |
| 33 | `avance = float(r.progress)` |  |
| 34 | `avance = None` |  |
| 35 | `agrega camión` |  |
| 36 | `return _con_aviso({...})` |  |
| X | `salida` |  |

**Aristas:**

| # | Desde → Hasta | Condición |
|---:|---|---|
| 1 | 1 → 2 | — |
| 2 | 2 → 3 | sí |
| 3 | 2 → 4 | no |
| 4 | 3 → X | — |
| 5 | 4 → 5 | — |
| 6 | 5 → 6 | sí |
| 7 | 5 → 7 | no |
| 8 | 6 → X | — |
| 9 | 7 → 8 | — |
| 10 | 8 → 9 | sí |
| 11 | 8 → 10 | no |
| 12 | 9 → 8 | — |
| 13 | 10 → 11 | — |
| 14 | 11 → 12 | sí |
| 15 | 11 → 14 | no |
| 16 | 12 → 13 | sí |
| 17 | 12 → 11 | no |
| 18 | 13 → 11 | — |
| 19 | 14 → 15 | sí |
| 20 | 14 → 23 | no |
| 21 | 15 → 16 | — |
| 22 | 16 → 17 | sí |
| 23 | 16 → 22 | no |
| 24 | 17 → 18 | — |
| 25 | 18 → 19 | sí |
| 26 | 18 → 21 | no |
| 27 | 19 → 20 | sí |
| 28 | 19 → 18 | no |
| 29 | 20 → 18 | — |
| 30 | 21 → 16 | — |
| 31 | 22 → X | — |
| 32 | 23 → 24 | — |
| 33 | 24 → 25 | sí |
| 34 | 24 → 27 | no |
| 35 | 25 → 26 | sí |
| 36 | 25 → 24 | no |
| 37 | 26 → 24 | — |
| 38 | 27 → 28 | sí |
| 39 | 27 → 29 | no |
| 40 | 28 → 30 | — |
| 41 | 29 → 30 | — |
| 42 | 30 → 31 | — |
| 43 | 31 → 32 | sí |
| 44 | 31 → 36 | no |
| 45 | 32 → 33 | sí |
| 46 | 32 → 34 | no |
| 47 | 33 → 35 | — |
| 48 | 34 → 35 | — |
| 49 | 35 → 31 | — |
| 50 | 36 → X | — |

**Cálculo:** N = 37 nodos, E = 50 aristas, P = 1 componente conexo, 14 nodos predicado.

- V(G) = E − N + 2P = 50 − 37 + 2·1 = **15**
- V(G) = P + 1 = 14 + 1 = **15**
- Radon: **15** → coincide

**Conjunto base de 15 caminos linealmente independientes** (verificado por rango de la matriz de aristas = 15):

1. `1 → 2 → 3 → X`
2. `1 → 2 → 4 → 5 → 6 → X`
3. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 15 → 16 → 22 → X`
4. `1 → 2 → 4 → 5 → 7 → 8 → 9 → 8 → 10 → 11 → 14 → 15 → 16 → 22 → X`
5. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 12 → 11 → 14 → 15 → 16 → 22 → X`
6. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 12 → 13 → 11 → 14 → 15 → 16 → 22 → X`
7. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 15 → 16 → 17 → 18 → 21 → 16 → 22 → X`
8. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 23 → 24 → 27 → 28 → 30 → 31 → 36 → X`
9. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 23 → 24 → 27 → 29 → 30 → 31 → 36 → X`
10. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 15 → 16 → 17 → 18 → 19 → 18 → 21 → 16 → 22 → X`
11. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 23 → 24 → 25 → 24 → 27 → 28 → 30 → 31 → 36 → X`
12. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 15 → 16 → 17 → 18 → 19 → 20 → 18 → 21 → 16 → 22 → X`
13. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 23 → 24 → 25 → 26 → 24 → 27 → 28 → 30 → 31 → 36 → X`
14. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 23 → 24 → 27 → 28 → 30 → 31 → 32 → 33 → 35 → 31 → 36 → X`
15. `1 → 2 → 4 → 5 → 7 → 8 → 10 → 11 → 14 → 23 → 24 → 27 → 28 → 30 → 31 → 32 → 34 → 35 → 31 → 36 → X`

### `api.get_camiones` (sut/api.py:674)

```mermaid
flowchart TD
    N1{"1: ¿fecha? (fecha or str(hoy()))"}
    N2["2: target = str(hoy())"]
    N3["3: with db: SELECT records + subconsulta movements; inicia comprensión"]
    N4{"4: comprensión resultado: ¿quedan rows?"}
    N5{"5: ¿r.tipo_nombre? (or 'Desconocido')"}
    N6["6: tipo = 'Desconocido'"]
    N7{"7: ¿r.area_db? (clave de .get: area_db or '')"}
    N8["8: clave = ''"]
    N9{"9: ¿r.area_db? (default de .get: area_db or 'Desfogue')"}
    N10["10: default = 'Desfogue'"]
    N11{"11: ¿r.conductor?"}
    N12["12: conductor = ''"]
    N13{"13: ¿r.origen?"}
    N14["14: origen = ''"]
    N15{"15: ¿r.destino?"}
    N16["16: destino = ''"]
    N17{"17: ¿r.observaciones?"}
    N18["18: observaciones = ''"]
    N19["19: ruta = calcular_ruta(r); agrega dict"]
    N20{"20: ¿area_operador?"}
    N21["21: inicia filtro por área"]
    N22{"22: comprensión filtro: ¿quedan camiones?"}
    N23{"23: ¿c['area'] == area_operador?"}
    N24["24: conserva c"]
    N25["25: return resultado"]
    X(["X: salida"])
    N1 -->|no| N2
    N1 -->|sí| N3
    N2 --> N3
    N3 --> N4
    N4 -->|sí| N5
    N4 -->|no| N20
    N5 -->|no| N6
    N5 -->|sí| N7
    N6 --> N7
    N7 -->|no| N8
    N7 -->|sí| N9
    N8 --> N9
    N9 -->|no| N10
    N9 -->|sí| N11
    N10 --> N11
    N11 -->|no| N12
    N11 -->|sí| N13
    N12 --> N13
    N13 -->|no| N14
    N13 -->|sí| N15
    N14 --> N15
    N15 -->|no| N16
    N15 -->|sí| N17
    N16 --> N17
    N17 -->|no| N18
    N17 -->|sí| N19
    N18 --> N19
    N19 --> N4
    N20 -->|sí| N21
    N20 -->|no| N25
    N21 --> N22
    N22 -->|sí| N23
    N22 -->|no| N25
    N23 -->|sí| N24
    N23 -->|no| N22
    N24 --> N22
    N25 --> X
    classDef pred fill:#ffe9b3,stroke:#b7791f,stroke-width:2px
    class N1,N4,N5,N7,N9,N11,N13,N15,N17,N20,N22,N23 pred
```

**Nodos** (rombo/amarillo = nodo predicado):

| Nodo | Sentencia / decisión | ¿Predicado? |
|---|---|:---:|
| 1 | `¿fecha? (fecha or str(hoy()))` | ✔ |
| 2 | `target = str(hoy())` |  |
| 3 | `with db: SELECT records + subconsulta movements; inicia comprensión` |  |
| 4 | `comprensión resultado: ¿quedan rows?` | ✔ |
| 5 | `¿r.tipo_nombre? (or 'Desconocido')` | ✔ |
| 6 | `tipo = 'Desconocido'` |  |
| 7 | `¿r.area_db? (clave de .get: area_db or '')` | ✔ |
| 8 | `clave = ''` |  |
| 9 | `¿r.area_db? (default de .get: area_db or 'Desfogue')` | ✔ |
| 10 | `default = 'Desfogue'` |  |
| 11 | `¿r.conductor?` | ✔ |
| 12 | `conductor = ''` |  |
| 13 | `¿r.origen?` | ✔ |
| 14 | `origen = ''` |  |
| 15 | `¿r.destino?` | ✔ |
| 16 | `destino = ''` |  |
| 17 | `¿r.observaciones?` | ✔ |
| 18 | `observaciones = ''` |  |
| 19 | `ruta = calcular_ruta(r); agrega dict` |  |
| 20 | `¿area_operador?` | ✔ |
| 21 | `inicia filtro por área` |  |
| 22 | `comprensión filtro: ¿quedan camiones?` | ✔ |
| 23 | `¿c['area'] == area_operador?` | ✔ |
| 24 | `conserva c` |  |
| 25 | `return resultado` |  |
| X | `salida` |  |

**Aristas:**

| # | Desde → Hasta | Condición |
|---:|---|---|
| 1 | 1 → 2 | no |
| 2 | 1 → 3 | sí |
| 3 | 2 → 3 | — |
| 4 | 3 → 4 | — |
| 5 | 4 → 5 | sí |
| 6 | 4 → 20 | no |
| 7 | 5 → 6 | no |
| 8 | 5 → 7 | sí |
| 9 | 6 → 7 | — |
| 10 | 7 → 8 | no |
| 11 | 7 → 9 | sí |
| 12 | 8 → 9 | — |
| 13 | 9 → 10 | no |
| 14 | 9 → 11 | sí |
| 15 | 10 → 11 | — |
| 16 | 11 → 12 | no |
| 17 | 11 → 13 | sí |
| 18 | 12 → 13 | — |
| 19 | 13 → 14 | no |
| 20 | 13 → 15 | sí |
| 21 | 14 → 15 | — |
| 22 | 15 → 16 | no |
| 23 | 15 → 17 | sí |
| 24 | 16 → 17 | — |
| 25 | 17 → 18 | no |
| 26 | 17 → 19 | sí |
| 27 | 18 → 19 | — |
| 28 | 19 → 4 | — |
| 29 | 20 → 21 | sí |
| 30 | 20 → 25 | no |
| 31 | 21 → 22 | — |
| 32 | 22 → 23 | sí |
| 33 | 22 → 25 | no |
| 34 | 23 → 24 | sí |
| 35 | 23 → 22 | no |
| 36 | 24 → 22 | — |
| 37 | 25 → X | — |

**Cálculo:** N = 26 nodos, E = 37 aristas, P = 1 componente conexo, 12 nodos predicado.

- V(G) = E − N + 2P = 37 − 26 + 2·1 = **13**
- V(G) = P + 1 = 12 + 1 = **13**
- Radon: **13** → coincide

**Conjunto base de 13 caminos linealmente independientes** (verificado por rango de la matriz de aristas = 13):

1. `1 → 3 → 4 → 20 → 25 → X`
2. `1 → 2 → 3 → 4 → 20 → 25 → X`
3. `1 → 3 → 4 → 20 → 21 → 22 → 25 → X`
4. `1 → 3 → 4 → 20 → 21 → 22 → 23 → 22 → 25 → X`
5. `1 → 3 → 4 → 20 → 21 → 22 → 23 → 24 → 22 → 25 → X`
6. `1 → 3 → 4 → 5 → 7 → 9 → 11 → 13 → 15 → 17 → 19 → 4 → 20 → 25 → X`
7. `1 → 3 → 4 → 5 → 6 → 7 → 9 → 11 → 13 → 15 → 17 → 19 → 4 → 20 → 25 → X`
8. `1 → 3 → 4 → 5 → 7 → 8 → 9 → 11 → 13 → 15 → 17 → 19 → 4 → 20 → 25 → X`
9. `1 → 3 → 4 → 5 → 7 → 9 → 10 → 11 → 13 → 15 → 17 → 19 → 4 → 20 → 25 → X`
10. `1 → 3 → 4 → 5 → 7 → 9 → 11 → 12 → 13 → 15 → 17 → 19 → 4 → 20 → 25 → X`
11. `1 → 3 → 4 → 5 → 7 → 9 → 11 → 13 → 14 → 15 → 17 → 19 → 4 → 20 → 25 → X`
12. `1 → 3 → 4 → 5 → 7 → 9 → 11 → 13 → 15 → 16 → 17 → 19 → 4 → 20 → 25 → X`
13. `1 → 3 → 4 → 5 → 7 → 9 → 11 → 13 → 15 → 17 → 18 → 19 → 4 → 20 → 25 → X`

### `api.update_tiempos` (sut/api.py:967)

```mermaid
flowchart TD
    N1["1: inicia comprensión updates"]
    N2{"2: comprensión: ¿quedan (k, v)?"}
    N3{"3: ¿v is not None?"}
    N4["4: updates[k] = v"]
    N5{"5: ¿not updates?"}
    N6["6: raise HTTPException(400)"]
    N7["7: with db: SELECT times; inicia comprensión db_fields"]
    N8{"8: comprensión db_fields: ¿quedan claves?"}
    N9["9: db_fields[col] = v"]
    N10{"10: ¿existing? (ternario de en)"}
    N11["11: default_en = existing.entry_time_num"]
    N12["12: default_en = None"]
    N13{"13: en = updates.get(...); ¿existing? (ternario de ex)"}
    N14["14: default_ex = existing.exit_time_num"]
    N15["15: default_ex = None"]
    N16{"16: ex = updates.get(...); ¿en? (1.er operando de and)"}
    N17{"17: ¿ex?"}
    N18["18: db_fields['duration_days'] = ex - en"]
    N19{"19: ¿existing? (UPDATE o INSERT)"}
    N20["20: inicia generador set_clauses"]
    N21{"21: generador: ¿quedan claves?"}
    N22["22: agrega 'k=:k'"]
    N23["23: UPDATE times ..."]
    N24["24: campos = ...; inicia lista de placeholders"]
    N25{"25: comprensión: ¿quedan claves?"}
    N26["26: agrega ':k'"]
    N27["27: INSERT INTO times ..."]
    N28["28: return {ok, serie}"]
    X(["X: salida"])
    N1 --> N2
    N2 -->|sí| N3
    N2 -->|no| N5
    N3 -->|sí| N4
    N3 -->|no| N2
    N4 --> N2
    N5 -->|sí| N6
    N5 -->|no| N7
    N6 --> X
    N7 --> N8
    N8 -->|sí| N9
    N8 -->|no| N10
    N9 --> N8
    N10 -->|sí| N11
    N10 -->|no| N12
    N11 --> N13
    N12 --> N13
    N13 -->|sí| N14
    N13 -->|no| N15
    N14 --> N16
    N15 --> N16
    N16 -->|verdadero| N17
    N16 -->|falso| N19
    N17 -->|verdadero| N18
    N17 -->|falso| N19
    N18 --> N19
    N19 -->|sí| N20
    N19 -->|no| N24
    N20 --> N21
    N21 -->|sí| N22
    N21 -->|no| N23
    N22 --> N21
    N23 --> N28
    N24 --> N25
    N25 -->|sí| N26
    N25 -->|no| N27
    N26 --> N25
    N27 --> N28
    N28 --> X
    classDef pred fill:#ffe9b3,stroke:#b7791f,stroke-width:2px
    class N2,N3,N5,N8,N10,N13,N16,N17,N19,N21,N25 pred
```

**Nodos** (rombo/amarillo = nodo predicado):

| Nodo | Sentencia / decisión | ¿Predicado? |
|---|---|:---:|
| 1 | `inicia comprensión updates` |  |
| 2 | `comprensión: ¿quedan (k, v)?` | ✔ |
| 3 | `¿v is not None?` | ✔ |
| 4 | `updates[k] = v` |  |
| 5 | `¿not updates?` | ✔ |
| 6 | `raise HTTPException(400)` |  |
| 7 | `with db: SELECT times; inicia comprensión db_fields` |  |
| 8 | `comprensión db_fields: ¿quedan claves?` | ✔ |
| 9 | `db_fields[col] = v` |  |
| 10 | `¿existing? (ternario de en)` | ✔ |
| 11 | `default_en = existing.entry_time_num` |  |
| 12 | `default_en = None` |  |
| 13 | `en = updates.get(...); ¿existing? (ternario de ex)` | ✔ |
| 14 | `default_ex = existing.exit_time_num` |  |
| 15 | `default_ex = None` |  |
| 16 | `ex = updates.get(...); ¿en? (1.er operando de and)` | ✔ |
| 17 | `¿ex?` | ✔ |
| 18 | `db_fields['duration_days'] = ex - en` |  |
| 19 | `¿existing? (UPDATE o INSERT)` | ✔ |
| 20 | `inicia generador set_clauses` |  |
| 21 | `generador: ¿quedan claves?` | ✔ |
| 22 | `agrega 'k=:k'` |  |
| 23 | `UPDATE times ...` |  |
| 24 | `campos = ...; inicia lista de placeholders` |  |
| 25 | `comprensión: ¿quedan claves?` | ✔ |
| 26 | `agrega ':k'` |  |
| 27 | `INSERT INTO times ...` |  |
| 28 | `return {ok, serie}` |  |
| X | `salida` |  |

**Aristas:**

| # | Desde → Hasta | Condición |
|---:|---|---|
| 1 | 1 → 2 | — |
| 2 | 2 → 3 | sí |
| 3 | 2 → 5 | no |
| 4 | 3 → 4 | sí |
| 5 | 3 → 2 | no |
| 6 | 4 → 2 | — |
| 7 | 5 → 6 | sí |
| 8 | 5 → 7 | no |
| 9 | 6 → X | — |
| 10 | 7 → 8 | — |
| 11 | 8 → 9 | sí |
| 12 | 8 → 10 | no |
| 13 | 9 → 8 | — |
| 14 | 10 → 11 | sí |
| 15 | 10 → 12 | no |
| 16 | 11 → 13 | — |
| 17 | 12 → 13 | — |
| 18 | 13 → 14 | sí |
| 19 | 13 → 15 | no |
| 20 | 14 → 16 | — |
| 21 | 15 → 16 | — |
| 22 | 16 → 17 | verdadero |
| 23 | 16 → 19 | falso |
| 24 | 17 → 18 | verdadero |
| 25 | 17 → 19 | falso |
| 26 | 18 → 19 | — |
| 27 | 19 → 20 | sí |
| 28 | 19 → 24 | no |
| 29 | 20 → 21 | — |
| 30 | 21 → 22 | sí |
| 31 | 21 → 23 | no |
| 32 | 22 → 21 | — |
| 33 | 23 → 28 | — |
| 34 | 24 → 25 | — |
| 35 | 25 → 26 | sí |
| 36 | 25 → 27 | no |
| 37 | 26 → 25 | — |
| 38 | 27 → 28 | — |
| 39 | 28 → X | — |

**Cálculo:** N = 29 nodos, E = 39 aristas, P = 1 componente conexo, 11 nodos predicado.

- V(G) = E − N + 2P = 39 − 29 + 2·1 = **12**
- V(G) = P + 1 = 11 + 1 = **12**
- Radon: **12** → coincide

**Conjunto base de 12 caminos linealmente independientes** (verificado por rango de la matriz de aristas = 12):

1. `1 → 2 → 5 → 6 → X`
2. `1 → 2 → 3 → 2 → 5 → 6 → X`
3. `1 → 2 → 3 → 4 → 2 → 5 → 6 → X`
4. `1 → 2 → 5 → 7 → 8 → 10 → 11 → 13 → 14 → 16 → 19 → 20 → 21 → 23 → 28 → X`
5. `1 → 2 → 5 → 7 → 8 → 10 → 11 → 13 → 14 → 16 → 19 → 24 → 25 → 27 → 28 → X`
6. `1 → 2 → 5 → 7 → 8 → 10 → 11 → 13 → 15 → 16 → 19 → 20 → 21 → 23 → 28 → X`
7. `1 → 2 → 5 → 7 → 8 → 10 → 12 → 13 → 14 → 16 → 19 → 20 → 21 → 23 → 28 → X`
8. `1 → 2 → 5 → 7 → 8 → 10 → 11 → 13 → 14 → 16 → 17 → 19 → 20 → 21 → 23 → 28 → X`
9. `1 → 2 → 5 → 7 → 8 → 9 → 8 → 10 → 11 → 13 → 14 → 16 → 19 → 20 → 21 → 23 → 28 → X`
10. `1 → 2 → 5 → 7 → 8 → 10 → 11 → 13 → 14 → 16 → 17 → 18 → 19 → 20 → 21 → 23 → 28 → X`
11. `1 → 2 → 5 → 7 → 8 → 10 → 11 → 13 → 14 → 16 → 19 → 20 → 21 → 22 → 21 → 23 → 28 → X`
12. `1 → 2 → 5 → 7 → 8 → 10 → 11 → 13 → 14 → 16 → 19 → 24 → 25 → 26 → 25 → 27 → 28 → X`

## 4. Comparación con Radon y diferencias

| Función | V(G) = E − N + 2P | V(G) = P + 1 | Radon | ¿Coincide? |
|---|---:|---:|---:|:---:|
| `chat_tools.get_estado_area` | 50 − 37 + 2 = 15 | 14 + 1 = 15 | 15 | ✔ |
| `api.get_camiones` | 37 − 26 + 2 = 13 | 12 + 1 = 13 | 13 | ✔ |
| `api.update_tiempos` | 39 − 29 + 2 = 12 | 11 + 1 = 12 | 12 | ✔ |

Las tres cifras coinciden **porque el grafo se trazó con el mismo criterio extendido que usa Radon**.
Un grafo "clásico", que solo dibuje `if`/`for` explícitos e ignore comprensiones, ternarios y `or`,
daría valores menores, y esa es la diferencia que suele aparecer al comparar a mano con Radon:

| Función | V(G) "clásico" (solo `if`/`for`/`while`) | Decisiones que solo cuenta el criterio extendido |
|---|---:|---|
| `get_estado_area` | 5 (2 `if err`, `if area_bd is None`, `for nombre`, +1) | 5 comprensiones/generadores, 3 filtros `if`, 2 ternarios → +10 |
| `get_camiones` | 2 (`if area_operador`, +1) | `fecha or …`, 2 comprensiones, 1 filtro, 7 `or` de valores por defecto → +11 |
| `update_tiempos` | 4 (`if not updates`, `if en and ex`, `if existing`, +1) | 4 comprensiones/generadores, 1 filtro, 2 ternarios, 1 `and` → +8 |

Conclusión: `get_camiones` **parece** sencilla (V(G) clásico = 2), pero 7 de sus 13 decisiones están
escondidas en expresiones `x or ""` dentro del diccionario de respuesta. Son ramas reales: cada una
cambia el JSON que recibe el frontend cuando el camión no tiene corrida (`trips`) o no tiene
movimientos. Por eso las pruebas `GC-04` y `GC-07` cubren esos casos.

## 5. Factibilidad de los caminos base

El conjunto base es **algebraico**: sus vectores de aristas son linealmente independientes, pero
algunos caminos no se pueden ejecutar porque dos predicados dependen del mismo dato:

| Función | Camino(s) base | ¿Factible? | Motivo | Sustituto ejecutable |
|---|---|:---:|---|---|
| `update_tiempos` | 1 (`2 → 5` sin iterar) | ✘ | `model_dump()` siempre devuelve las 4 claves de `TiemposUpdate`; el bucle 2 itera 4 veces | `UT-01`: cuerpo `{}` (itera 4 veces, filtra todo, `400`) |
| `update_tiempos` | 4–8, 10–12 (arista `8 → 10` sin iterar) | ✘ | si `updates` no está vacío, `db_fields` tiene al menos una clave | Se recorren con la arista 8→9 en `UT-02`…`UT-06` |
| `update_tiempos` | 5, 6, 7, 12 | ✘ | los nodos 10, 13 y 19 evalúan el **mismo** `existing`; no puede ser verdadero en uno y falso en otro | `UT-02` (todo falso → INSERT) y `UT-04` (todo verdadero → UPDATE) |
| `get_camiones` | 8, 9 | ✘ | los nodos 7 y 9 evalúan el mismo `r.area_db` | `GC-04` (`area_db` nulo en ambos) y `GC-03` (no nulo en ambos) |
| `get_camiones` | 3 (filtro sin iterar con operador) | ✔ | operador cuya área no tiene camiones y lista vacía | `GC-06` |
| `get_estado_area` | todos salvo el 4 (arista `8 → 10` sin iterar) | solo con BD vacía | el bucle 8 recorre la tabla `area`; 0 iteraciones exige un catálogo de áreas vacío | No se automatiza: la herramienta del chat no es parte del alcance de pruebas funcionales (ver `../tests-functional/resultados.md`) |

## 6. Casos de prueba derivados (implementados en `../tests-functional/test_caminos_api.py`)

| ID | Función | Decisiones forzadas (nodos) | Entrada | Resultado esperado |
|---|---|---|---|---|
| UT-01 | update_tiempos | 3 = no ×4 → 5 = sí → 6 | `PUT /tiempos/{s}` con `{}` | `400` |
| UT-02 | update_tiempos | 10 no, 13 no, 16 falso, 19 no → INSERT | serie nueva, solo `hora_entrada` | `200`, fila nueva, `duration_days` nulo |
| UT-03 | update_tiempos | 16 verdadero, 17 verdadero → 18; 19 no | serie nueva, `entrada_num=0.5`, `salida_num=0.75` | `200`, `duration_days = 0.25` |
| UT-04 | update_tiempos | 10 sí, 13 sí, 19 sí → UPDATE; 16 falso | serie existente sin `*_num`, `completado=true` | `200`, `is_completed = true` |
| UT-05 | update_tiempos | 10 sí, 13 sí, 16/17 verdaderos con datos de BD | serie existente con ambos `*_num`; se envía solo `completado` | `200`, duración recalculada |
| UT-06 | update_tiempos | 16 verdadero (valor de BD `Decimal`) + 17 verdadero (valor del cuerpo `float`) | existente con `entrada_num`; se envía `salida_num` | `200` y duración correcta |
| UT-07 | update_tiempos | **frontera**: 16 falso con `en = 0.0` | serie nueva, `entrada_num=0.0` (00:00), `salida_num=0.25` | `200` y `duration_days = 0.25` |
| UT-08 | update_tiempos | **frontera**: 16/17 verdaderos con `ex < en` | `entrada_num=0.75`, `salida_num=0.5` | prueba de caracterización: documenta que se guarda una duración negativa |
| GC-01 | get_camiones | dependencia de autenticación (antes del nodo 1) | sin token | `401` |
| GC-02 | get_camiones | 1 sí; 4 sin iterar; 20 no | admin, fecha sin registros | `200`, `[]` |
| GC-03 | get_camiones | 5, 7, 9, 11, 13, 15, 17 = sí | camión con corrida completa y movimiento | campos poblados y `ruta` calculada |
| GC-04 | get_camiones | 5, 7, 9, 11, 13, 15, 17 = no | registro sin corrida ni movimientos | `tipo="Desconocido"`, `area="Desfogue"`, cadenas vacías, `ruta=["Salida"]` |
| GC-05 | get_camiones | 20 sí; 22 itera; 23 sí y no | operador de Diesel, camiones en Diesel y en otra área | solo los de Diesel |
| GC-06 | get_camiones | 20 sí; 23 siempre no | operador cuya área está vacía | `[]` |
| GC-07 | get_camiones | **frontera**: 7 y 9 sí, `area_db` sin traducción | movimiento en un área nueva (`'PATIO X'`) | `area = "PATIO X"` (se expone el nombre crudo de BD) |
| GC-08 | get_camiones | 1 = no (default `hoy()`) frente a 1 = sí | sin `fecha` y con `fecha` de otro día | cada consulta devuelve solo su día |
| GC-09 | get_camiones | filtro SQL `is_active` | registro inactivo | no aparece |
