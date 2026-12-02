#!/usr/bin/env python3
"""Métricas de acoplamiento (CBO) y cohesión (LCOM) del backend del SUT, por AST.

Uso: python3 cbo_lcom.py <ruta_al_sut>

Definiciones usadas (también documentadas en cbo_lcom.md):

* Módulo
  - fan-out  = nº de módulos INTERNOS distintos que el módulo importa (import / from-import,
               incluidos los imports diferidos dentro de funciones).
  - fan-in   = nº de módulos internos distintos que importan a este módulo.
  - llamadas = nº de llamadas a funciones/clases de otro módulo interno (acoplamiento por uso).
  - CBO      = |fan-in ∪ fan-out| (módulos internos distintos con los que está acoplado, Chidamber-Kemerer
               adaptado a módulos).
  - ext      = nº de paquetes externos distintos importados (fastapi, sqlalchemy, pandas…).
* Clase
  - CBO      = nº de otras clases/módulos (internos o externos) referenciados en anotaciones, bases,
               cuerpo de métodos y valores por defecto, sin contar builtins ni tipos de `typing`.
  - LCOM4    = componentes conexos del grafo métodos↔métodos, donde dos métodos se unen si comparten
               un atributo de instancia (self.x) o uno llama al otro (Hitz-Montazeri). 1 = cohesiva.
  - LCOM-HS  = Henderson-Sellers: (mean(μ(A)) − m) / (1 − m), m = nº métodos, μ(A) = nº de métodos
               que usan el atributo A. 0 = cohesión perfecta, 1 = nula. Indefinida si m ≤ 1 o sin atributos.
  - Los modelos Pydantic no tienen métodos: LCOM no aplica (se reporta "n/a") y solo se mide CBO.
"""
from __future__ import annotations

import ast
import builtins
import sys
from collections import defaultdict
from pathlib import Path

PROD = ["analiticas", "api", "chat", "chat_tools", "checkin", "config", "db_client", "main",
        "mapping", "routing", "sheets_client", "sync_engine", "sync_once", "tiempo"]
TYPING = {"Optional", "Callable", "Any", "Union", "List", "Dict", "Tuple", "Set", "list", "dict",
          "tuple", "set", "str", "int", "float", "bool", "bytes", "None", "self", "cls"}
BUILTINS = set(dir(builtins))


def parse(root: Path):
    return {m: ast.parse((root / f"{m}.py").read_text(encoding="utf-8")) for m in PROD}


def module_metrics(trees):
    fan_out, ext, calls = defaultdict(set), defaultdict(set), defaultdict(int)
    alias = defaultdict(dict)   # módulo -> nombre local -> módulo interno de origen
    for m, tree in trees.items():
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    base = a.name.split(".")[0]
                    if base in PROD:
                        fan_out[m].add(base)
                        alias[m][a.asname or base] = base
                    else:
                        ext[m].add(base)
            elif isinstance(node, ast.ImportFrom) and node.module:
                base = node.module.split(".")[0]
                if base in PROD:
                    fan_out[m].add(base)
                    for a in node.names:
                        alias[m][a.asname or a.name] = base
                elif node.level == 0 and base != "__future__":
                    ext[m].add(base)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Name) and f.id in alias[m]:
                    calls[m] += 1
                elif (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                      and alias[m].get(f.value.id) == f.value.id):
                    calls[m] += 1
    fan_in = defaultdict(set)
    for m, outs in fan_out.items():
        for o in outs:
            fan_in[o].add(m)
    filas = []
    for m in PROD:
        cbo = len(fan_in[m] | fan_out[m])
        filas.append((m, len(fan_in[m]), len(fan_out[m]), calls[m], len(ext[m]), cbo,
                      sorted(fan_in[m]), sorted(fan_out[m])))
    return filas


def _names(node):
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            out.add(n.value.id)
    return out


def class_metrics(trees):
    top_level = {}  # nombre -> módulo, para saber qué nombres son clases/módulos
    imported = defaultdict(set)
    for m, tree in trees.items():
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                top_level[node.name] = m
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                for a in node.names:
                    imported[m].add((a.asname or a.name).split(".")[0])
    filas = []
    for m, tree in trees.items():
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            refs = set()
            for n in _names(cls):
                if n == cls.name or n in TYPING or n in BUILTINS:
                    continue
                if n in top_level or n in imported[m]:
                    refs.add(n)
            metodos = [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            es_pydantic = any(isinstance(b, ast.Name) and b.id == "BaseModel" for b in cls.bases)
            if not metodos:
                filas.append((m, cls.name, "Pydantic" if es_pydantic else "clase", len(refs),
                              0, 0, "n/a", "n/a", sorted(refs)))
                continue
            usa = {}
            llama = {}
            nombres = {f.name for f in metodos}
            for f in metodos:
                attrs, calls = set(), set()
                for n in ast.walk(f):
                    if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self":
                        (calls if n.attr in nombres else attrs).add(n.attr)
                usa[f.name], llama[f.name] = attrs, calls
            # LCOM4: componentes conexos (se ignora __init__ como puente, criterio usual)
            nodos = [f.name for f in metodos if f.name != "__init__"] or [f.name for f in metodos]
            padre = {n: n for n in nodos}

            def raiz(x):
                while padre[x] != x:
                    padre[x] = padre[padre[x]]
                    x = padre[x]
                return x
            for i, a in enumerate(nodos):
                for b in nodos[i + 1:]:
                    if usa[a] & usa[b] or b in llama[a] or a in llama[b]:
                        padre[raiz(a)] = raiz(b)
            lcom4 = len({raiz(n) for n in nodos})
            atributos = set().union(*usa.values())
            mm = len(metodos)
            if mm > 1 and atributos:
                mu = sum(sum(1 for f in metodos if a in usa[f.name]) for a in atributos) / len(atributos)
                hs = f"{(mu - mm) / (1 - mm):.2f}"
            else:
                hs = "indef."
            filas.append((m, cls.name, "clase", len(refs), mm, len(atributos), lcom4, hs, sorted(refs)))
    return filas


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "../sut")
    trees = parse(root)
    print("## CBO por módulo\n")
    print("| Módulo | Fan-in | Fan-out | Llamadas a módulos internos | Paquetes externos | CBO | Lo importan | Importa |")
    print("|---|---:|---:|---:|---:|---:|---|---|")
    for m, fi, fo, ca, ex, cbo, ins, outs in sorted(module_metrics(trees), key=lambda r: -r[5]):
        print(f"| `{m}.py` | {fi} | {fo} | {ca} | {ex} | {cbo} | {', '.join(ins) or '—'} | {', '.join(outs) or '—'} |")
    print("\n## CBO y LCOM por clase\n")
    print("| Módulo | Clase | Tipo | CBO | Métodos | Atributos self | LCOM4 | LCOM-HS | Acoplada con |")
    print("|---|---|---|---:|---:|---:|---:|---:|---|")
    for m, c, t, cbo, mm, na, l4, hs, refs in class_metrics(trees):
        print(f"| `{m}` | `{c}` | {t} | {cbo} | {mm} | {na} | {l4} | {hs} | {', '.join(refs) or '—'} |")


if __name__ == "__main__":
    main()
