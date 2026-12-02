#!/usr/bin/env python3
"""Grafos de flujo (McCabe) de las 3 funciones más complejas del SUT.

Los nodos y aristas se trazaron a mano leyendo el código (sut/api.py y
sut/chat_tools.py). Este script:
  1. dibuja cada grafo en Mermaid (predicados en rombo),
  2. imprime la tabla de nodos y la de aristas,
  3. calcula V(G) = E − N + 2P y V(G) = P_pred + 1,
  4. obtiene una base de caminos linealmente independientes (vectores de
     aristas, eliminación gaussiana sobre Q) de tamaño V(G).

Uso: python3 mccabe_grafos.py > mccabe_grafos_output.md
"""
from __future__ import annotations

from fractions import Fraction

X = "X"  # nodo de salida común

# (id, descripción, es_predicado)
GRAFOS = {
    "chat_tools.get_estado_area": {
        "radon": 15,
        "linea": "sut/chat_tools.py:150",
        "nodos": [
            (1, "f, err = _fecha(fecha)", False),
            (2, "¿err?", True),
            (3, "return {error}", False),
            (4, "area_bd, aviso, err = ctx.resolver_area(area)", False),
            (5, "¿err?", True),
            (6, "return {error}", False),
            (7, "with db: SELECT _ULTIMO_MOV; SELECT capacidades", False),
            (8, "comprensión capacidad: ¿quedan caps?", True),
            (9, "capacidad[c.name] = c.capacity", False),
            (10, "inicia comprensión presentes", False),
            (11, "comprensión presentes: ¿quedan rows?", True),
            (12, "¿not r.is_completed?", True),
            (13, "agrega r a presentes", False),
            (14, "¿area_bd is None?", True),
            (15, "out = []", False),
            (16, "for nombre, cap: ¿quedan áreas?", True),
            (17, "inicia sum(1 for r in presentes ...)", False),
            (18, "generador: ¿quedan presentes?", True),
            (19, "¿r.area == nombre?", True),
            (20, "ocup += 1", False),
            (21, "out.append({...})", False),
            (22, "return {fecha, areas}", False),
            (23, "inicia comprensión en_area", False),
            (24, "comprensión en_area: ¿quedan presentes?", True),
            (25, "¿r.area == area_bd?", True),
            (26, "agrega r a en_area", False),
            (27, "cap = capacidad.get(area_bd); ¿cap is None?", True),
            (28, "disponibles = None", False),
            (29, "disponibles = max(cap - len(en_area), 0)", False),
            (30, "inicia comprensión camiones", False),
            (31, "comprensión camiones: ¿quedan en_area?", True),
            (32, "¿r.progress is not None?", True),
            (33, "avance = float(r.progress)", False),
            (34, "avance = None", False),
            (35, "agrega camión", False),
            (36, "return _con_aviso({...})", False),
            (X, "salida", False),
        ],
        "aristas": [
            (1, 2, ""), (2, 3, "sí"), (2, 4, "no"), (3, X, ""), (4, 5, ""), (5, 6, "sí"),
            (5, 7, "no"), (6, X, ""), (7, 8, ""), (8, 9, "sí"), (8, 10, "no"), (9, 8, ""),
            (10, 11, ""), (11, 12, "sí"), (11, 14, "no"), (12, 13, "sí"), (12, 11, "no"),
            (13, 11, ""), (14, 15, "sí"), (14, 23, "no"), (15, 16, ""), (16, 17, "sí"),
            (16, 22, "no"), (17, 18, ""), (18, 19, "sí"), (18, 21, "no"), (19, 20, "sí"),
            (19, 18, "no"), (20, 18, ""), (21, 16, ""), (22, X, ""), (23, 24, ""),
            (24, 25, "sí"), (24, 27, "no"), (25, 26, "sí"), (25, 24, "no"), (26, 24, ""),
            (27, 28, "sí"), (27, 29, "no"), (28, 30, ""), (29, 30, ""), (30, 31, ""),
            (31, 32, "sí"), (31, 36, "no"), (32, 33, "sí"), (32, 34, "no"), (33, 35, ""),
            (34, 35, ""), (35, 31, ""), (36, X, ""),
        ],
    },
    "api.get_camiones": {
        "radon": 13,
        "linea": "sut/api.py:674",
        "nodos": [
            (1, "¿fecha? (fecha or str(hoy()))", True),
            (2, "target = str(hoy())", False),
            (3, "with db: SELECT records + subconsulta movements; inicia comprensión", False),
            (4, "comprensión resultado: ¿quedan rows?", True),
            (5, "¿r.tipo_nombre? (or 'Desconocido')", True),
            (6, "tipo = 'Desconocido'", False),
            (7, "¿r.area_db? (clave de .get: area_db or '')", True),
            (8, "clave = ''", False),
            (9, "¿r.area_db? (default de .get: area_db or 'Desfogue')", True),
            (10, "default = 'Desfogue'", False),
            (11, "¿r.conductor?", True),
            (12, "conductor = ''", False),
            (13, "¿r.origen?", True),
            (14, "origen = ''", False),
            (15, "¿r.destino?", True),
            (16, "destino = ''", False),
            (17, "¿r.observaciones?", True),
            (18, "observaciones = ''", False),
            (19, "ruta = calcular_ruta(r); agrega dict", False),
            (20, "¿area_operador?", True),
            (21, "inicia filtro por área", False),
            (22, "comprensión filtro: ¿quedan camiones?", True),
            (23, "¿c['area'] == area_operador?", True),
            (24, "conserva c", False),
            (25, "return resultado", False),
            (X, "salida", False),
        ],
        "aristas": [
            (1, 2, "no"), (1, 3, "sí"), (2, 3, ""), (3, 4, ""), (4, 5, "sí"), (4, 20, "no"),
            (5, 6, "no"), (5, 7, "sí"), (6, 7, ""), (7, 8, "no"), (7, 9, "sí"), (8, 9, ""),
            (9, 10, "no"), (9, 11, "sí"), (10, 11, ""), (11, 12, "no"), (11, 13, "sí"),
            (12, 13, ""), (13, 14, "no"), (13, 15, "sí"), (14, 15, ""), (15, 16, "no"),
            (15, 17, "sí"), (16, 17, ""), (17, 18, "no"), (17, 19, "sí"), (18, 19, ""),
            (19, 4, ""), (20, 21, "sí"), (20, 25, "no"), (21, 22, ""), (22, 23, "sí"),
            (22, 25, "no"), (23, 24, "sí"), (23, 22, "no"), (24, 22, ""), (25, X, ""),
        ],
    },
    "api.update_tiempos": {
        "radon": 12,
        "linea": "sut/api.py:967",
        "nodos": [
            (1, "inicia comprensión updates", False),
            (2, "comprensión: ¿quedan (k, v)?", True),
            (3, "¿v is not None?", True),
            (4, "updates[k] = v", False),
            (5, "¿not updates?", True),
            (6, "raise HTTPException(400)", False),
            (7, "with db: SELECT times; inicia comprensión db_fields", False),
            (8, "comprensión db_fields: ¿quedan claves?", True),
            (9, "db_fields[col] = v", False),
            (10, "¿existing? (ternario de en)", True),
            (11, "default_en = existing.entry_time_num", False),
            (12, "default_en = None", False),
            (13, "en = updates.get(...); ¿existing? (ternario de ex)", True),
            (14, "default_ex = existing.exit_time_num", False),
            (15, "default_ex = None", False),
            (16, "ex = updates.get(...); ¿en? (1.er operando de and)", True),
            (17, "¿ex?", True),
            (18, "db_fields['duration_days'] = ex - en", False),
            (19, "¿existing? (UPDATE o INSERT)", True),
            (20, "inicia generador set_clauses", False),
            (21, "generador: ¿quedan claves?", True),
            (22, "agrega 'k=:k'", False),
            (23, "UPDATE times ...", False),
            (24, "campos = ...; inicia lista de placeholders", False),
            (25, "comprensión: ¿quedan claves?", True),
            (26, "agrega ':k'", False),
            (27, "INSERT INTO times ...", False),
            (28, "return {ok, serie}", False),
            (X, "salida", False),
        ],
        "aristas": [
            (1, 2, ""), (2, 3, "sí"), (2, 5, "no"), (3, 4, "sí"), (3, 2, "no"), (4, 2, ""),
            (5, 6, "sí"), (5, 7, "no"), (6, X, ""), (7, 8, ""), (8, 9, "sí"), (8, 10, "no"),
            (9, 8, ""), (10, 11, "sí"), (10, 12, "no"), (11, 13, ""), (12, 13, ""),
            (13, 14, "sí"), (13, 15, "no"), (14, 16, ""), (15, 16, ""), (16, 17, "verdadero"),
            (16, 19, "falso"), (17, 18, "verdadero"), (17, 19, "falso"), (18, 19, ""),
            (19, 20, "sí"), (19, 24, "no"), (20, 21, ""), (21, 22, "sí"), (21, 23, "no"),
            (22, 21, ""), (23, 28, ""), (24, 25, ""), (25, 26, "sí"), (25, 27, "no"),
            (26, 25, ""), (27, 28, ""), (28, X, ""),
        ],
    },
}


def caminos(aristas, inicio=1, fin=X, max_visitas=2, limite=200000):
    """Caminos inicio→fin; cada nodo se visita a lo más max_visitas veces (bucles 0, 1 o 2 vueltas)."""
    sal = {}
    for a, b, _ in aristas:
        sal.setdefault(a, []).append(b)
    res, pila = [], [(inicio, [inicio], {inicio: 1})]
    while pila and len(res) < limite:
        n, camino, vis = pila.pop()
        if n == fin:
            res.append(camino)
            continue
        for s in reversed(sal.get(n, [])):
            if vis.get(s, 0) < max_visitas:
                v2 = dict(vis)
                v2[s] = v2.get(s, 0) + 1
                pila.append((s, camino + [s], v2))
    return res


def base_independiente(aristas, objetivo):
    idx = {(a, b): i for i, (a, b, _) in enumerate(aristas)}
    todos = sorted(caminos(aristas), key=len)
    base, filas = [], []   # filas: forma escalonada para comprobar rango
    for c in todos:
        v = [Fraction(0)] * len(aristas)
        for a, b in zip(c, c[1:]):
            v[idx[(a, b)]] += 1
        w = v[:]
        for piv, fila in filas:
            if w[piv]:
                f = w[piv] / fila[piv]
                w = [x - f * y for x, y in zip(w, fila)]
        piv = next((i for i, x in enumerate(w) if x), None)
        if piv is not None:
            filas.append((piv, w))
            base.append(c)
            if len(base) == objetivo:
                break
    return base


def mermaid(g):
    out = ["```mermaid", "flowchart TD"]
    for n, desc, pred in g["nodos"]:
        etiqueta = f"{n}: {desc}".replace('"', "'")
        if n == X:
            out.append(f'    X(["X: salida"])')
        elif pred:
            out.append(f'    N{n}{{"{etiqueta}"}}')
        else:
            out.append(f'    N{n}["{etiqueta}"]')
    for a, b, lab in g["aristas"]:
        na = "X" if a == X else f"N{a}"
        nb = "X" if b == X else f"N{b}"
        out.append(f"    {na} -->|{lab}| {nb}" if lab else f"    {na} --> {nb}")
    out.append("    classDef pred fill:#ffe9b3,stroke:#b7791f,stroke-width:2px")
    preds = [f"N{n}" for n, _, p in g["nodos"] if p]
    out.append(f"    class {','.join(preds)} pred")
    out.append("```")
    return "\n".join(out)


def main():
    for nombre, g in GRAFOS.items():
        N = len(g["nodos"])
        E = len(g["aristas"])
        P = sum(1 for *_, p in g["nodos"] if p)
        v1, v2 = E - N + 2, P + 1
        print(f"### `{nombre}` ({g['linea']})\n")
        print(mermaid(g))
        print("\n**Nodos** (rombo/amarillo = nodo predicado):\n")
        print("| Nodo | Sentencia / decisión | ¿Predicado? |\n|---|---|:---:|")
        for n, desc, p in g["nodos"]:
            print(f"| {n} | `{desc}` | {'✔' if p else ''} |")
        print("\n**Aristas:**\n")
        print("| # | Desde → Hasta | Condición |\n|---:|---|---|")
        for i, (a, b, lab) in enumerate(g["aristas"], 1):
            print(f"| {i} | {a} → {b} | {lab or '—'} |")
        print(f"\n**Cálculo:** N = {N} nodos, E = {E} aristas, P = 1 componente conexo, "
              f"{P} nodos predicado.\n")
        print(f"- V(G) = E − N + 2P = {E} − {N} + 2·1 = **{v1}**")
        print(f"- V(G) = P + 1 = {P} + 1 = **{v2}**")
        print(f"- Radon: **{g['radon']}** → {'coincide' if v1 == v2 == g['radon'] else 'DIFIERE'}\n")
        base = base_independiente(g["aristas"], v1)
        print(f"**Conjunto base de {len(base)} caminos linealmente independientes** "
              f"(verificado por rango de la matriz de aristas = {len(base)}):\n")
        for i, c in enumerate(base, 1):
            print(f"{i}. `{' → '.join(str(n) for n in c)}`")
        print()


if __name__ == "__main__":
    main()
