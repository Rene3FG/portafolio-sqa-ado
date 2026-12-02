#!/usr/bin/env python3
"""Resume las corridas de k6: métricas globales (summary-export) + desglose por endpoint y por escalón
de estrés (consultas a InfluxDB). Escribe results/resumen.json y results/resumen.md.
Uso: python3 analizar.py   (InfluxDB en http://localhost:8086, base k6)"""
import csv
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RES = AQUI / "results"
INFLUX = os.environ.get("INFLUX_URL", "http://localhost:8086")
ESCALONES = [50, 100, 200, 400, 800]


def q(sql):
    url = f"{INFLUX}/query?" + urllib.parse.urlencode({"db": "k6", "q": sql, "epoch": "ms"})
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.load(r)
    out = []
    for res in data.get("results", []):
        for s in res.get("series", []) or []:
            cols = s["columns"]
            for v in s["values"]:
                fila = dict(zip(cols, v))
                fila.update(s.get("tags", {}))
                out.append(fila)
    return out


def global_(nombre):
    s = json.loads((RES / f"{nombre}.json").read_text())["metrics"]
    d, reqs, fail = s["http_req_duration"], s["http_reqs"], s["http_req_failed"]
    it = s.get("iterations", {})
    return {
        "peticiones": reqs["count"], "rps": round(reqs["rate"], 2),
        "p50_ms": round(d["med"], 1), "p90_ms": round(d["p(90)"], 1), "p95_ms": round(d["p(95)"], 1),
        "p99_ms": round(d["p(99)"], 1), "prom_ms": round(d["avg"], 1), "max_ms": round(d["max"], 1),
        "tasa_error_pct": round(fail.get("value", fail.get("rate", 0)) * 100, 3),
        "fallidas": round(fail.get("passes", 0)),
        "bytes_recibidos": s["data_received"]["count"], "bytes_por_peticion": round(s["data_received"]["count"] / reqs["count"], 1),
        "iteraciones": it.get("count"), "vus_max": s["vus_max"]["max"] if "max" in s["vus_max"] else s["vus_max"].get("value"),
    }


def por_endpoint(nombre, ini, fin):
    w = f"\"run\" = '{nombre}' AND time >= {ini}ms AND time <= {fin}ms"
    p95 = {r["name"]: r["percentile"] for r in q(f'SELECT percentile("value",95) FROM "http_req_duration" WHERE {w} GROUP BY "name"')}
    med = {r["name"]: r["mean"] for r in q(f'SELECT mean("value") FROM "http_req_duration" WHERE {w} GROUP BY "name"')}
    n = {r["name"]: r["count"] for r in q(f'SELECT count("value") FROM "http_reqs" WHERE {w} GROUP BY "name"')}
    err = {r["name"]: r["mean"] for r in q(f'SELECT mean("value") FROM "http_req_failed" WHERE {w} GROUP BY "name"')}
    return {k: {"peticiones": n.get(k), "p95_ms": round(p95[k], 1), "prom_ms": round(med[k], 1),
                "tasa_error_pct": round(100 * (err.get(k) or 0), 3)} for k in sorted(p95) if "setup" not in k}


def escalones(nombre, ini, fin):
    base = f"\"run\" = '{nombre}'"
    pts = q(f'SELECT "value" FROM "vus" WHERE {base} AND time >= {ini}ms AND time <= {fin}ms ORDER BY time ASC LIMIT 1')
    if not pts:
        return []
    t0 = pts[0]["time"]                     # inicio real de la ejecución (tras setup)
    filas = []
    for i, v in enumerate(ESCALONES):
        a, b = t0 + (60 * i + 20) * 1000, t0 + 60 * (i + 1) * 1000     # tramo sostenido de 40 s
        w = f"{base} AND time >= {a}ms AND time < {b}ms"
        cnt = q(f'SELECT count("value") FROM "http_reqs" WHERE {w}')
        p95 = q(f'SELECT percentile("value",95) FROM "http_req_duration" WHERE {w}')
        err = q(f'SELECT mean("value") FROM "http_req_failed" WHERE {w}')
        vus = q(f'SELECT max("value") FROM "vus" WHERE {w}')
        n = cnt[0]["count"] if cnt else 0
        filas.append({"vus": v, "vus_medidos": vus[0]["max"] if vus else None, "peticiones": n,
                      "rps": round(n / 40, 1), "p95_ms": round(p95[0]["percentile"], 1) if p95 else None,
                      "tasa_error_pct": round(100 * err[0]["mean"], 2) if err else None})
    return filas


def main():
    corridas = {r["corrida"]: r for r in csv.DictReader(open(RES / "corridas.csv"))}
    out = {}
    for nombre, r in corridas.items():
        ini, fin = int(r["inicio_ms"]), int(r["fin_ms"])
        out[nombre] = {"inicio_ms": ini, "fin_ms": fin, "codigo_k6": int(r["codigo_k6"]),
                       "global": global_(nombre), "por_endpoint": por_endpoint(nombre, ini, fin)}
        if "stress" in nombre:
            out[nombre]["escalones"] = escalones(nombre, ini, fin)
    (RES / "resumen.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))

    md = ["# Resumen automático de las corridas k6", ""]
    md += ["| Corrida | Peticiones | RPS | P50 ms | P95 ms | P99 ms | Máx ms | % error | Bytes/petición | Umbrales k6 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for n, d in out.items():
        g = d["global"]
        md.append(f"| {n} | {g['peticiones']} | {g['rps']} | {g['p50_ms']} | {g['p95_ms']} | {g['p99_ms']} | "
                  f"{g['max_ms']} | {g['tasa_error_pct']} | {g['bytes_por_peticion']} | "
                  f"{'cumplidos' if d['codigo_k6'] == 0 else 'NO cumplidos (código %d)' % d['codigo_k6']} |")
    for n, d in out.items():
        md += ["", f"## {n}: por endpoint", "", "| Endpoint | Peticiones | Prom ms | P95 ms | % error |", "|---|---:|---:|---:|---:|"]
        for k, e in d["por_endpoint"].items():
            md.append(f"| {k} | {e['peticiones']} | {e['prom_ms']} | {e['p95_ms']} | {e['tasa_error_pct']} |")
        if d.get("escalones"):
            md += ["", f"### {n}: por escalón (tramo sostenido de 40 s)", "",
                   "| VUs | Peticiones | RPS | P95 ms | % error |", "|---:|---:|---:|---:|---:|"]
            for e in d["escalones"]:
                md.append(f"| {e['vus']} | {e['peticiones']} | {e['rps']} | {e['p95_ms']} | {e['tasa_error_pct']} |")
    (RES / "resumen.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
